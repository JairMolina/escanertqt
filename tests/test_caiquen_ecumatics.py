import _aislamiento  # noqa: F401  (debe ser lo primero)
"""v1.4.129: Caiquén nunca muestra el nombre interno CQ; el Excel trae ECUMATICS y la pareja Caiquén 212 (serie y FW)."""
import io
import unittest

from openpyxl import load_workbook

from app.database import db
from app.main import app
from app.services import caiquen as cq
from app.services import usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

LOTE = "L-ecu-1428"


class TestCaiquenEcumatics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        usuarios.limitador.reiniciar()
        cls.c = cliente_sin_sesion(app)
        assert cls.c.post("/api/auth/login", json={"email": "developer@skyguardian.mx", "password": usuarios.CLAVE_INICIAL}).status_code == 200
        cls.qr = cls.c.post("/api/caiquen/escanear", json={"codigo": "ECUMATICS_V11_8861", "lote": LOTE}).json()["pcb"]
        cls.man = cls.c.post("/api/caiquen/pcb/manual", json={"version": "11", "serie": "8862", "lote": LOTE}).json()["pcb"]
        cls.par = cls.c.post("/api/caiquen/parejas", json={"pcb": f"#{cls.qr['id']}", "serie": "28861", "fw": "3.0.1"}).json()

    @classmethod
    def tearDownClass(cls):
        ids = [cls.qr["id"], cls.man["id"]]
        with db.transaction() as c:
            c.execute("DELETE FROM caiquen_parejas WHERE pcb_id IN (?,?)", ids)
            c.execute("DELETE FROM caiquen_eventos WHERE pcb_id IN (?,?)", ids)
            c.execute("DELETE FROM caiquen_pcb WHERE id IN (?,?)", ids)

    def test_01_conversion(self):
        self.assertEqual(cq.ecumatics("CQ-V11-0004"), "ECUMATICS_V11_0004")
        self.assertEqual(cq.ecumatics("CQ-V1.1-0002"), "ECUMATICS_V1.1_0002")
        self.assertEqual(cq.ecu_txt("Ya existe CQ-V2-0003."), "Ya existe ECUMATICS_V2_0003.")

    def test_02_etiqueta_y_mensajes_sin_cq(self):
        self.assertEqual(self.man["etiqueta"], "ECUMATICS_V11_8862")
        r = self.c.post("/api/caiquen/pcb/manual", json={"version": "11", "serie": "8862"})
        self.assertEqual(r.status_code, 409)
        self.assertNotIn("CQ-", r.text)
        f = self.c.get("/api/caiquen/pcb/por-codigo", params={"codigo": "CQ-V11-8862"})   # búsqueda por CQ sigue sirviendo
        self.assertEqual((f.status_code, f.json()["pcb"]["etiqueta"]), (200, "ECUMATICS_V11_8862"))
        ev = self.c.get("/api/caiquen/eventos", params={"q": "8862"}).json()["items"]
        self.assertTrue(ev and all(e["etiqueta"] == "ECUMATICS_V11_8862" and "CQ-" not in (e["detalle"] or "") for e in ev))

    def test_03_excel_ecumatics_y_pareja(self):
        r = self.c.get("/api/caiquen/exportar", params={"lote": LOTE})
        self.assertEqual(r.status_code, 200, r.text)
        wb = load_workbook(io.BytesIO(r.content))
        ws = wb["Placas"]
        cab = [c.value for c in ws[1]]
        self.assertEqual(cab[0], "Tarjeta ECUMATICS")
        self.assertIn("Caiquén 212 (serie)", cab)
        self.assertIn("FW Caiquén 212", cab)
        filas = {f[0]: dict(zip(cab, f)) for f in ws.iter_rows(min_row=2, values_only=True)}
        self.assertEqual((filas["ECUMATICS_V11_8861"]["Caiquén 212 (serie)"], filas["ECUMATICS_V11_8861"]["FW Caiquén 212"]), ("28861", "3.0.1"))
        self.assertIn(filas["ECUMATICS_V11_8862"]["Caiquén 212 (serie)"], (None, ""))
        todo = [v for h in wb.worksheets for f in h.iter_rows(values_only=True) for v in f if isinstance(v, str)]
        self.assertFalse([v for v in todo if "CQ-V" in v], "el Excel no debe mostrar nombres CQ")


if __name__ == "__main__":
    unittest.main()
