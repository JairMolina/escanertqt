"""v1.4.114: devolución de almacén (TQT entregada que falló en campo) y desemparejar tarjetas con pruebas TQT (FK sin bloqueo)."""
import _aislamiento  # noqa: F401  (debe ser lo primero)
import itertools
import time
import unittest
import uuid

from app.database import db, inventario as inv
from app.main import app
from app.services import usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento
import test_r3_aprobada_finalizada as _base   # módulo (no la clase: así sus pruebas no se repiten aquí)


class TestDevolucionTqt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        from app.services import test_station
        test_station.init()
        with db.get_db() as c:
            c.execute("INSERT OR IGNORE INTO stm32_stations (id, name, token_hash, owner) VALUES ('st','st','x','test')")
        g = _base.TestR3AprobadaFinalizada._tarjeta.__globals__
        cls._serie_previa = g['_serie']
        g['_serie'] = itertools.count(9400)

    @classmethod
    def tearDownClass(cls):
        _base.TestR3AprobadaFinalizada._tarjeta.__globals__['_serie'] = cls._serie_previa

    def setUp(self):
        self.c = cliente_sin_sesion(app)
        self.c.cookies.set(usuarios.COOKIE, usuarios.emitir_sesion("developer@skyguardian.mx"))

    def _entregada(self):
        tid, r1, r2, r3 = _base.TestR3AprobadaFinalizada._tarjeta(self)
        with db.get_db() as c:   # FINALIZADA a mano + fecha de entrega = ENTREGADA
            c.execute("INSERT INTO tqt_finalizada_manual VALUES (?, 'prueba', 'test', '2026-12-02 10:00:00')", (tid,))
            c.execute("UPDATE tarjetas_produccion SET fecha_real = '2026-11-20' WHERE id = ?", (tid,))
        return tid, r1, r2, r3

    def _run(self, tid, state="done", result="aprobado", created=None):
        with db.get_db() as c:
            c.execute("INSERT INTO tqt_test_runs (id, station, requested_card, tarjeta_id, operator, state, created, updated, inventory, result) "
                      "VALUES (?, 'st', ?, ?, 'test', ?, ?, ?, '{}', ?)", (uuid.uuid4().hex, tid, tid, state, created or time.time(), created or time.time(), result))

    def test_solo_tarjetas_entregadas(self):
        tid, *_ = _base.TestR3AprobadaFinalizada._tarjeta(self)
        r = self.c.post(f"/api/tarjetas/{tid}/devolucion", json={"motivo": "no abre"})
        self.assertEqual(r.status_code, 409, r.text)

    def test_devolucion_y_cierre_con_prueba_posterior(self):
        tid, *_ = self._entregada()
        self.assertTrue(db.get_tarjeta_by_id(tid)["entregada"])
        self._run(tid, created=time.time() - 3600)   # prueba vieja: no cierra la devolución
        r = self.c.post(f"/api/tarjetas/{tid}/devolucion", json={"motivo": "falló en campo: no abre", "fecha": "2026-12-01"})
        self.assertEqual(r.status_code, 200, r.text)
        t = r.json()
        self.assertEqual(t["devolucion"]["motivo"], "falló en campo: no abre")
        self.assertEqual(t["devolucion"]["previa"], "2026-11-20")
        self.assertFalse(t["finalizada"])
        self.assertFalse(t["entregada"])
        self.assertIsNone(t["fecha_real"])
        self.assertEqual(self.c.post(f"/api/tarjetas/{tid}/devolucion", json={"motivo": "otra"}).status_code, 409)
        with db.get_db() as c:
            self.assertIn(tid, db.ids_devueltas(c))
            db.conciliar_fecha_finalizado(c)
        self.assertIsNotNone(db.get_tarjeta_by_id(tid)["devolucion"])   # sin prueba nueva sigue en revisión
        time.sleep(0.01)
        self._run(tid)   # nueva prueba TQT aprobada tras la revisión
        with db.get_db() as c:
            db.conciliar_fecha_finalizado(c)
        t = db.get_tarjeta_by_id(tid)
        self.assertIsNone(t["devolucion"])
        self.assertTrue(t["finalizada"])
        self.assertFalse(t["entregada"])   # falta registrar la nueva entrega
        self.assertEqual(t["devoluciones"], 1)
        h = self.c.get(f"/api/tarjetas/{tid}/devoluciones").json()
        self.assertEqual(len(h), 1)
        self.assertIsNotNone(h[0]["cerrada_en"])

    def test_devuelta_dice_que_falta_y_se_fecha_con_la_prueba_nueva(self):
        """v1.4.150: caso 0019. La fecha no vuelve a la primera prueba y el bloqueo se explica (a mano y por regla normal)."""
        for manual in (True, False):
            with self.subTest(manual=manual):
                tid, *_ = self._entregada()
                vieja = time.time() - 40 * 86400
                self._run(tid, created=vieja)
                with db.get_db() as c:
                    if not manual:
                        c.execute("DELETE FROM tqt_finalizada_manual WHERE tarjeta_id = ?", (tid,))
                        for s, col in (("R1", "pcb_r1_id"), ("R2", "pcb_r2_id")):
                            c.execute(f"INSERT OR REPLACE INTO skytec_candados (tarjeta_id, slot, nombre, mac, estado, creado_en) SELECT t.id, ?, p.nombre, upper(p.mac), "
                                      f"'creado', '2026-01-05 10:00:00' FROM tarjetas_produccion t JOIN pcb_inventario p ON p.id = t.{col} WHERE t.id = ?", (s, tid))
                    c.execute("UPDATE tarjetas_produccion SET fecha_finalizado = NULL WHERE id = ?", (tid,))
                    db.conciliar_fecha_finalizado(c)
                self.assertTrue(db.get_tarjeta_by_id(tid)["entregada"])
                r = self.c.post(f"/api/tarjetas/{tid}/devolucion", json={"motivo": "no abre"})
                self.assertEqual(r.status_code, 200, r.text)
                motivos = [f["motivo"] for f in r.json()["faltantes"]]
                self.assertIn("devuelta", motivos)
                self.assertNotIn("sin_prueba_tqt", motivos)
                time.sleep(0.01)
                self._run(tid)
                with db.get_db() as c:
                    db.conciliar_fecha_finalizado(c)
                t = db.get_tarjeta_by_id(tid)
                self.assertTrue(t["finalizada"])
                self.assertEqual(t["faltantes"], [])
                self.assertEqual(t["fecha_finalizado"], time.strftime("%Y-%m-%d"))

    def test_cancelar_devolucion_restaura_la_entrega(self):
        tid, *_ = self._entregada()
        self.assertEqual(self.c.post(f"/api/tarjetas/{tid}/devolucion", json={"motivo": "por error"}).status_code, 200)
        r = self.c.delete(f"/api/tarjetas/{tid}/devolucion")
        self.assertEqual(r.status_code, 200, r.text)
        t = r.json()
        self.assertIsNone(t["devolucion"])
        self.assertTrue(t["entregada"])
        self.assertEqual(t["fecha_real"], "2026-11-20")
        self.assertEqual(t["devoluciones"], 0)   # la cancelada no cuenta
        self.assertEqual(self.c.delete(f"/api/tarjetas/{tid}/devolucion").status_code, 409)

    def test_desemparejar_con_pruebas_tqt_conserva_el_historial(self):
        tid, r1, r2, r3 = _base.TestR3AprobadaFinalizada._tarjeta(self)
        self._run(tid, result="fallido")
        with db.get_db() as c:
            n_antes = c.execute("SELECT COUNT(*) FROM tqt_test_runs WHERE requested_card = ?", (tid,)).fetchone()[0]
        self.assertEqual(n_antes, 1)
        res = inv.disolver_tarjeta(tid, forzar=True)   # antes: FOREIGN KEY constraint failed
        self.assertEqual(res["id"], tid)
        with db.get_db() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM tarjetas_produccion WHERE id = ?", (tid,)).fetchone())
            self.assertEqual(c.execute("SELECT COUNT(*) FROM tqt_test_runs WHERE requested_card IS NULL AND result = 'fallido' "
                                       "AND operator = 'test'").fetchone()[0] >= 1, True)

    def test_desemparejar_devuelta_cierra_la_devolucion(self):
        tid, *_ = self._entregada()
        self.assertEqual(self.c.post(f"/api/tarjetas/{tid}/devolucion", json={"motivo": "falla"}).status_code, 200)
        inv.disolver_tarjeta(tid, forzar=True)
        with db.get_db() as c:
            r = c.execute("SELECT tarjeta_id, cerrada_en, cierre FROM tqt_devoluciones WHERE motivo = 'falla' ORDER BY id DESC").fetchone()
        self.assertIsNone(r[0])
        self.assertIsNotNone(r[1])
        self.assertEqual(r[2], "tarjeta desemparejada")

    def test_no_desempareja_con_prueba_en_curso(self):
        tid, *_ = _base.TestR3AprobadaFinalizada._tarjeta(self)
        self._run(tid, state="running", result=None)
        with self.assertRaises(db.ConflictoError):
            inv.disolver_tarjeta(tid, forzar=True)
        with db.get_db() as c:
            c.execute("UPDATE tqt_test_runs SET state = 'interrupted' WHERE requested_card = ?", (tid,))

    def test_fk_de_tarjeta_sin_bloqueo(self):
        with db.get_db() as c:
            for tabla in ("tqt_test_runs", "tqt_prueba_confirmada"):
                fks = [f for f in c.execute(f"PRAGMA foreign_key_list('{tabla}')") if f[2] == "tarjetas_produccion"]
                self.assertTrue(fks and all(f[6] in ("SET NULL", "CASCADE") for f in fks), (tabla, fks))


if __name__ == "__main__":
    unittest.main()
