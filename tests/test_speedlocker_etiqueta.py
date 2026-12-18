import _aislamiento as iso  # noqa
"""Etiquetas DYMO del módulo SpeedLocker (v1.4.143): «SpeedLocker» y el número de 4 dígitos; v1.4.144: QR a la ficha."""
import os
import re
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from app.database import db
from app.main import app
from app.services import dymo_remoto, usuarios
from app.services import dymo_service as ds
from app.services import speedlocker_etiqueta as etq

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

API = "/api/speedlocker/etiquetas"
SVGNS = "{http://www.w3.org/2000/svg}"


class TestSpeedlockerEtiqueta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        usuarios.limitador.reiniciar()
        cls.c = cls.entra("developer@skyguardian.mx")

    @staticmethod
    def entra(email):
        c = cliente_sin_sesion(app)
        c.cookies.set(usuarios.COOKIE, usuarios.emitir_sesion(email))
        return c

    def setUp(self):
        dymo_remoto.init()
        self._limpiar()
        self.addCleanup(self._limpiar)

    @staticmethod
    def _limpiar():
        with db.get_db() as c:
            c.execute("DELETE FROM dymo_trabajos")
            c.execute("DELETE FROM dymo_agentes")

    def _agente(self):
        ag = dymo_remoto.agente_crear("Raspberry SL")
        dymo_remoto.latido(ag["id"], {"impresora_ok": True})
        return ag

    def test_numero_de(self):
        for ent, esp in (("24", "0024"), ("0024", "0024"), (" 7 ", "0007"), ("9999", "9999"), ("SL-0024", "0024"),
                         ("SL-V2-0024", "0024"), ("sl_0024", "0024"),
                         ("https://inventariotqt.site/speedlocker?pcb=SL-V2-0024", "0024")):
            self.assertEqual(etq.numero_de(ent), esp, ent)
        for mal in ("0", "0000", "10000", "", "  ", "abc", "SJ-0024", "TQT-R3-V1-0024", "٢٤", "２４", "1.5", "-3", "24 25", None, 24):
            self.assertIsNone(etq.numero_de(mal), repr(mal))

    def test_svg_qr_y_dos_textos_en_zona_segura(self):
        s = etq.svg("0024", "30334")
        raiz = ET.fromstring(s)   # bien formado
        self.assertEqual((raiz.get("width"), raiz.get("height")), ("57mm", "32mm"))
        textos = [t.text for t in raiz.iter(SVGNS + "text")]
        self.assertEqual(textos, ["SpeedLocker", "0024"])
        for ausente in ("path", "line", "circle", "image"):
            self.assertEqual(len(list(raiz.iter(SVGNS + ausente))), 0)
        self.assertEqual(len(list(raiz.iter(SVGNS + "rect"))), 1 + sum(map(sum, ds.matriz_qr(etq.texto_qr("0024")))))   # fondo + QR
        self.assertNotIn("stroke", s)
        largo = "https://inventariotqt.site/speedlocker?pcb=SL-V2-0024"
        f, qr, ppm, lineas = etq.diseno("0024", largo, "30334")
        m = ds.MARGEN_SEGURO_MM
        unidad = ds.FUENTE_AVANCE_EM * ds.PT_A_MM
        (_t1, c1, pt1, b1), (_t2, c2, pt2, b2) = lineas
        self.assertTrue(b1 and b2)
        self.assertGreater(pt2, pt1 * 1.2)                 # el número, claramente más grande
        self.assertGreaterEqual(pt1, etq.TITULO_MIN_PT)    # título legible
        self.assertGreaterEqual(ppm / ds.DOTS_PER_MM, 0.5)  # módulos de al menos medio milímetro: lo lee cualquier celular
        self.assertTrue(qr.x >= m - 1e-6 and qr.y >= m - 1e-6 and qr.y + qr.h <= f.alto_mm - m + 1e-6)
        self.assertLess(qr.derecha, c1.x)                  # QR y textos sin traslape
        for (t, c, pt, _b) in lineas:
            self.assertGreaterEqual(c.x, m - 1e-6)
            self.assertGreaterEqual(c.y, m - 1e-6)
            self.assertLessEqual(c.x + c.w, f.ancho_mm - m + 1e-6)
            self.assertLessEqual(c.y + c.h, f.alto_mm - m + 1e-6)
            self.assertLessEqual(len(t) * pt * unidad, c.w + 1e-6)
        self.assertLessEqual(c1.y + c1.h, c2.y + 1e-6)     # sin traslape
        self.assertAlmostEqual(c1.y - m, f.alto_mm - m - (c2.y + c2.h), places=4)   # bloque centrado en vertical
        self.assertIn('stroke="#000"', etq.svg("0024", "30334", borde=True))

    def test_xml_dymo(self):
        x = etq.dymo_xml("0024", "30334")
        raiz = ET.fromstring(x.split("?>", 1)[1])
        self.assertEqual([t.text for t in raiz.iter("Text")], ["SpeedLocker", "0024"])
        self.assertEqual(len(re.findall("<TextObject>", x)), 2)
        self.assertEqual([d.text for d in raiz.iter("DataString")], [etq.texto_qr("0024")])
        self.assertNotIn("ImageObject", x)
        r = self.c.get(f"{API}/0024/xml")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("application/xml", r.headers["content-type"])
        self.assertEqual(r.headers["cache-control"], "no-store")
        self.assertIn("<Text>0024</Text>", r.text)
        self.assertIn("<Text>0024</Text>", self.c.get(f"{API}/SL-V2-0024/xml").text)
        for malo in ("0000", "abc", "10000"):
            self.assertEqual(self.c.get(f"{API}/{malo}/xml").status_code, 422, malo)

    def test_qr_lleva_a_la_placa_registrada(self):
        with mock.patch.dict(os.environ, {"TQT_PUBLIC_URL": "https://inventariotqt.site/"}):
            self.assertEqual(etq.texto_qr("0931"), "https://inventariotqt.site/speedlocker?pcb=SL-V2-0931")   # sin registrar: V2
            for ver in ("3", "2"):
                p = self.c.post("/api/speedlocker/pcb/manual", json={"version": ver, "serie": "0931"}).json()["pcb"]
                self.addCleanup(self.c.delete, f"/api/speedlocker/pcb/{p['id']}")
                self.assertTrue(etq.texto_qr("0931").endswith(f"=SL-V{ver}-0931"))   # la registrada; con V2 y V3, la V2
            url = etq.texto_qr("0931")
        with mock.patch.dict(os.environ, {"TQT_PUBLIC_URL": ""}):
            self.assertEqual(etq.texto_qr("0931"), "SL-V2-0931")
        # leer la etiqueta devuelve el firmware actual, también tras reprogramar
        for fw in ("sl-1.0", "sl-1.1"):
            self.c.put(f"/api/speedlocker/pcb/{p['id']}/firmware", json={"firmware": fw})
            r = self.c.get("/api/speedlocker/pcb/por-codigo", params={"codigo": url})
            self.assertEqual((r.status_code, r.json()["pcb"]["firmware"]), (200, fw), r.text)
        self.assertEqual(self.c.post("/api/speedlocker/escanear", json={"codigo": url}).json()["resultado"], "REPETIDA")
        for otro in ("/api/pcb/escanear", "/api/tpms/escanear", "/api/antijammer/escanear"):
            self.assertIn("SpeedLocker", self.c.post(otro, json={"codigo": url}).json()["mensaje"], otro)

    def test_vista(self):
        r = self.c.get(f"{API}/vista", params={"numeros": "0024,25,0024,SL-V2-0030,xx,0000"})
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual([i["numero"] for i in d["items"]], ["0024", "0025", "0030"])   # sin repetidos, en orden
        self.assertIn(">0025<", d["items"][1]["svg"])
        self.assertEqual([e["codigo"] for e in d["errores"]], ["xx", "0000"])
        self.assertTrue(all(e["detail"] for e in d["errores"]))
        cien = ",".join(f"{i:04d}" for i in range(1, 101))
        self.assertEqual(len(self.c.get(f"{API}/vista", params={"numeros": cien}).json()["items"]), 100)
        self.assertEqual(self.c.get(f"{API}/vista", params={"numeros": cien + ",0101"}).status_code, 422)

    def test_imprimir_503_422_y_cola(self):
        r = self.c.post(f"{API}/imprimir", json={"numeros": ["0024"]})
        self.assertEqual(r.status_code, 503, r.text)
        with db.get_db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) n FROM dymo_trabajos").fetchone()["n"], 0)
        ag = self._agente()
        self.assertEqual(self.c.post(f"{API}/imprimir", json={"numeros": ["abc", "0000"]}).status_code, 422)
        self.assertEqual(self.c.post(f"{API}/imprimir", json={"numeros": []}).status_code, 422)
        self.assertEqual(self.c.post(f"{API}/imprimir", json={"numeros": ["1"], "copias": 21}).status_code, 422)
        self.assertEqual(self.c.post(f"{API}/imprimir", json={"numeros": ["1"], "copias": 0}).status_code, 422)
        self.assertTrue(self.c.get(f"{API}/estado").json()["disponible"])
        r = self.c.post(f"{API}/imprimir", json={"numeros": ["24", "SL-0024", "0025", "zz"], "copias": 3})
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual(d["encolados"], 2)
        self.assertEqual([t["numero"] for t in d["trabajos"]], ["0024", "0025"])
        self.assertEqual([e["codigo"] for e in d["errores"]], ["zz"])
        with db.get_db() as c:
            filas = c.execute("SELECT tipo,params,descripcion FROM dymo_trabajos ORDER BY rowid").fetchall()
        self.assertEqual(len(filas), 6)   # 2 números x 3 copias
        self.assertEqual({f["tipo"] for f in filas}, {"speedlocker"})
        self.assertEqual({f["descripcion"] for f in filas}, {"SpeedLocker 0024", "SpeedLocker 0025"})
        # el agente recibe el SVG por la cola
        h = {"Authorization": "Bearer " + ag["token"]}
        j = self.c.get("/api/dymo/remoto/agente/siguiente", params={"espera": 0}, headers=h).json()
        self.assertEqual(j["tipo"], "speedlocker")
        sv = self.c.get(j["svg_url"], headers=h)
        self.assertEqual(sv.status_code, 200, sv.text)
        self.assertEqual([t.text for t in ET.fromstring(sv.text).iter(SVGNS + "text")], ["SpeedLocker", "0024"])
        # el módulo Escáner TQT no admite este tipo
        r = self.c.post("/api/dymo/remoto/trabajos", json={"tipo": "speedlocker", "numero": "0024"})
        self.assertEqual(r.status_code, 422, r.text)

    def test_trabajos_avance(self):
        ag = self._agente()
        h = {"Authorization": "Bearer " + ag["token"]}
        j = self.c.post(f"{API}/imprimir", json={"numeros": ["0024"], "copias": 2}).json()["trabajos"][0]["trabajo"]
        ajeno = dymo_remoto.encolar("antijammer", {"nombre": "SJ-V1-0001", "qr": "x"}, 1, "AJ", "t")["id"]
        ids = f"{j},{ajeno},noexiste"
        d = self.c.get(f"{API}/trabajos", params={"ids": ids}).json()
        self.assertFalse(d["terminado"])
        por = {t["trabajo"]: t for t in d["trabajos"]}
        self.assertEqual((por[j]["estado"], por[j]["copias"], por[j]["hechas"]), ("pendiente", 2, 0))
        for k in (ajeno, "noexiste"):
            self.assertEqual(por[k]["estado"], "error")
            self.assertTrue(por[k]["detalle"])
        for _ in range(2):   # el agente imprime las dos copias
            t = self.c.get("/api/dymo/remoto/agente/siguiente", params={"espera": 0}, headers=h).json()
            if t["tipo"] == "antijammer":
                self.c.post(f"/api/dymo/remoto/agente/trabajos/{t['id']}/resultado", json={"estado": "impresa"}, headers=h)
                t = self.c.get("/api/dymo/remoto/agente/siguiente", params={"espera": 0}, headers=h).json()
            self.c.post(f"/api/dymo/remoto/agente/trabajos/{t['id']}/resultado", json={"estado": "impresa"}, headers=h)
            d = self.c.get(f"{API}/trabajos", params={"ids": j}).json()
        self.assertEqual(d["trabajos"][0]["hechas"], 2)
        # el otro (siguiente) todavía puede estar pendiente; solo ese id ya terminó
        self.assertEqual(d["trabajos"][0]["estado"], "impresa")
        self.assertTrue(d["terminado"])
        self.assertEqual(self.c.get(f"{API}/trabajos", params={"ids": ",".join(f"i{n}" for n in range(101))}).status_code, 422)

    def test_consultor_y_modulo(self):
        email, otro = "developer5@skyguardian.mx", "developer4@skyguardian.mx"
        with db.get_db() as c:
            a1 = c.execute("SELECT rol,modulos FROM usuarios WHERE email=?", (email,)).fetchone()
            a2 = c.execute("SELECT rol,modulos FROM usuarios WHERE email=?", (otro,)).fetchone()
            c.execute("UPDATE usuarios SET rol='consultor',modulos='speedlocker' WHERE email=?", (email,))
            c.execute("UPDATE usuarios SET rol='operador',modulos='impresora' WHERE email=?", (otro,))

        def restaurar():
            with db.get_db() as c:
                c.execute("UPDATE usuarios SET rol=?,modulos=? WHERE email=?", (a1["rol"], a1["modulos"], email))
                c.execute("UPDATE usuarios SET rol=?,modulos=? WHERE email=?", (a2["rol"], a2["modulos"], otro))
        self.addCleanup(restaurar)
        self._agente()
        v = self.entra(email)
        self.assertEqual(v.get(f"{API}/vista", params={"numeros": "0024"}).status_code, 200)
        self.assertEqual(v.get(f"{API}/0024/xml").status_code, 200)
        self.assertEqual(v.post(f"{API}/imprimir", json={"numeros": ["0024"]}).status_code, 403)
        with db.get_db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) n FROM dymo_trabajos").fetchone()["n"], 0)
        sin = self.entra(otro)   # cuenta sin el módulo speedlocker
        self.assertIn(sin.get(f"{API}/vista", params={"numeros": "0024"}).status_code, (401, 403))
        self.assertIn(sin.post(f"{API}/imprimir", json={"numeros": ["0024"]}).status_code, (401, 403))
        self.assertIn(cliente_sin_sesion(app).get(f"{API}/estado").status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
