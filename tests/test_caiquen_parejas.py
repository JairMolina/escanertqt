import _aislamiento  # noqa: F401  (debe ser lo primero)
"""Parejas Caiquén 212 + tarjeta ECUMATICS (v1.4.124)."""
import unittest

from app.database import db
from app.main import app
from app.services import caiquen_etiqueta as etq
from app.services import dymo_remoto, usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

EMAIL_CONSULTOR = "developer4@skyguardian.mx"
SERIES = ("8801", "8802", "8803", "8804", "8805", "8806")


def _login(email="developer@skyguardian.mx"):
    c = cliente_sin_sesion(app)
    r = c.post("/api/auth/login", json={"email": email, "password": usuarios.CLAVE_INICIAL})
    assert r.status_code == 200, r.text
    return c


class TestCaiquenParejas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        usuarios.limitador.reiniciar()
        cls.sin = cliente_sin_sesion(app)
        cls.c = _login()
        cls.id = {}
        for s in SERIES:
            r = cls.c.post("/api/caiquen/escanear", json={"codigo": f"ECUMATICS_V11_{s}"})
            assert r.status_code in (200, 201), r.text
            cls.id[s] = r.json()["pcb"]["id"]

    @classmethod
    def tearDownClass(cls):
        with db.transaction() as c:
            c.execute("DELETE FROM caiquen_parejas WHERE pcb_id IN (%s)" % ",".join("?" * len(cls.id)), list(cls.id.values()))
            c.execute("DELETE FROM caiquen_pcb WHERE id IN (%s)" % ",".join("?" * len(cls.id)), list(cls.id.values()))

    def _post(self, pcb, serie, imprimir=False, cli=None):
        return (cli or self.c).post("/api/caiquen/parejas", json={"pcb": pcb, "serie": serie, "imprimir": imprimir})

    def _sin_dymo(self):
        with db.get_db() as conn:
            dymo_remoto.init()
            conn.execute("UPDATE dymo_trabajos SET estado='cancelada' WHERE estado IN ('pendiente','enviada')")
            conn.execute("DELETE FROM dymo_agentes")

    def test_01_sin_sesion(self):
        self.assertIn(self.sin.get("/api/caiquen/parejas").status_code, (401, 403))

    def test_02_emparejar_ok_y_listado(self):
        r = self._post("ECUMATICS_V11_8801", " 12 345 ")
        self.assertEqual(r.status_code, 201, r.text)
        p = r.json()
        self.assertEqual((p["serie"], p["pcb"]["nombre"], p["pcb"]["etiqueta"]), ("12345", "CQ-V11-8801", "ECUMATICS_V11_8801"))
        self.assertFalse(p["impresion"]["ok"])
        d = self.c.get("/api/caiquen/parejas").json()
        self.assertEqual(d["parejas"][0]["id"], p["id"])   # más reciente primero
        self.assertNotIn("CQ-V11-8801", {x["nombre"] for x in d["sin_pareja"]})
        ev = self.c.get("/api/caiquen/eventos", params={"q": "CQ-V11-8801"}).json()
        self.assertIn("emparejada", str(ev))

    def test_03_serie_invalida(self):
        for s in ("1234", "123456", "12a45", "", "abcde"):
            r = self._post("ECUMATICS_V11_8802", s)
            self.assertEqual(r.status_code, 400, (s, r.text))
            self.assertEqual(r.json()["detail"], "El número de serie del Caiquén debe tener 5 dígitos.")

    def test_04_duplicados_y_404(self):
        self.assertEqual(self._post("ECUMATICS_V11_8802", "22222").status_code, 201)
        r = self._post("CQ-V11-8802", "33333")   # tarjeta ya emparejada
        self.assertEqual(r.status_code, 409)
        self.assertIn("22222", r.json()["detail"])
        r = self._post("ECUMATICS_V11_8803", "22222")   # serie ya usada
        self.assertEqual(r.status_code, 409)
        self.assertIn("ECUMATICS_V11_8802", r.json()["detail"])
        self.assertEqual(self._post("ECUMATICS_V11_8999", "44444").status_code, 404)
        self.assertEqual(self._post("basura", "44444").status_code, 404)
        self.assertEqual(self._post(f"#{self.id['8803']}", "44444").status_code, 201)   # «#id» como la lista
        self.assertEqual(self._post("#99999999", "44445").status_code, 404)
        self.assertEqual(self._post(self.id["8805"], "44446").status_code, 201)   # id numérico
        self.c.delete("/api/caiquen/parejas/%d" % next(p["id"] for p in self.c.get("/api/caiquen/parejas").json()["parejas"] if p["serie"] == "44446"))

    def test_05_consultor_no_escribe(self):
        usuarios.actualizar_cuenta(EMAIL_CONSULTOR, rol="consultor", modulos=["caiquen"])
        self.addCleanup(usuarios.actualizar_cuenta, EMAIL_CONSULTOR, "administrador", None, None, ["escaner-tqt"])
        usuarios.limitador.reiniciar()
        c = _login(EMAIL_CONSULTOR)
        self.assertEqual(c.get("/api/caiquen/parejas").status_code, 200)
        self.assertEqual(self._post("ECUMATICS_V11_8804", "55555", cli=c).status_code, 403)
        self.assertEqual(c.delete("/api/caiquen/parejas/1").status_code, 403)

    def test_06_deshacer(self):
        pid = self._post("ECUMATICS_V11_8804", "66666").json()["id"]
        self.assertEqual(self.c.delete(f"/api/caiquen/parejas/{pid}").json(), {"ok": True})
        self.assertEqual(self.c.delete(f"/api/caiquen/parejas/{pid}").status_code, 404)
        self.assertIn("CQ-V11-8804", {x["nombre"] for x in self.c.get("/api/caiquen/parejas").json()["sin_pareja"]})
        self.assertEqual(self._post("ECUMATICS_V11_8804", "66666").status_code, 201)   # se puede reutilizar
        self.assertIn("desemparejada", str(self.c.get("/api/caiquen/eventos", params={"q": "CQ-V11-8804"}).json()))

    def test_07_svg_y_qr(self):
        pid = self._post("ECUMATICS_V11_8805", "77777").json()["id"]
        r = self.c.get(f"/api/caiquen/parejas/{pid}/etiqueta.svg")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers["content-type"].startswith("image/svg+xml"))
        for t in ("CAIQUÉN 212", "SN 77777", "ECUMATICS_V11_8805"):
            self.assertIn(t, r.text)
        d = etq.datos_de({"serie": "77777", "pcb": {"etiqueta": "ECUMATICS_V11_8805"}})
        self.assertEqual(d["qr"], "CAIQUEN 212 SN 77777\nECUMATICS_V11_8805")
        self.assertEqual(self.c.get("/api/caiquen/parejas/999999/etiqueta.svg").status_code, 404)

    def test_08_imprimir_sin_y_con_dymo(self):
        self._sin_dymo()
        r = self._post("ECUMATICS_V11_8806", "88888", imprimir=True)
        self.assertEqual(r.status_code, 201, r.text)
        self.assertFalse(r.json()["impresion"]["ok"])
        self.assertTrue(r.json()["impresion"]["mensaje"])
        pid = r.json()["id"]
        self.assertIn(pid, [p["id"] for p in self.c.get("/api/caiquen/parejas").json()["parejas"]])   # guardada
        self.assertEqual(self.c.post(f"/api/caiquen/parejas/{pid}/imprimir").status_code, 503)
        ag = dymo_remoto.agente_crear("Raspberry CQ")
        dymo_remoto.latido(ag["id"], {"impresora_ok": True})
        self.assertTrue(self.c.get("/api/caiquen/etiquetas/estado").json()["disponible"])
        r = self.c.post(f"/api/caiquen/parejas/{pid}/imprimir")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["ok"])
        j = dymo_remoto.tomar(ag["id"])
        self.assertEqual((j["tipo"], j["params"]), ("caiquen", {"serie": "88888", "etiqueta": "ECUMATICS_V11_8806"}))
        s = self.c.get(f"/api/dymo/remoto/agente/trabajos/{j['id']}/svg", headers={"Authorization": "Bearer " + ag["token"]})
        self.assertEqual(s.status_code, 200, s.text)
        self.assertIn("SN 88888", s.text)
        impresa = next(p for p in self.c.get("/api/caiquen/parejas").json()["parejas"] if p["id"] == pid)["impresa_en"]
        self.assertTrue(impresa)


