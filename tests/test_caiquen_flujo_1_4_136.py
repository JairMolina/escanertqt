import _aislamiento  # noqa: F401  (debe ser lo primero)
"""v1.4.136 (auditoría de flujo Caiquén): series asignadas X#####, deshacer pareja, herencia de FW/lote, vista previa con la
serie real, idempotencia, topes de 1000, siguiente-serie, alta_tarjeta + aviso, resumen, hoja «Parejas» y consultor sin escrituras."""
import io
import re
import unittest

from app.database import db
from app.main import app
from app.services import caiquen_parejas as pj
from app.services import usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

EMAIL_CONSULTOR = "developer4@skyguardian.mx"
LOTE = "flujo136"


def _login(email="developer@skyguardian.mx"):
    c = cliente_sin_sesion(app)
    r = c.post("/api/auth/login", json={"email": email, "password": usuarios.CLAVE_INICIAL})
    assert r.status_code == 200, r.text
    return c


def _n(serie):
    return int(serie[1:])


class TestFlujo136(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        usuarios.limitador.reiniciar()
        cls.c = _login()
        usuarios.actualizar_cuenta(EMAIL_CONSULTOR, rol="consultor", modulos=["caiquen"])
        cls.addClassCleanup(usuarios.actualizar_cuenta, EMAIL_CONSULTOR, "administrador", None, None, ["escaner-tqt"])
        cls.consultor = _login(EMAIL_CONSULTOR)

    @classmethod
    def tearDownClass(cls):
        with db.transaction() as c:
            c.execute("DELETE FROM caiquen_parejas WHERE pcb_id IN (SELECT id FROM caiquen_pcb WHERE nombre LIKE 'CQ-V12-97%')")
            c.execute("DELETE FROM caiquen_eventos WHERE nombre LIKE 'CQ-V12-97%'")
            c.execute("DELETE FROM caiquen_212_sueltos WHERE lote LIKE ?", (LOTE + "%",))
            c.execute("DELETE FROM caiquen_pcb WHERE nombre LIKE 'CQ-V12-97%'")

    # ---- utilidades
    @staticmethod
    def _borrar(sql):
        with db.transaction() as c:
            c.execute(sql)

    def _tarjeta(self, n, estado=None):
        r = self.c.post("/api/caiquen/escanear", json={"codigo": f"ECUMATICS_V12_{n}", "lote": LOTE})
        self.assertEqual(r.status_code, 200, r.text)
        pid = r.json()["pcb"]["id"]
        if estado:
            self.assertEqual(self.c.patch(f"/api/caiquen/pcb/{pid}", json={"estado": estado}).status_code, 200)
        return pid

    def _sueltos(self, series, confirmar=True, **kw):
        return self.c.post("/api/caiquen/212/lote", json={"series": series, "lote": kw.pop("lote", LOTE), "confirmar": confirmar, **kw})

    def _siguiente(self):
        r = self.c.get("/api/caiquen/212/siguiente-serie")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["serie"]

    def _en_sueltos(self, serie):
        return next((x for x in self.c.get("/api/caiquen/parejas").json()["sueltos_212"] if x["serie"] == serie), None)

    # ---- B1 / B8
    def test_01_siguiente_serie_es_x_y_no_reserva(self):
        a = self._siguiente()
        self.assertRegex(a, r"^X\d{5}$")
        self.assertEqual(self._siguiente(), a)   # solo lectura
        self.assertEqual(self.consultor.get("/api/caiquen/212/siguiente-serie").status_code, 200)

    def test_02_asignadas_son_monotonas_y_avanza_el_contador(self):
        a = self._siguiente()
        r = self._sueltos(["", "", ""]).json()
        series = [it["serie"] for it in r["items"]]
        self.assertEqual(series, [f"X{_n(a) + i:05d}" for i in range(3)])
        self.assertEqual(self._siguiente(), f"X{_n(a) + 3:05d}")
        # quitar el último no reutiliza su serie
        suelto = self._en_sueltos(series[2])
        self.assertEqual(self.c.delete(f"/api/caiquen/212/sueltos/{suelto['id']}").status_code, 200)
        self.assertEqual(self._siguiente(), f"X{_n(a) + 3:05d}")

    def test_03_serie_de_fabrica_no_avanza_el_contador(self):
        antes = self._siguiente()
        self.assertEqual(self._sueltos(["88801", "88802"]).status_code, 200)
        self.assertEqual(self._siguiente(), antes)

    def test_04_internas_legadas_0000N_cuentan_y_siguen_validas(self):
        with db.transaction() as c:   # una interna legada ya emitida y registrada como Caiquén 212 sin tarjeta
            c.execute("INSERT INTO caiquen_212_sueltos(serie, fw, lote, serie_origen) VALUES ('00003', NULL, ?, 'interna')", (LOTE,))
            c.execute("INSERT INTO caiquen_eventos(pcb_id, nombre, accion, detalle) VALUES (NULL, '', 'SERIE_INTERNA', '00003')")
        self.addCleanup(self._borrar, "DELETE FROM caiquen_212_sueltos WHERE serie = '00003'")
        self.assertGreaterEqual(_n(self._siguiente()), 4)
        pid = self._tarjeta("9701")
        r = self.c.post("/api/caiquen/parejas", json={"pcb": pid, "serie": "00003"})   # sigue emparejándose y conserva su origen
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual((r.json()["serie"], r.json()["serie_origen"]), ("00003", "interna"))
        self.assertIsNone(self._en_sueltos("00003"))
        self.assertEqual(self._sueltos(["00003"], confirmar=False).json()["items"][0]["resultado"], "CONFLICTO")

    def test_05_etiqueta_con_serie_x(self):
        from app.services import caiquen_etiqueta as etq
        d = etq.datos_de({"serie": "X00008", "pcb": {"etiqueta": "ECUMATICS_V12_9702"}})
        self.assertEqual(d["qr"], "CAIQUEN 212 SN X00008\nECUMATICS_V12_9702")
        self.assertIn("X00008", etq.svg(d))

    # ---- B5 vista previa con la serie real
    def test_10_vista_previa_sueltos_trae_serie_y_resumen(self):
        a = self._siguiente()
        prev = self._sueltos(["77001", "", "", "77001", "abc"], confirmar=False).json()
        self.assertEqual([it["serie"] for it in prev["items"][:3]], ["77001", a, f"X{_n(a) + 1:05d}"])
        res = prev["resumen"]
        self.assertEqual((res["traen_serie"], res["asignadas"], res["conflictos"], res["invalidas"]), (1, 2, 0, 1), res)
        self.assertEqual((res["primera_asignada"], res["ultima_asignada"]), (a, f"X{_n(a) + 1:05d}"))
        self.assertEqual(self._siguiente(), a)   # la vista previa no reserva
        conf = self._sueltos(["77001", "", "", "77001", "abc"]).json()
        self.assertEqual([it["serie"] for it in conf["items"][:3]], ["77001", a, f"X{_n(a) + 1:05d}"])
        self.assertEqual(conf["resumen"]["primera_asignada"], a)

    def test_11_vista_previa_parejas_igual_a_confirmar(self):
        self._tarjeta("9703")
        texto = "ECUMATICS_V12_9703 -\nECUMATICS_V12_9704 66001\nECUMATICS_V12_9705 -"
        body = {"texto": texto, "version": "12", "lote": LOTE}
        prev = self.c.post("/api/caiquen/parejas/lote", json={**body, "confirmar": False}).json()
        series = [it["serie"] for it in prev["items"]]
        self.assertRegex(series[0], r"^X\d{5}$")
        self.assertEqual(series[1], "66001")
        self.assertEqual(_n(series[2]), _n(series[0]) + 1)
        res = prev["resumen"]
        self.assertEqual((res["traen_serie"], res["asignadas"], res["primera_asignada"], res["ultima_asignada"]),
                         (1, 2, series[0], series[2]))
        self.assertEqual(self._siguiente(), series[0])
        conf = self.c.post("/api/caiquen/parejas/lote", json={**body, "confirmar": True}).json()
        self.assertEqual([it["serie"] for it in conf["items"]], series)
        self.assertEqual(conf["resumen"]["asignadas"], 2)
        self.assertEqual(conf["resumen"]["emparejadas"], 3)

    # ---- B6
    def test_12_guion_sobre_tarjeta_ya_emparejada_es_sin_cambio(self):
        self._tarjeta("9706")
        body = {"texto": "ECUMATICS_V12_9706 -", "version": "12", "lote": LOTE, "confirmar": True}
        s1 = self.c.post("/api/caiquen/parejas/lote", json=body).json()["items"][0]["serie"]
        antes = self._siguiente()
        for conf in (False, True):
            r = self.c.post("/api/caiquen/parejas/lote", json={**body, "confirmar": conf}).json()
            self.assertEqual((r["items"][0]["resultado"], r["items"][0]["serie"]), ("SIN_CAMBIO", s1), r)
            self.assertEqual((r["resumen"]["conflictos"], r["resumen"]["ya_emparejadas"]), (0, 1))
        self.assertEqual(self._siguiente(), antes)   # no gastó ninguna serie
        otra = self.c.post("/api/caiquen/parejas/lote", json={**body, "texto": "ECUMATICS_V12_9706 99999"}).json()
        self.assertEqual(otra["items"][0]["resultado"], "CONFLICTO")   # otra serie distinta sí es conflicto

    # ---- B3 / B2
    def test_20_emparejar_suelto_hereda_fw_y_lote(self):
        self.assertEqual(self._sueltos(["77020"], fw="3.4.5", lote=LOTE + "-a").status_code, 200)
        pid = self._tarjeta("9707", "PROGRAMADA")
        r = self.c.post("/api/caiquen/parejas", json={"pcb": pid, "serie": "77020"})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual((r.json()["fw"], r.json()["lote"]), ("3.4.5", LOTE + "-a"))
        self.assertIsNone(r.json()["aviso"])
        self.assertIsNone(self._en_sueltos("77020"))
        pid2 = self._tarjeta("9708", "PROGRAMADA")
        self._sueltos(["77021"], fw="1.0", lote=LOTE + "-a")
        r2 = self.c.post("/api/caiquen/parejas", json={"pcb": pid2, "serie": "77021", "fw": "9.9"})
        self.assertEqual(r2.json()["fw"], "9.9")   # el fw de la petición manda

    def test_21_deshacer_devuelve_el_212_a_sin_tarjeta(self):
        self._sueltos(["77030"], fw="2.0.1", lote=LOTE + "-b")
        pid = self._tarjeta("9709", "PROGRAMADA")
        par = self.c.post("/api/caiquen/parejas", json={"pcb": pid, "serie": "77030"}).json()
        self.assertEqual(self.c.delete(f"/api/caiquen/parejas/{par['id']}").json(), {"ok": True})
        s = self._en_sueltos("77030")
        self.assertIsNotNone(s)
        self.assertEqual((s["fw"], s["lote"], s["serie_origen"]), ("2.0.1", LOTE + "-b", "fabricante"))
        ev = self.c.get("/api/caiquen/eventos", params={"q": "9709"}).json()["items"]
        self.assertIn("desemparejada", [e["accion"] for e in ev])
        # una asignada por TQT también vuelve, con su origen, y no se reutiliza
        pid2 = self._tarjeta("9710", "PROGRAMADA")
        par2 = self.c.post("/api/caiquen/parejas", json={"pcb": pid2, "serie": "", "sin_serie": True, "fw": "1.1"}).json()
        x = par2["serie"]
        self.assertRegex(x, r"^X\d{5}$")
        self.c.delete(f"/api/caiquen/parejas/{par2['id']}")
        s2 = self._en_sueltos(x)
        self.assertEqual((s2["fw"], s2["serie_origen"]), ("1.1", "interna"))
        self.assertNotEqual(self._siguiente(), x)
        # y se puede volver a emparejar con otra tarjeta
        pid3 = self._tarjeta("9711", "PROGRAMADA")
        self.assertEqual(self.c.post("/api/caiquen/parejas", json={"pcb": pid3, "serie": x}).status_code, 201)

    # ---- B7
    def test_30_topes_de_1000(self):
        self.assertEqual(self._sueltos([""] * 1001, confirmar=False).status_code, 422)
        self.assertEqual(self.c.post("/api/caiquen/pcb/lote", json={"texto": "\n".join(f"12{i:04d}" for i in range(1001))}).status_code, 422)
        self.assertEqual(self.c.post("/api/caiquen/parejas/lote", json={"texto": "\n".join(f"ECUMATICS_V12_{i:04d} -" for i in range(1, 1002))}).status_code, 422)
        self.assertEqual(self.c.post("/api/caiquen/parejas/imprimir", json={"ids": list(range(1, 1002))}).status_code, 422)
        self.assertEqual(self.c.post("/api/caiquen/parejas/imprimir", json={"ids": list(range(900000, 901000))}).status_code, 200)

    def test_31_mil_sueltos_sin_serie_en_una_transaccion(self):
        a = self._siguiente()
        r = self._sueltos([""] * 1000, lote=LOTE + "-mil")
        self.assertEqual(r.status_code, 200, r.text)
        series = [it["serie"] for it in r.json()["items"]]
        self.assertEqual(series, [f"X{_n(a) + i:05d}" for i in range(1000)])
        self.assertEqual(r.json()["resumen"]["asignadas"], 1000)
        self.assertEqual(self._siguiente(), f"X{_n(a) + 1000:05d}")

    # ---- B9
    def test_40_post_parejas_validacion_422_alta_y_aviso(self):
        self.assertEqual(self.c.post("/api/caiquen/parejas", json={"pcb": 1, "serie": "12"}).status_code, 422)
        self.assertEqual(self.c.post("/api/caiquen/parejas", json={"pcb": 1, "serie": "12345", "fw": "<x>"}).status_code, 422)
        # sin alta_tarjeta, una tarjeta nueva es 404; con ella se registra y empareja
        self.assertEqual(self.c.post("/api/caiquen/parejas", json={"pcb": "ECUMATICS_V12_9712", "serie": "55123"}).status_code, 404)
        r = self.c.post("/api/caiquen/parejas", json={"pcb": "ECUMATICS_V12_9712", "serie": "55123", "alta_tarjeta": True, "lote": LOTE})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["pcb"]["etiqueta"], "ECUMATICS_V12_9712")
        self.assertIn("no Programada", r.json()["aviso"])   # recién recibida: avisa, no bloquea
        self.assertTrue(self.c.get("/api/caiquen/pcb/por-codigo", params={"codigo": "ECUMATICS_V12_9712"}).json())
        # alta_tarjeta con texto que no es una tarjeta: 422 y no deja nada a medias
        self.assertEqual(self.c.post("/api/caiquen/parejas", json={"pcb": "hola", "serie": "55124", "alta_tarjeta": True}).status_code, 422)

    def test_41_baja_bloquea_con_422(self):
        pid = self._tarjeta("9713", "BAJA")
        r = self.c.post("/api/caiquen/parejas", json={"pcb": pid, "serie": "55125"})
        self.assertEqual(r.status_code, 422, r.text)
        self.assertIn("baja", r.json()["detail"])
        self.assertIsNone(self.c.get(f"/api/caiquen/pcb/{pid}/pareja").json())

    # ---- B10
    def test_50_resumen_pendientes(self):
        antes = self.c.get("/api/caiquen/resumen").json()
        for k in ("parejas_sin_imprimir", "sin_firmware", "sin_pareja", "sueltos_212"):
            self.assertIn(k, antes)
        self.assertEqual(antes["sueltos_212"], antes["c212"]["sin_tarjeta"])
        pid = self._tarjeta("9714")
        self._sueltos(["77050"])
        mid = self.c.get("/api/caiquen/resumen").json()
        self.assertEqual((mid["sin_firmware"], mid["sin_pareja"], mid["sueltos_212"]),
                         (antes["sin_firmware"] + 1, antes["sin_pareja"] + 1, antes["sueltos_212"] + 1))
        self.assertEqual(self.c.post("/api/caiquen/parejas", json={"pcb": pid, "serie": "77050"}).status_code, 201)
        fin = self.c.get("/api/caiquen/resumen").json()
        self.assertEqual((fin["sin_pareja"], fin["sueltos_212"], fin["parejas_sin_imprimir"]),
                         (antes["sin_pareja"], antes["sueltos_212"], antes["parejas_sin_imprimir"] + 1))

    # ---- B11
    def test_60_excel_hoja_parejas(self):
        from openpyxl import load_workbook
        self._sueltos(["77060"], fw="4.0")
        pid = self._tarjeta("9715")
        self.c.post("/api/caiquen/parejas", json={"pcb": pid, "serie": "77060"})
        pid2 = self._tarjeta("9716")
        x = self.c.post("/api/caiquen/parejas", json={"pcb": pid2, "serie": "", "sin_serie": True}).json()["serie"]
        r = self.c.get("/api/caiquen/exportar")
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Placas", "Movimientos", "Parejas"])
        filas = list(wb["Parejas"].iter_rows(values_only=True))
        self.assertEqual(list(filas[0]), ["Tarjeta ECUMATICS", "Serie Caiquén 212", "Origen de la serie", "FW Caiquén 212", "Lote", "Creada", "Impresa"])
        por_serie = {f[1]: f for f in filas[1:]}
        self.assertEqual(por_serie["77060"][0:4], ("ECUMATICS_V12_9715", "77060", "De fábrica", "4.0"))
        self.assertEqual(por_serie[x][0:3], ("ECUMATICS_V12_9716", x, "Asignada por TQT"))
        self.assertEqual(por_serie["77060"][4], LOTE)
        self.assertTrue(por_serie["77060"][5])

    # ---- B12 consultor
    def test_70_consultor_no_escribe(self):
        c = self.consultor
        pid = self._tarjeta("9717")
        self.assertEqual(c.put(f"/api/caiquen/pcb/{pid}/firmware", json={"firmware": "1.0"}).status_code, 403)
        self.assertEqual(c.patch(f"/api/caiquen/pcb/{pid}", json={"nota": "x"}).status_code, 403)
        self.assertEqual(c.delete(f"/api/caiquen/pcb/{pid}").status_code, 403)
        self.assertEqual(c.post("/api/caiquen/escanear", json={"codigo": "ECUMATICS_V12_9718"}).status_code, 403)
        self.assertEqual(c.post("/api/caiquen/212/lote", json={"series": [""]}).status_code, 403)
        self.assertEqual(c.delete("/api/caiquen/212/sueltos/1").status_code, 403)
        self.assertEqual(c.post("/api/caiquen/parejas", json={"pcb": pid, "serie": "12345"}).status_code, 403)
        self.assertEqual(c.delete("/api/caiquen/parejas/1").status_code, 403)
        self.assertEqual(c.get("/api/caiquen/resumen").status_code, 200)

    # ---- QA: lote propio del 212, BAJA fuera de «sin pareja», firmware en sin_pareja, filtro de eventos
    def test_80_deshacer_conserva_lote_vacio_del_212(self):
        self.assertEqual(self._sueltos(["77080"], lote="").status_code, 200)
        r = self.c.post("/api/caiquen/escanear", json={"codigo": "ECUMATICS_V12_9720", "lote": "LOTE_TARJ"})
        self.assertEqual(r.status_code, 200, r.text)
        pid = r.json()["pcb"]["id"]
        self.assertEqual(self.c.patch(f"/api/caiquen/pcb/{pid}", json={"estado": "PROGRAMADA"}).status_code, 200)
        par = self.c.post("/api/caiquen/parejas", json={"pcb": pid, "serie": "77080"})
        self.assertEqual(par.status_code, 201, par.text)
        self.assertEqual(par.json()["lote"], "LOTE_TARJ")   # el respaldo visible es el de la tarjeta
        self.assertEqual(self.c.delete(f"/api/caiquen/parejas/{par.json()['id']}").json(), {"ok": True})
        s = self._en_sueltos("77080")
        self.assertIsNotNone(s)
        self.assertEqual(s["lote"], "")   # el suelto no hereda el lote de la tarjeta

    def test_81_baja_no_es_sin_pareja(self):
        antes = self.c.get("/api/caiquen/resumen").json()["sin_pareja"]
        pid = self._tarjeta("9721", "BAJA")
        self.assertNotIn(pid, [x["id"] for x in pj.listar()["sin_pareja"]])
        self.assertNotIn(pid, [x["id"] for x in self.c.get("/api/caiquen/parejas").json()["sin_pareja"]])
        self.assertEqual(self.c.get("/api/caiquen/resumen").json()["sin_pareja"], antes)

    def test_82_sin_pareja_incluye_firmware_y_estado(self):
        pid = self._tarjeta("9722")
        self.assertEqual(self.c.put(f"/api/caiquen/pcb/{pid}/firmware", json={"firmware": "7.7.7"}).status_code, 200)
        x = next(i for i in self.c.get("/api/caiquen/parejas").json()["sin_pareja"] if i["id"] == pid)
        self.assertEqual(x["firmware"], "7.7.7")
        self.assertTrue(x["estado"])

    def test_83_filtro_de_eventos_por_accion_en_minuscula(self):
        pid = self._tarjeta("9723", "PROGRAMADA")
        self.assertEqual(self.c.post("/api/caiquen/parejas", json={"pcb": pid, "serie": "77083"}).status_code, 201)
        for acc in ("emparejada", "EMPAREJADA"):
            r = self.c.get("/api/caiquen/eventos", params={"accion": acc, "q": "9723"})
            self.assertEqual(r.status_code, 200, r.text)
            items = r.json()["items"]
            self.assertTrue(items and all(e["accion"] == "emparejada" for e in items), items)
        self.assertEqual(self.c.get("/api/caiquen/eventos", params={"accion": "RECIBIDA", "q": "9723"}).json()["items"][0]["accion"], "RECIBIDA")

    # ---- B4 (al final: agota el contador y limpia su rastro)
    def test_99_agotadas_solo_si_se_necesita_asignar(self):
        with db.transaction() as c:
            c.execute("INSERT INTO caiquen_eventos(pcb_id, nombre, accion, detalle) VALUES (NULL, '', 'SERIE_INTERNA', 'X99999')")
        self.addCleanup(self._borrar, "DELETE FROM caiquen_eventos WHERE accion = 'SERIE_INTERNA' AND detalle = 'X99999'")
        r = self.c.get("/api/caiquen/212/siguiente-serie")
        self.assertEqual(r.status_code, 422, r.text)
        ok = self._sueltos(["77099", "77098"], confirmar=False)   # ninguna línea necesita serie asignada
        self.assertEqual(ok.status_code, 200, ok.text)
        self.assertEqual(ok.json()["resumen"]["validas"], 2)
        mal = self._sueltos(["77099", ""], confirmar=False).json()
        self.assertEqual([it["resultado"] for it in mal["items"]], ["VALIDA", "INVALIDA"])
        self.assertIn("agotaron", mal["items"][1]["mensaje"])


if __name__ == "__main__":
    unittest.main()
