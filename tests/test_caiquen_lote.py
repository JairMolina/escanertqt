import _aislamiento  # noqa: F401  (debe ser lo primero)
"""Recibir por lotes de Caiquén: tarjetas ECUMATICS y Caiquén 212 (vista previa + confirmación, series internas X#####)."""
import re
import unittest

from app.database import db
from app.main import app
from app.services import dymo_remoto, usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

EMAIL_CONSULTOR = "developer4@skyguardian.mx"
SERIES = ("9601", "9602", "9603", "9604")
LOTE_SERIE = [f"ECUMATICS_V11_{s}" for s in SERIES]


def _login(email="developer@skyguardian.mx"):
    c = cliente_sin_sesion(app)
    r = c.post("/api/auth/login", json={"email": email, "password": usuarios.CLAVE_INICIAL})
    assert r.status_code == 200, r.text
    return c


class TestCaiquenLote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        usuarios.limitador.reiniciar()
        cls.sin = cliente_sin_sesion(app)
        cls.c = _login()
        usuarios.actualizar_cuenta(EMAIL_CONSULTOR, rol="consultor", modulos=["caiquen"])
        cls.addClassCleanup(usuarios.actualizar_cuenta, EMAIL_CONSULTOR, "administrador", None, None, ["escaner-tqt"])
        cls.consultor = _login(EMAIL_CONSULTOR)
        with db.get_db() as conn:
            dymo_remoto.init()
            conn.execute("UPDATE dymo_trabajos SET estado='cancelada' WHERE estado IN ('pendiente','enviada')")
            conn.execute("DELETE FROM dymo_agentes")

    @classmethod
    def tearDownClass(cls):
        with db.transaction() as c:
            c.execute("DELETE FROM caiquen_parejas WHERE pcb_id IN (SELECT id FROM caiquen_pcb WHERE nombre LIKE 'CQ-V11-96%')")
            c.execute("DELETE FROM caiquen_eventos WHERE nombre LIKE 'CQ-V11-96%'")
            c.execute("DELETE FROM caiquen_212_sueltos WHERE lote = 'prueba-sueltos'")
            c.execute("DELETE FROM caiquen_pcb WHERE nombre LIKE 'CQ-V11-96%'")

    def _tarjetas(self, texto, confirmar=False, cli=None):
        return (cli or self.c).post("/api/caiquen/pcb/lote", json={"texto": texto, "version": "11", "confirmar": confirmar})

    def _parejas(self, texto, confirmar=False, **kw):
        body = {"texto": texto, "version": "11", "confirmar": confirmar, **kw}
        return self.c.post("/api/caiquen/parejas/lote", json=body)

    def _conteo_pcb(self):
        with db.get_db() as c:
            return c.execute("SELECT COUNT(*) FROM caiquen_pcb WHERE nombre LIKE 'CQ-V11-96%'").fetchone()[0]

    # ---- escaneo con versión explícita
    def test_01_serie_sola_sin_version_es_invalida(self):
        r = self.c.post("/api/caiquen/escanear", json={"codigo": "9601"})
        self.assertEqual(r.json()["resultado"], "INVALIDA", r.text)
        self.assertIn("versión", r.json()["mensaje"])

    def test_02_serie_sola_con_version_11(self):
        r = self.c.post("/api/caiquen/escanear", json={"codigo": "9601", "version": "11"})
        self.assertEqual(r.json()["resultado"], "AGREGADA", r.text)
        self.assertEqual(r.json()["pcb"]["etiqueta"], "ECUMATICS_V11_9601")

    # ---- lote de tarjetas
    def test_10_vista_previa_no_escribe(self):
        antes = self._conteo_pcb()
        r = self._tarjetas("\n".join(LOTE_SERIE))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["resumen"]["nuevas"], 3)   # 9601 ya existe por test_02
        self.assertEqual(self._conteo_pcb(), antes)

    def test_11_confirmar_y_repetidas(self):
        texto = "\n".join(LOTE_SERIE) + "\nECUMATICS_V11_9603\n9604\n# comentario\n\n"
        r = self._tarjetas(texto, confirmar=True).json()
        res = r["resumen"]
        self.assertEqual(res["agregadas"], 3, r)            # 9602, 9603, 9604
        self.assertEqual(res["repetidas"], 1, r)            # 9601 ya existía (test_02)
        self.assertEqual(res["duplicadas_en_lote"], 2, r)   # 9603 y 9604 otra vez en el mismo lote
        self.assertFalse(any("CQ-" in it["mensaje"] or "CQ-" in it["texto"] for it in r["items"]))

    def test_12_idempotente_al_repetir(self):
        r = self._tarjetas("\n".join(LOTE_SERIE), confirmar=True).json()
        self.assertEqual(r["resumen"]["agregadas"], 0)
        self.assertEqual(r["resumen"]["nuevas"], 0)

    def test_13_linea_invalida_no_bloquea_al_resto(self):
        r = self._tarjetas("0000\n12345\nabc\nECUMATICS_V11_9605", confirmar=True).json()
        self.assertEqual(r["resumen"]["invalidas"], 3, r)
        self.assertEqual(r["resumen"]["agregadas"], 1, r)
        self.assertEqual(r["items"][0]["linea"], 1)
        self.assertEqual(r["items"][3]["linea"], 4)

    def test_14_mas_de_500_lineas_es_422(self):
        r = self._tarjetas("\n".join(f"ECUMATICS_V11_{i:04d}" for i in range(1, 502)))
        self.assertEqual(r.status_code, 422, r.text)

    # ---- lote de Caiquén 212
    def test_20_vista_previa_parejas_no_escribe(self):
        r = self._parejas("ECUMATICS_V11_9601 12345\nECUMATICS_V11_9602\t-").json()
        self.assertEqual(r["resumen"]["validas"], 2, r)
        self.assertEqual(r["resumen"]["sin_serie"], 1, r)
        self.assertEqual(r["items"][1]["resultado"], "SIN_SERIE")

    def test_21_confirmar_fabricante_e_interna_monotonica(self):
        r = self._parejas("ECUMATICS_V11_9601 12345\nECUMATICS_V11_9602 -\nECUMATICS_V11_9603 -", confirmar=True).json()
        self.assertEqual(r["resumen"]["emparejadas"], 3, r)
        self.assertEqual(r["items"][0]["serie_origen"], "fabricante")
        s1, s2 = r["items"][1]["serie"], r["items"][2]["serie"]
        self.assertRegex(s1, r"^\d{5}$")   # v1.4.136: serie interna numérica 00001…09999
        self.assertRegex(s2, r"^\d{5}$")
        self.assertLess(int(s1), 10000)
        self.assertGreater(int(s2), int(s1))
        self.assertEqual(r["items"][1]["serie_origen"], "interna")

    def test_22_conflictos(self):
        r = self._parejas("ECUMATICS_V11_9601 22222\nECUMATICS_V11_9604 12345", confirmar=False).json()
        self.assertEqual(r["items"][0]["resultado"], "CONFLICTO", r)   # 9601 ya emparejada con 12345
        self.assertEqual(r["items"][1]["resultado"], "CONFLICTO", r)   # 12345 ya usada por otra tarjeta

    def test_23_serie_de_4_o_6_digitos_es_invalida(self):
        r = self._parejas("ECUMATICS_V11_9604 1234", confirmar=False).json()
        self.assertEqual(r["items"][0]["resultado"], "INVALIDA", r)

    def test_24_tarjeta_inexistente_sin_alta_es_conflicto(self):
        r = self._parejas("ECUMATICS_V11_9699 55555", alta_tarjeta=False).json()
        self.assertEqual(r["items"][0]["resultado"], "CONFLICTO", r)

    def test_25_serie_x_no_emitida_es_invalida(self):
        r = self._parejas("ECUMATICS_V11_9604 X09999", confirmar=False).json()
        self.assertEqual(r["items"][0]["resultado"], "INVALIDA", r)

    def test_26_imprimir_sin_dymo_deja_pendientes(self):
        r = self._parejas("ECUMATICS_V11_9604 -", confirmar=True, imprimir=True).json()
        self.assertEqual(r["resumen"]["emparejadas"], 1, r)
        self.assertEqual(r["impresion"]["enviadas"], 0, r)
        self.assertEqual(len(r["impresion"]["pendientes"]), 1, r)

    def test_27_rango_sin_serie_y_con_serie_aparece_en_inventario(self):
        """v1.4.136: el modo Rango manda «tarjeta serie|-»; el inventario muestra la serie y el FW del 212."""
        texto = "9610 -\n9611 54321\n9612 -"
        prev = self._parejas(texto).json()
        self.assertEqual(prev["resumen"]["validas"], 3, prev)   # las sin serie cuentan como válidas
        self.assertEqual(prev["resumen"]["sin_serie"], 2, prev)
        r = self._parejas(texto, confirmar=True, fw="2.1.0").json()
        self.assertEqual(r["resumen"]["emparejadas"], 3, r)
        series = [it["serie"] for it in r["items"]]
        self.assertRegex(series[0], r"^\d{5}$")
        self.assertEqual(series[1], "54321")
        self.assertRegex(series[2], r"^\d{5}$")
        self.assertGreater(int(series[2]), int(series[0]))
        inv = self.c.get("/api/caiquen/pcb", params={"q": "CQ-V11-961", "limit": 50}).json()["items"]
        por_nombre = {x["nombre"]: x for x in inv}
        self.assertEqual(por_nombre["CQ-V11-9611"]["serie_212"], "54321", inv)
        self.assertEqual(por_nombre["CQ-V11-9611"]["fw_212"], "2.1.0", inv)
        self.assertRegex(por_nombre["CQ-V11-9610"]["serie_212"], r"^\d{5}$", inv)

    def test_40_sueltos_sin_tarjeta_y_emparejar_despues(self):
        """v1.4.136: rango sin tarjeta: serie que trae o vacía (siguiente libre); luego se empareja con su tarjeta."""
        base = {"fw": "2.1.0", "lote": "prueba-sueltos", "confirmar": False}
        prev = self.c.post("/api/caiquen/212/lote", json={**base, "series": ["", "77701", "", "77701"]}).json()
        self.assertEqual(prev["items"][0]["resultado"], "SIN_SERIE", prev)
        self.assertEqual(prev["items"][1]["resultado"], "VALIDA", prev)
        self.assertEqual(prev["items"][3]["resultado"], "DUPLICADA_EN_LOTE", prev)
        auto1 = prev["items"][0]["serie"]
        self.assertRegex(auto1, r"^\d{5}$")
        self.assertNotEqual(prev["items"][2]["serie"], auto1)
        self.assertGreater(int(prev["items"][2]["serie"]), int(auto1))
        r = self.c.post("/api/caiquen/212/lote", json={**base, "series": ["", "77701", "", "77701"], "confirmar": True}).json()
        self.assertEqual(r["resumen"]["validas"], 3, r)   # dos sin serie + 77701; la repetida no entra
        sueltos = {x["serie"]: x for x in self.c.get("/api/caiquen/parejas").json()["sueltos_212"]}
        self.assertIn("77701", sueltos)
        self.assertEqual(sueltos["77701"]["fw"], "2.1.0")
        # una serie que ya existe como suelto es conflicto
        c2 = self.c.post("/api/caiquen/212/lote", json={**base, "series": ["77701"]}).json()
        self.assertEqual(c2["items"][0]["resultado"], "CONFLICTO", c2)
        # emparejar con tarjeta saca el Caiquén de la lista sin tarjeta
        emp = self._parejas("ECUMATICS_V11_9605 77701", confirmar=True).json()
        self.assertEqual(emp["resumen"]["emparejadas"], 1, emp)
        self.assertNotIn("77701", {x["serie"] for x in self.c.get("/api/caiquen/parejas").json()["sueltos_212"]})
        # quitar uno por error
        otro = [x for x in self.c.get("/api/caiquen/parejas").json()["sueltos_212"] if x["lote"] == "prueba-sueltos"][0]
        self.assertEqual(self.c.delete(f"/api/caiquen/212/sueltos/{otro['id']}").status_code, 200)
        self.assertEqual(self.c.delete("/api/caiquen/212/sueltos/999999").status_code, 404)

    def test_42_inventario_212_incluye_sueltos_y_resumen(self):
        antes = self.c.get("/api/caiquen/resumen").json()["c212"]
        r = self.c.post("/api/caiquen/212/lote", json={"series": ["77750", "77751"], "lote": "inv-212", "confirmar": True})
        self.assertEqual(r.status_code, 200, r.text)
        inv = self.c.get("/api/caiquen/212/inventario")
        self.assertEqual(inv.status_code, 200, inv.text)
        sueltos = {x["serie"] for x in inv.json()["items"] if x["tipo"] == "suelto"}
        self.assertTrue({"77750", "77751"} <= sueltos)
        despues = self.c.get("/api/caiquen/resumen").json()["c212"]
        self.assertEqual(despues["sin_tarjeta"], antes["sin_tarjeta"] + 2)
        self.assertEqual(despues["total"], antes["total"] + 2)
        self.assertEqual(self.consultor.get("/api/caiquen/212/inventario").status_code, 200)

    def test_41_consultor_no_registra_sueltos(self):
        self.assertEqual(self.consultor.post("/api/caiquen/212/lote", json={"series": ["", ""]}).status_code, 403)

    def test_30_consultor_no_puede_escribir(self):
        self.assertEqual(self._tarjetas("ECUMATICS_V11_9699", cli=self.consultor).status_code, 403)
        self.assertEqual(self.consultor.post("/api/caiquen/parejas/lote", json={"texto": "x 12345"}).status_code, 403)
        self.assertEqual(self.consultor.post("/api/caiquen/parejas/imprimir", json={"ids": [1]}).status_code, 403)

    def test_31_sin_sesion(self):
        self.assertIn(self.sin.post("/api/caiquen/pcb/lote", json={"texto": "x"}).status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
