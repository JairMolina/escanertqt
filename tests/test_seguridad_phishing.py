"""v1.4.110: señales que castigan los filtros anti-phishing (Avast, Safe Browsing): `next` abierto, 302 al login en rutas
inventadas, login por http://, cabeceras (HSTS, Permissions-Policy), robots.txt y security.txt."""
import _aislamiento  # noqa: F401  (debe ser lo primero)
import re
import unittest
from pathlib import Path

from app.database import db
from app.main import HSTS, app, destino_seguro

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

ESTATICO = Path(__file__).resolve().parent.parent / "app" / "static"
CF_HTTP = {"x-forwarded-proto": "http", "host": "inventariotqt.site"}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()

    def setUp(self):
        self.c = cliente_sin_sesion(app)


class TestDestinoSeguro(unittest.TestCase):
    def test_rechaza_destinos_externos_o_ambiguos(self):
        for malo in ("//evil.com", "/\\evil.com", "\\\\evil.com", "https://evil.com", "http:/evil.com", "javascript:alert(1)",
                     "%2F%2Fevil.com", "/\t/evil.com", "/\n/evil.com", "/\r\n/evil.com", "/\x00x", "/x\x7f", "/a\\b", "",
                     "evil.com", " /x", None, 123):
            with self.subTest(next=malo):
                self.assertEqual(destino_seguro(malo), "/")

    def test_acepta_rutas_internas(self):
        for bueno in ("/", "/antijammer?pcb=SJ-V1-0020", "/monitor#/excel?descargar=1", "/impresora?activo=ACT-0001",
                      "/pruebas-automaticas", "/%2F%2Fevil.com"):   # el último es una ruta local literal, no otro host
            with self.subTest(next=bueno):
                self.assertEqual(destino_seguro(bueno), bueno)

    def test_valor_por_omision(self):
        self.assertEqual(destino_seguro("//evil.com", "/antijammer"), "/antijammer")

    def test_login_js_rechaza_control_y_otro_origen(self):
        js = (ESTATICO / "js" / "login.js").read_text(encoding="utf-8")
        self.assertIn("\\u0000-\\u001f\\u007f", js)            # tab/saltos: "/%09/evil.com" ya no pasa
        self.assertIn("location.origin", js)                 # y el destino final debe ser del mismo origen


class TestRutasInventadas(Base):
    def test_rutas_inexistentes_dan_404_sin_redirigir(self):
        for ruta in ("/wp-login.php", "/wp-mail.php", "/xmlrpc.php", "/.env", "/nope", "/login.php", "/admin/login",
                     "/wp-admin/"):   # ("//evil.com" no se prueba aquí: el cliente de pruebas lo toma como otro host)
            with self.subTest(ruta=ruta):
                r = self.c.get(ruta, follow_redirects=False)
                self.assertEqual(r.status_code, 404, ruta)
                self.assertNotIn("location", r.headers)

    def test_paginas_reales_siguen_redirigiendo_al_acceso(self):
        casos = {"/monitor": "/login?next=%2Fmonitor",
                 "/antijammer?pcb=SJ-V1-0020": "/antijammer/acceso?next=%2Fantijammer%3Fpcb%3DSJ-V1-0020",
                 "/tpms": "/tpms/acceso?next=%2Ftpms",
                 "/pruebas-automaticas": "/pruebas-automaticas/acceso?next=%2Fpruebas-automaticas",
                 "/antijammer/": "/antijammer/acceso?next=%2Fantijammer%2F"}
        for ruta, destino in casos.items():
            with self.subTest(ruta=ruta):
                r = self.c.get(ruta, follow_redirects=False)
                self.assertEqual(r.status_code, 302, ruta)
                self.assertEqual(r.headers["location"], destino)
        self.assertEqual(self.c.get("/", follow_redirects=False).headers["location"], "/inicio")

    def test_api_y_agentes_sin_cambios(self):
        self.assertEqual(self.c.get("/api/no-existe").status_code, 401)
        self.assertEqual(self.c.get("/api/health").status_code, 200)
        r = self.c.post("/api/stm32/agent/tests/install-progress", json={})   # exento de sesión: lo rechaza su propio token, no el login
        self.assertNotIn(r.status_code, (302, 307, 308))
        self.assertNotEqual(r.headers.get("x-auth"), "login")


