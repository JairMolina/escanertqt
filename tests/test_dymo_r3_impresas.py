"""v1.4.149: GET y POST /api/dymo/r3/impresas (etiquetas R3 ya impresas)."""
import _aislamiento  # noqa: F401  (debe ser lo primero)
import json
import time
import unittest

from app.database import db
from app.main import app
from app.services import r3_impresas, usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

URL = MARCAR = "/api/dymo/r3/impresas"


def nom(serie):
    return f"TQT-R3-V30-{serie}"


class TestDymoR3Impresas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        r3_impresas.init()

    def setUp(self):
        self.c = cliente_sin_sesion(app)
        self.c.cookies.set(usuarios.COOKIE, usuarios.emitir_sesion("developer@skyguardian.mx"))
        with db.get_db() as c:
            c.execute("UPDATE tarjetas_produccion SET pcb_r3_id = NULL")
            c.execute("DELETE FROM pcb_inventario WHERE tipo = 'R3'")
            c.execute("DELETE FROM dymo_r3_impresas")
            c.execute("DELETE FROM dymo_trabajos")

    def r3(self, serie, aprobada=1, estado="DISPONIBLE", version="V30"):
        nombre = f"TQT-R3-{version}-{serie}"
        with db.get_db() as c:
            return c.execute("INSERT INTO pcb_inventario(tipo, version, serie, nombre, aprobada, estado_ciclo) VALUES('R3', ?, ?, ?, ?, ?)",
                             (version[1:], serie, nombre, aprobada, estado)).lastrowid

    def trabajo(self, jid, serie, estado="impresa", tipo="r3", grupo=None, t=None):
        t = t or time.time()
        with db.get_db() as c:
            c.execute("INSERT INTO dymo_trabajos(id,grupo,tipo,params,copias,descripcion,operador,estado,creado,actualizado) "
                      "VALUES(?,?,?,?,1,'x','remoto@x',?,?,?)", (jid, grupo or jid, tipo, json.dumps({"nombres": [nom(serie)]}), estado, t, t))

    def items(self):
        r = self.c.get(URL)
        self.assertEqual(r.status_code, 200)
        return r.json()["marcas"]

    def marcar(self, *series, aprobada=False):
        r = self.c.post(MARCAR, json={"nombres": [nom(s) for s in series], "aprobada": aprobada})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_incluye_no_aprobadas_y_excluye_r1_r2(self):
        self.r3("0003", aprobada=0)
        self.marcar("0003")
        self.trabajo("z", "0009")
        with db.get_db() as c:
            c.execute("UPDATE dymo_trabajos SET params = ? WHERE id = 'z'", (json.dumps({"nombres": ["TQT-R1-V30-0009"]}),))
        self.assertEqual(list(self.items()), [nom("0003")])

    def test_marcar_y_repetir(self):
        self.r3("0001")
        r = self.marcar("0001", "0001", "0999")   # repetido cuenta una vez; inexistente se ignora
        self.assertEqual((r["ok"], r["n"], list(r["marcas"])), (True, 1, [nom("0001")]))
        m = r["marcas"][nom("0001")]
        self.assertEqual((m["impresa"], m["veces"], m["impresa_aprobada"], m["impresa_por"]), (True, 1, False, "developer@skyguardian.mx"))
        self.assertRegex(m["impresa_en"], r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
        m = self.marcar("0001", aprobada=True)["marcas"][nom("0001")]
        self.assertEqual((m["veces"], m["impresa_aprobada"]), (2, True))
        self.assertTrue(self.items()[nom("0001")]["impresa"])
        self.assertEqual(self.c.get(URL).json()["n"], 1)

    def test_une_la_cola_y_no_cuenta_doble(self):
        for s in ("0001", "0002", "0003", "0004"):
            self.r3(s)
        self.trabajo("a", "0001", tipo="r3_aprobada"); self.trabajo("a2", "0001", tipo="r3_aprobada", grupo="a")   # 2 copias
        self.trabajo("b", "0002", "error"); self.trabajo("c", "0003", "cancelada"); self.trabajo("d", "0004", "pendiente")
        x = self.items()
        self.assertEqual((x[nom("0001")]["impresa"], x[nom("0001")]["veces"], x[nom("0001")]["impresa_aprobada"],
                          x[nom("0001")]["impresa_por"]), (True, 1, True, "remoto@x"))
        self.assertEqual(list(x), [nom("0001")])
        m = self.marcar("0001", aprobada=True)["marcas"][nom("0001")]   # aviso de la misma impresión remota
        self.assertEqual(m["veces"], 1)
        self.assertEqual(self.items()[nom("0001")]["veces"], 1)

    def test_gana_la_fuente_mas_reciente(self):
        self.r3("0001")
        self.marcar("0001")
        self.trabajo("f", "0001", tipo="r3_aprobada", t=time.time() + 3600)
        i = self.items()[nom("0001")]
        self.assertEqual((i["impresa_por"], i["impresa_aprobada"], i["veces"]), ("remoto@x", True, 1))
        with db.get_db() as c:
            c.execute("UPDATE dymo_trabajos SET actualizado = 0")
        self.assertEqual(self.items()[nom("0001")]["impresa_por"], "developer@skyguardian.mx")

    def test_validacion_422(self):
        for cuerpo in ({"nombres": []}, {"nombres": ["TQT-R1-V30-0001"]}, {"nombres": ["TQT-R3-V30-1"]},
                       {"nombres": [nom("0001") + "\n"]}, {"nombres": [nom("0001")] * 501}, {}):
            self.assertEqual(self.c.post(MARCAR, json=cuerpo).status_code, 422, cuerpo)
        self.assertEqual(self.marcar("0999")["n"], 0)

    def test_sin_sesion_401(self):
        c = cliente_sin_sesion(app)
        self.assertEqual(c.get(URL).status_code, 401)
        self.assertEqual(c.post(MARCAR, json={"nombres": [nom("0001")]}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
