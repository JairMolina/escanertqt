"""v1.4.141: etiquetas libres del módulo Impresora (medida, contenido y posición)."""
import _aislamiento as iso  # noqa: F401  (debe ser lo primero)
import base64
import json
import shutil
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from app.database import db
from app.main import app
from app.services import dymo_remoto, dymo_service as ds, etiquetas_libres as svc, usuarios

from _aislamiento import cliente_sin_sesion, verificar_aislamiento

API = "/api/etiquetas-libres"
CORE = Path(__file__).resolve().parent.parent / "app" / "static" / "js" / "impresora_etiqueta_core.js"


def el(tipo="texto", **k):
    return {"tipo": tipo, "x": 3, "y": 4, "w": 40, "h": 12, "texto": "Hola mundo", **k}


BASE = {**el(), "auto": True, "pt": 12, "negrita": True, "alinea": "centro", "rotacion": 0, "grosor": 0.5}


def dis(*e, ancho=57, alto=32):
    return {"ancho": ancho, "alto": alto, "elementos": list(e) or [el()]}


class TestEtiquetasLibres(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verificar_aislamiento()
        db.init_db()
        usuarios.sembrar(iteraciones=1000)
        dymo_remoto.init()

    def setUp(self):
        svc._asegurar()
        self.limpia()
        self.addCleanup(self.limpia)   # el agente «en línea» no debe quedar para otras pruebas
        self.c = self.entra("developer@skyguardian.mx")

    def limpia(self):
        with db.get_db() as c:
            for t in ("etiquetas_libres", "dymo_trabajos", "dymo_agentes"):
                c.execute(f"DELETE FROM {t}")

    def entra(self, email):
        c = cliente_sin_sesion(app)
        c.cookies.set(usuarios.COOKIE, usuarios.emitir_sesion(email))
        return c

    def agente(self):
        a = dymo_remoto.agente_crear("Raspberry prueba")
        dymo_remoto.latido(a["id"], {"impresora_ok": True})
        return {"Authorization": "Bearer " + a["token"]}

    def test_guardar_editar_listar_y_eliminar(self):
        self.assertEqual(cliente_sin_sesion(app).get(API).status_code, 401)
        r = self.c.post(API, json={"nombre": "  Caja 1 ", "diseno": dis()})
        self.assertEqual(r.status_code, 201, r.text)
        e = r.json()
        self.assertEqual((e["nombre"], e["ancho"], e["impresiones"], e["creado_por"]), ("Caja 1", 57, 0, "developer@skyguardian.mx"))
        r = self.c.put(f"{API}/{e['id']}", json={"nombre": "Caja 2", "diseno": dis(el(x=10, texto="Ñandú"), ancho=89, alto=28)})
        self.assertEqual((r.json()["nombre"], r.json()["alto"], r.json()["diseno"]["elementos"][0]["x"]), ("Caja 2", 28, 10))
        self.assertEqual([x["nombre"] for x in self.c.get(API).json()["items"]], ["Caja 2"])
        svg = self.c.get(f"{API}/{e['id']}/etiqueta.svg")
        self.assertIn("Ñandú", svg.text)
        self.assertEqual(ET.fromstring(svg.text).get("width"), "89mm")
        self.assertEqual(self.c.delete(f"{API}/{e['id']}").status_code, 204)
        for m, kw in (("get", {}), ("delete", {}), ("put", {"json": {"nombre": "x", "diseno": dis()}})):
            self.assertEqual(getattr(self.c, m)(f"{API}/{e['id']}", **kw).status_code, 404)

    def test_diseno_invalido_422(self):
        malos = [dis(el(x=30)), dis(el(y=25)), dis(el(x=-1)), dis(ancho=5), dis(alto=300), dis(el("qr", w=20, h=20, texto=" ")),
                 dis(el("qr", w=5, h=5, texto="https://inventariotqt.site/x")), dis(el("foto")), dis(el(rotacion=45)),
                 {"ancho": 57, "alto": 32, "elementos": []}, dis(*[el()] * 31), dis(el(texto="x" * 501))]
        for d in malos:
            self.assertEqual(self.c.post(API, json={"nombre": "x", "diseno": d}).status_code, 422, d)
        self.assertEqual(self.c.post(API, json={"nombre": " ", "diseno": dis()}).status_code, 422)

    def test_numeros_no_finitos_se_rechazan(self):
        from pydantic import ValidationError
        from app.routers.etiquetas_libres import Diseno
        for malo in (float("nan"), float("inf")):
            with self.assertRaises(ValidationError):
                Diseno(**dis(el(w=malo)))

    def test_texto_se_escapa_y_sin_caracteres_de_control(self):
        r = self.c.post(API + "/svg", json={"diseno": dis(el(texto="<script>&\x07\x00 fin"))})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn("<script", r.text)
        self.assertIn("<script>&", "".join(ET.fromstring(r.text).itertext()))

    def test_ajuste_automatico_cabe_y_no_parte_palabras(self):
        for texto, w, h, rot in (("Hola mundo", 40, 12, 0), ("REFACCIONES VARIAS DE TALLER", 30, 20, 0), ("A", 50, 28, 0), ("uno\ndos\ntres", 10, 28, 90)):
            pt, lineas, ok = svc.ajustar({**BASE, "w": w, "h": h, "texto": texto, "rotacion": rot})
            an, al = (h, w) if rot else (w, h)
            self.assertTrue(ok)
            self.assertLessEqual(max(map(len, lineas)) * pt * svc.UNIDAD, an + 1e-6)
            self.assertLessEqual(len(lineas) * pt * ds.INTERLINEADO * ds.PT_A_MM, al + 1e-6)
            self.assertEqual(" ".join(lineas).split(), texto.split())

    def test_imprimir_en_la_compartida(self):
        cuerpo = {"diseno": dis(), "copias": 3, "nombre": "Caja"}
        self.assertEqual(self.c.post(API + "/imprimir", json=cuerpo).status_code, 503)   # sin Raspberry: nada se encola
        cab = self.agente()
        eid = self.c.post(API, json={"nombre": "Caja", "diseno": dis()}).json()["id"]
        r = self.c.post(API + "/imprimir", json={**cuerpo, "id": eid})
        self.assertEqual(r.status_code, 200, r.text)
        pi = cliente_sin_sesion(app)
        j = pi.get("/api/dymo/remoto/agente/siguiente?espera=0", headers=cab).json()
        self.assertEqual((j["id"], j["tipo"], j["copias"], j["ancho_mm"], j["alto_mm"]), (r.json()["trabajo_id"], "libre", 1, 57.0, 32.0))
        with db.get_db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) n FROM dymo_trabajos WHERE grupo=?", (j["id"],)).fetchone()["n"], 3)   # una por copia
        svg = pi.get(j["svg_url"], headers=cab)
        self.assertEqual(svg.status_code, 200)
        self.assertIn("Hola", svg.text)
        self.assertEqual(self.c.get(API).json()["items"][0]["impresiones"], 3)
        self.assertEqual(self.c.post(API + "/imprimir", json={**cuerpo, "copias": 21}).status_code, 422)

    def test_medidas_en_el_rollo(self):
        self.agente()
        r = self.c.post(API + "/imprimir", json={"diseno": dis(ancho=89, alto=28)})
        self.assertEqual(r.status_code, 422)
        self.assertIn("no cabe en el rollo 30334", r.json()["detail"])
        e = {**BASE, "x": 0, "y": 0, "w": 10, "h": 5}
        self.assertIn('"translate(8.500 6.000)"', svc.en_rollo(svc.validar(dis(e, ancho=40, alto=20))))   # centrada y sin escalar
        girada = svc.en_rollo(svc.validar(dis(e, ancho=32, alto=57)))
        self.assertIn("translate(57.000 0.000) rotate(90)", girada)
        self.assertEqual(ET.fromstring(girada).get("width"), "57mm")

    def test_xml_dymo_connect(self):
        png = ds.DymoService.generate_qr_base64("x")
        raiz = ET.fromstring(self.c.post(API + "/xml", json={"rollo": "30252", "png": png}).content)
        self.assertEqual(raiz.find(".//LabelName").text, "Address")
        self.assertEqual(raiz.find(".//ImageObject/Data").text, png)
        for malo in ("no-base64", base64.b64encode(b"<Data/>").decode()):
            self.assertEqual(self.c.post(API + "/xml", json={"rollo": "30334", "png": malo}).status_code, 422)

    def test_consultor_solo_lee_y_pagina(self):
        eid = self.c.post(API, json={"nombre": "Caja", "diseno": dis(el("qr", w=20, h=20, texto="TQT"))}).json()["id"]
        email = "developer5@skyguardian.mx"
        with db.get_db() as c:
            antes = c.execute("SELECT rol,modulos FROM usuarios WHERE email=?", (email,)).fetchone()
            c.execute("UPDATE usuarios SET rol='consultor',modulos='impresora' WHERE email=?", (email,))
        try:
            v = self.entra(email)
            r = v.get(f"{API}/{eid}")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(len(r.json()["qr"]["TQT"]), 21)   # puede dibujar el QR sin pedirlo por POST
            self.assertEqual(v.get("/impresora/etiquetas", follow_redirects=False).status_code, 200)
            for ruta in (API, API + "/imprimir"):
                self.assertEqual(v.post(ruta, json={"nombre": "x", "diseno": dis()}).status_code, 403)
            self.assertEqual(v.delete(f"{API}/{eid}").status_code, 403)
        finally:
            with db.get_db() as c:
                c.execute("UPDATE usuarios SET rol=?,modulos=? WHERE email=?", (antes["rol"], antes["modulos"], email))
        r = cliente_sin_sesion(app).get("/impresora/etiquetas", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertIn("/impresora/acceso", r.headers["location"])

    @unittest.skipUnless(shutil.which("node"), "requiere node")
    def test_el_editor_dibuja_lo_mismo_que_se_imprime(self):
        casos = [{**BASE, **c} for c in (
            {}, {"texto": "REFACCIONES VARIAS <1> & más", "w": 33.3, "h": 17.1, "alinea": "izq"},
            {"texto": "Ñ 🔧  dos  espacios\n\nfin", "alinea": "der", "negrita": False},
            {"texto": "palabra-larguísima-que-no-cabe", "auto": False, "pt": 14.5, "w": 20},
            {"texto": "girado", "rotacion": 90, "w": 9.7, "h": 25}, {"texto": "", "rotacion": 180},
            {"tipo": "qr", "texto": "https://inventariotqt.site/á?x=1&y=2", "w": 24, "h": 22.4},
            {"tipo": "linea", "w": 50, "h": 0.3}, {"tipo": "marco", "grosor": 0.7})]
        for e in casos:
            e["_qr"] = ["".join("1" if v else "0" for v in f) for f in ds.matriz_qr(e["texto"])] if e["tipo"] == "qr" else None
        js = (f"const E=require({json.dumps(CORE.as_posix())});let s='';process.stdin.setEncoding('utf8');process.stdin.on('data',d=>s+=d)"
              ".on('end',()=>process.stdout.write(JSON.stringify(JSON.parse(s).map(e=>E.svgElemento(e,e._qr)))))")
        r = subprocess.run(["node", "-e", js], input=json.dumps(casos).encode(), capture_output=True, check=True)
        for e, dibujo in zip(casos, json.loads(r.stdout.decode("utf-8"))):
            self.assertEqual(dibujo, svc._svg_elemento(e), e["texto"] or e["tipo"])


if __name__ == "__main__":
    unittest.main()