class TestHttpsYCabeceras(Base):
    def test_http_via_cloudflare_redirige_308_a_https(self):
        r = self.c.get("/login?next=%2Fmonitor", headers=CF_HTTP, follow_redirects=False)
        self.assertEqual(r.status_code, 308)
        self.assertEqual(r.headers["location"], "https://inventariotqt.site/login?next=%2Fmonitor")
        r = self.c.head("/antijammer?pcb=SJ-V1-0020", headers=CF_HTTP, follow_redirects=False)
        self.assertEqual(r.status_code, 308)
        self.assertEqual(r.headers["location"], "https://inventariotqt.site/antijammer?pcb=SJ-V1-0020")

    def test_http_no_redirige_api_ni_envios_ni_lan(self):
        self.assertEqual(self.c.get("/api/health", headers=CF_HTTP, follow_redirects=False).status_code, 200)
        r = self.c.post("/api/stm32/agent/tests/install-progress", json={}, headers=CF_HTTP, follow_redirects=False)
        self.assertNotIn(r.status_code, (301, 302, 307, 308))
        r = self.c.post("/login", headers=CF_HTTP, follow_redirects=False)
        self.assertNotEqual(r.status_code, 308)
        lan = cliente_sin_sesion(app, https=False)   # sin X-Forwarded-Proto (IP LAN / 127.0.0.1): nada cambia
        self.assertEqual(lan.get("/login", follow_redirects=False).status_code, 200)

    def test_host_raro_no_se_usa_en_la_redireccion(self):
        r = self.c.get("/login", headers={"x-forwarded-proto": "http", "host": "evil.com/x@y"}, follow_redirects=False)
        self.assertNotEqual(r.status_code, 308)

    def test_hsts_solo_por_https(self):
        r = self.c.get("/login")
        self.assertEqual(r.headers.get("strict-transport-security"), HSTS)
        self.assertEqual(self.c.get("/wp-login.php").headers.get("strict-transport-security"), HSTS)
        self.assertEqual(self.c.get("/monitor", follow_redirects=False).headers.get("strict-transport-security"), HSTS)
        lan = cliente_sin_sesion(app, https=False)
        self.assertNotIn("strict-transport-security", lan.get("/login").headers)
        r = self.c.get("/login", headers={"x-forwarded-proto": "https"})
        self.assertEqual(r.headers.get("strict-transport-security"), HSTS)

    def test_cabeceras_de_seguridad(self):
        h = self.c.get("/login").headers
        self.assertIn("camera=(self)", h["permissions-policy"])
        self.assertIn("microphone=()", h["permissions-policy"])
        self.assertIn("form-action 'self'", h["content-security-policy"])
        self.assertIn("frame-ancestors 'none'", h["content-security-policy"])
        self.assertEqual(h["x-frame-options"], "DENY")
        self.assertEqual(h["cross-origin-opener-policy"], "same-origin")


class TestRobotsYSecurityTxt(Base):
    def test_robots(self):
        r = self.c.get("/robots.txt", follow_redirects=False)
        self.assertEqual(r.status_code, 200)
        self.assertIn("Disallow: /", r.text)
        self.assertTrue(r.headers["content-type"].startswith("text/plain"))

    def test_security_txt(self):
        r = self.c.get("/.well-known/security.txt", follow_redirects=False)
        self.assertEqual(r.status_code, 200)
        self.assertRegex(r.text, r"(?m)^Contact: (mailto:|https://)\S+$")
        self.assertRegex(r.text, r"(?m)^Expires: \d{4}-\d{2}-\d{2}T00:00:00Z$")


class TestPaginasDeAcceso(unittest.TestCase):
    def test_titulo_y_meta_claros_sin_marcas_de_terceros(self):
        for f in [ESTATICO / "login.html"] + sorted(ESTATICO.glob("*_acceso.html")):
            with self.subTest(pagina=f.name):
                h = f.read_text(encoding="utf-8")
                self.assertIn('content="Escáner TQT · Inventario interno.', h)
                self.assertIn('<meta name="robots" content="noindex, nofollow">', h)
                self.assertIn('rel="icon"', h)
                self.assertNotRegex(h, re.compile(r"microsoft|office ?365|outlook|gmail|google|paypal|apple id", re.I))
        self.assertIn("<title>Iniciar sesión · Escáner TQT · Inventario interno</title>",
                      (ESTATICO / "login.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class TestCertificadoSoloLan(Base):
    """v1.4.111: la CA raíz local no se ofrece por Internet (Cloudflare); en la LAN sí."""

    def test_cert_por_cloudflare_404(self):
        for ruta in ("/cert", "/ca"):
            for h in ({"cf-ray": "abc123-DFW"}, {"cf-connecting-ip": "203.0.113.5"}):
                with self.subTest(ruta=ruta, h=h):
                    r = self.c.get(ruta, headers=h, follow_redirects=False)
                    self.assertEqual(r.status_code, 404)
                    self.assertNotIn("x509", r.headers.get("content-type", ""))

    def test_cert_en_lan_no_bloqueado(self):
        for ruta in ("/cert", "/ca"):
            with self.subTest(ruta=ruta):
                r = self.c.get(ruta, follow_redirects=False)
                # 200 si la CA ya existe; 404 «aún no se ha generado» si no: nunca login ni bloqueo por Cloudflare
                self.assertIn(r.status_code, (200, 404))
                if r.status_code == 404:
                    self.assertIn("no se ha generado", r.text)