class TestCaiquenParejasExtra(unittest.TestCase):
    """Casos añadidos v1.4.124: espacios, ceros a la izquierda, re-emparejar, listado y QR/SVG.
    Placas propias ECUMATICS_V11_8901..8910 (distintas de las de TestCaiquenParejas)."""
    NUMS = ["89%02d" % i for i in range(1, 11)]

    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        usuarios.limitador.reiniciar()
        cls.c = _login()
        cls.id = {}
        for s in cls.NUMS:
            r = cls.c.post("/api/caiquen/escanear", json={"codigo": f"ECUMATICS_V11_{s}"})
            assert r.status_code in (200, 201), r.text
            cls.id[s] = r.json()["pcb"]["id"]

    @classmethod
    def tearDownClass(cls):
        with db.transaction() as c:
            c.execute("DELETE FROM caiquen_parejas WHERE pcb_id IN (%s)" % ",".join("?" * len(cls.id)), list(cls.id.values()))
            c.execute("DELETE FROM caiquen_pcb WHERE id IN (%s)" % ",".join("?" * len(cls.id)), list(cls.id.values()))

    def _post(self, pcb, serie):
        return self.c.post("/api/caiquen/parejas", json={"pcb": pcb, "serie": serie, "imprimir": False})

    def _deshacer(self, pid):
        self.c.delete(f"/api/caiquen/parejas/{pid}")

    def _listado(self):
        return self.c.get("/api/caiquen/parejas").json()

    def test_01_espacios_alrededor_se_quitan(self):
        r = self._post("ECUMATICS_V11_8901", "  12345  ")
        self.assertEqual(r.status_code, 201, r.text)
        pid = r.json()["id"]
        self.addCleanup(self._deshacer, pid)
        self.assertEqual(r.json()["serie"], "12345")
        guardada = next(p for p in self._listado()["parejas"] if p["id"] == pid)
        self.assertEqual(guardada["serie"], "12345")

    def test_02_serie_00001_conserva_ceros(self):
        r = self._post("ECUMATICS_V11_8902", "00001")
        self.assertEqual(r.status_code, 201, r.text)
        pid = r.json()["id"]
        self.addCleanup(self._deshacer, pid)
        self.assertEqual(r.json()["serie"], "00001")
        guardada = next(p for p in self._listado()["parejas"] if p["id"] == pid)
        self.assertEqual(guardada["serie"], "00001")

    def test_03_reemparejar_tras_deshacer(self):
        p1 = self._post("ECUMATICS_V11_8903", "23456").json()
        self._deshacer(p1["id"])
        # misma tarjeta con otra serie
        r = self._post("ECUMATICS_V11_8903", "34567")
        self.assertEqual(r.status_code, 201, r.text)
        p2 = r.json()["id"]
        self.addCleanup(self._deshacer, p2)
        self.assertEqual(r.json()["serie"], "34567")
        # misma serie (ya libre tras deshacer p1) con otra tarjeta
        r = self._post("ECUMATICS_V11_8904", "23456")
        self.assertEqual(r.status_code, 201, r.text)
        p3 = r.json()["id"]
        self.addCleanup(self._deshacer, p3)
        self.assertEqual(r.json()["serie"], "23456")
        # la serie 34567 sigue ocupada por 8903: otra tarjeta no puede usarla
        self.assertEqual(self._post("ECUMATICS_V11_8905", "34567").status_code, 409)

    def test_04_listado_sin_pareja_y_vuelta_tras_deshacer(self):
        pid = self._post("ECUMATICS_V11_8906", "45678").json()["id"]
        d = self._listado()
        self.assertIn(pid, [p["id"] for p in d["parejas"]])
        self.assertNotIn("CQ-V11-8906", {x["nombre"] for x in d["sin_pareja"]})
        self.assertEqual(self.c.delete(f"/api/caiquen/parejas/{pid}").json(), {"ok": True})
        d = self._listado()
        self.assertNotIn(pid, [p["id"] for p in d["parejas"]])
        self.assertIn("CQ-V11-8906", {x["nombre"] for x in d["sin_pareja"]})

    def test_05_qr_y_svg_con_serie_5_digitos(self):
        pid = self._post("ECUMATICS_V11_8907", "12345").json()["id"]
        self.addCleanup(self._deshacer, pid)
        r = self.c.get(f"/api/caiquen/parejas/{pid}/etiqueta.svg")
        self.assertEqual(r.status_code, 200)
        self.assertIn("12345", r.text)
        self.assertIn("ECUMATICS_V11_8907", r.text)
        d = etq.datos_de({"serie": "12345", "pcb": {"etiqueta": "ECUMATICS_V11_8907"}})
        self.assertIn("12345", d["qr"])
        self.assertIn("ECUMATICS_V11_", d["qr"])

    def test_06_eliminar_placa_emparejada_da_409(self):
        """FK caiquen_parejas.pcb_id: borrar una placa emparejada daba 500 (y en masa «Nombre duplicado»)."""
        pid = self._post("ECUMATICS_V11_8908", "56789").json()["id"]
        self.addCleanup(self._deshacer, pid)
        r = self.c.delete(f"/api/caiquen/pcb/{self.id['8908']}")
        self.assertEqual(r.status_code, 409, r.text)
        self.assertIn("56789", r.json()["detail"])
        r = self.c.post("/api/caiquen/pcb/masa", json={"ids": [self.id["8908"], self.id["8909"]], "accion": "eliminar"})
        self.assertEqual(r.status_code, 409, r.text)
        self.assertIn("56789", r.json()["detail"])
        self.assertIn(pid, [p["id"] for p in self._listado()["parejas"]])   # nada cambió (todo o nada)
        self.assertIn("CQ-V11-8909", {x["nombre"] for x in self._listado()["sin_pareja"]})

    def test_07_id_fuera_de_rango_da_404(self):
        """Un entero mayor que INTEGER de SQLite daba OverflowError (500)."""
        for ref in (10 ** 20, 0, -5):
            self.assertEqual(self._post(ref, "67890").status_code, 404, ref)


if __name__ == "__main__":
    unittest.main()
