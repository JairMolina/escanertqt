import _aislamiento  # noqa: F401  (debe ser lo primero)
"""v1.4.129: firmware del Caiquén 212 en las parejas (poner, cambiar, quitar, consultar)."""
import unittest

from app.database import db
from app.main import app
from app.services import usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

SERIES = ("8841", "8842")


class TestCaiquenParejasFw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        usuarios.limitador.reiniciar()
        cls.c = cliente_sin_sesion(app)
        assert cls.c.post("/api/auth/login", json={"email": "developer@skyguardian.mx", "password": usuarios.CLAVE_INICIAL}).status_code == 200
        cls.id = {s: cls.c.post("/api/caiquen/escanear", json={"codigo": f"ECUMATICS_V11_{s}"}).json()["pcb"]["id"] for s in SERIES}

    @classmethod
    def tearDownClass(cls):
        ids = list(cls.id.values())
        with db.transaction() as c:
            c.execute("DELETE FROM caiquen_parejas WHERE pcb_id IN (?,?)", ids)
            c.execute("DELETE FROM caiquen_eventos WHERE pcb_id IN (?,?)", ids)
            c.execute("DELETE FROM caiquen_pcb WHERE id IN (?,?)", ids)

    def test_01_fw_al_emparejar_editar_quitar_y_consultar(self):
        pid = self.id["8841"]
        self.assertIsNone(self.c.get(f"/api/caiquen/pcb/{pid}/pareja").json())
        r = self.c.post("/api/caiquen/parejas", json={"pcb": f"#{pid}", "serie": "41841", "fw": "  2.1.0 "})
        self.assertEqual(r.status_code, 201, r.text)
        p = r.json()
        self.assertEqual(p["fw"], "2.1.0")
        self.assertEqual(self.c.get(f"/api/caiquen/pcb/{pid}/pareja").json()["fw"], "2.1.0")
        r = self.c.put(f"/api/caiquen/parejas/{p['id']}/fw", json={"fw": "V2.2-beta+1"})
        self.assertEqual((r.status_code, r.json()["fw"]), (200, "V2.2-beta+1"))
        lista = self.c.get("/api/caiquen/parejas").json()["parejas"]
        self.assertEqual(next(x for x in lista if x["id"] == p["id"])["fw"], "V2.2-beta+1")
        self.assertEqual(self.c.put(f"/api/caiquen/parejas/{p['id']}/fw", json={"fw": ""}).json()["fw"], None)
        with db.get_db() as c:
            acc = [r[0] for r in c.execute("SELECT accion FROM caiquen_eventos WHERE pcb_id = ? ORDER BY id", (pid,))]
        self.assertEqual(acc.count("fw_caiquen"), 2)

    def test_02_fw_invalido_y_sin_fw(self):
        pid = self.id["8842"]
        r = self.c.post("/api/caiquen/parejas", json={"pcb": f"#{pid}", "serie": "41842", "fw": "<script>"})
        self.assertEqual(r.status_code, 400, r.text)
        self.assertIsNone(self.c.get(f"/api/caiquen/pcb/{pid}/pareja").json())   # no se guardó nada
        r = self.c.post("/api/caiquen/parejas", json={"pcb": f"#{pid}", "serie": "41842"})
        self.assertEqual((r.status_code, r.json()["fw"]), (201, None))
        self.assertEqual(self.c.put(f"/api/caiquen/parejas/{r.json()['id']}/fw", json={"fw": "a" * 41}).status_code, 422)   # Invalida → 422 (convención del módulo)
        self.assertEqual(self.c.put("/api/caiquen/parejas/999999999/fw", json={"fw": "1.0"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
