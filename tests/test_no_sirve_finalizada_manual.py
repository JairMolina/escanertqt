"""v1.4.113: FINALIZADA confirmada a mano (sin ENTREGADA) y tarjeta «no sirve» (al desemparejar solo la placa culpable queda FALLA)."""
import _aislamiento  # noqa: F401  (debe ser lo primero)
import itertools
import unittest
from unittest import mock

from app.database import db, inventario as inv
from app.main import app
from app.services import usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento
import test_r3_aprobada_finalizada as _base   # módulo (no la clase: así sus pruebas no se repiten aquí)


class TestNoSirveFinalizadaManual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        from app.services import test_station
        test_station.init()
        g = _base.TestR3AprobadaFinalizada._tarjeta.__globals__
        cls._serie_previa = g['_serie']
        g['_serie'] = itertools.count(9300)   # rango propio (la MAC sale de serie % 256)

    @classmethod
    def tearDownClass(cls):
        _base.TestR3AprobadaFinalizada._tarjeta.__globals__['_serie'] = cls._serie_previa

    def setUp(self):
        self.c = cliente_sin_sesion(app)
        self.c.cookies.set(usuarios.COOKIE, usuarios.emitir_sesion("developer@skyguardian.mx"))

    def _tarjeta(self, **kw):
        return _base.TestR3AprobadaFinalizada._tarjeta(self, **kw)

    def _t(self, tid):
        return db.get_tarjeta_by_id(tid)

    def _ciclo(self, pid):
        with db.get_db() as c:
            return c.execute("SELECT estado_ciclo FROM pcb_inventario WHERE id = ?", (pid,)).fetchone()[0]

    def test_finalizada_manual_tambien_entregada(self):
        tid, *_ = self._tarjeta()
        with db.get_db() as c:
            c.execute("UPDATE tarjetas_produccion SET fecha_real = '2026-10-05', gabinete = 'Translock' WHERE id = ?", (tid,))
        t = self._t(tid)
        self.assertFalse(t["finalizada"])   # sin Skytec ni prueba TQT
        with db.get_db() as c:
            c.execute("INSERT INTO tqt_finalizada_manual VALUES (?, 'prueba', 'test', '2026-12-02 10:00:00')", (tid,))
            self.assertIn(tid, db.ids_finalizadas(c))
        t = self._t(tid)
        self.assertTrue(t["finalizada"])
        self.assertTrue(t["finalizada_manual"])
        self.assertTrue(t["entregada"])   # primeras tarjetas: estado anterior + FINALIZADA + ENTREGADA
        self.assertEqual(t["faltantes"], [])

    def test_migracion_solo_numero_y_gabinete_coincidentes(self):
        ok, *_ = self._tarjeta()
        otro, *_ = self._tarjeta()
        with db.get_db() as c:
            c.execute("UPDATE tarjetas_produccion SET gabinete = 'Quintalock' WHERE id = ?", (ok,))
            c.execute("UPDATE tarjetas_produccion SET gabinete = 'Quintalock' WHERE id = ?", (otro,))
            n_ok = c.execute("SELECT id_tarjeta_num FROM tarjetas_produccion WHERE id = ?", (ok,)).fetchone()[0]
            n_otro = c.execute("SELECT id_tarjeta_num FROM tarjetas_produccion WHERE id = ?", (otro,)).fetchone()[0]
            c.execute("DELETE FROM ajustes WHERE clave = 'finalizadas_manuales_v1_4_113'")
            with mock.patch.object(db, "FINALIZADAS_MANUALES", (("Quintalock", (n_ok,)), ("Translock", (n_otro,)))):
                db._migrar_v1_4_113(c)
            hay = {r[0] for r in c.execute("SELECT tarjeta_id FROM tqt_finalizada_manual")}
        self.assertIn(ok, hay)
        self.assertNotIn(otro, hay)   # el gabinete no coincide

    def test_no_sirve_y_desemparejar_solo_falla_la_placa_mala(self):
        tid, r1, r2, r3 = self._tarjeta()
        r = self.c.put(f"/api/tarjetas/{tid}/no-sirve", json={"ranura": "R2", "motivo": "no enciende"})
        self.assertEqual(r.status_code, 200, r.text)
        t = r.json()
        self.assertEqual(t["no_sirve"]["placa"], "R2")
        self.assertFalse(t["finalizada"])
        with db.get_db() as c:
            c.execute("INSERT INTO tqt_finalizada_manual VALUES (?, 'prueba', 'test', '2026-12-02 10:00:00')", (tid,))
        self.assertFalse(self._t(tid)["finalizada"])   # «no sirve» gana a la FINALIZADA a mano
        res = inv.disolver_tarjeta(tid, forzar=True)
        self.assertEqual(len(res["fallas"]), 1)
        self.assertEqual(self._ciclo(r2), "FALLA")
        self.assertEqual(self._ciclo(r1), "DISPONIBLE")
        self.assertEqual(self._ciclo(r3), "DISPONIBLE")
        with db.get_db() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM tqt_finalizada_manual WHERE tarjeta_id = ?", (tid,)).fetchone())

    def test_cambiar_la_placa_mala_quita_la_marca(self):
        tid, r1, r2, r3 = self._tarjeta()
        inv.marcar_no_sirve(tid, "R1", "falla")
        nueva = None
        with db.get_db() as c:
            serie = f"{next(_base.TestR3AprobadaFinalizada._tarjeta.__globals__['_serie']):04d}"
            nueva = inv.asegurar_pcb(c, "R1", "30", serie)
            c.execute("UPDATE pcb_inventario SET estado_ciclo = 'DISPONIBLE' WHERE id = ?", (nueva,))
        inv.asignar_pcb(tid, "R1", nueva)
        self.assertIsNone(self._t(tid)["no_sirve"])
        self.assertEqual(self._ciclo(r1), "FALLA")

    def test_quitar_marca_y_ranura_invalida(self):
        tid, *_ = self._tarjeta()
        self.assertEqual(self.c.put(f"/api/tarjetas/{tid}/no-sirve", json={"ranura": "R9"}).status_code, 400)
        self.assertEqual(self.c.put(f"/api/tarjetas/{tid}/no-sirve", json={"ranura": "R3"}).status_code, 200)
        r = self.c.put(f"/api/tarjetas/{tid}/no-sirve", json={"ranura": None})
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()["no_sirve"])


if __name__ == "__main__":
    unittest.main()
