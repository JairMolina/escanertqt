import _aislamiento  # noqa: F401  (debe ser lo primero)
"""v1.4.129: un consultor (con el módulo asignado) descarga los Excel de TODOS los módulos."""
import unittest

from app.database import db
from app.main import app
from app.modulos import MODULOS
from app.services import usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

EMAIL = "developer4@skyguardian.mx"
XLSX = "spreadsheetml"
DESCARGAS = [
    "/api/admin/export/excel", "/api/reporte-dia/excel?fecha=2026-12-01", "/api/inventario-tqtr/export", "/api/activos/exportar.xlsx",
    *[f"/api/{m}/exportar" for m in ("tpms", "antijammer", "speedlocker", "sigfox", "caiquen")],
    *[f"/api/{m}/costos/exportar" for m in ("tpms", "antijammer", "speedlocker", "sigfox", "caiquen")],
]


class TestConsultorDescargas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        usuarios.actualizar_cuenta(EMAIL, rol="consultor", modulos=[m["id"] for m in MODULOS])
        usuarios.limitador.reiniciar()
        cls.c = cliente_sin_sesion(app)
        r = cls.c.post("/api/auth/login", json={"email": EMAIL, "password": usuarios.CLAVE_INICIAL})
        assert r.status_code == 200, r.text

    @classmethod
    def tearDownClass(cls):
        usuarios.actualizar_cuenta(EMAIL, "administrador", None, None, ["escaner-tqt"])

    def test_descargas(self):
        for ruta in DESCARGAS:
            with self.subTest(ruta=ruta):
                r = self.c.get(ruta)
                self.assertNotIn(r.status_code, (401, 403), f"{ruta}: {r.text[:200]}")
                if r.status_code == 200:
                    self.assertIn(XLSX, r.headers.get("content-type", ""), ruta)



if __name__ == "__main__":
    unittest.main()
