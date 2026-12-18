"""v1.4.141: etiquetas libres del módulo Impresora (medida, contenido y posición los decide el usuario).

Un diseño es {ancho, alto, elementos:[...]} en milímetros. Elementos: texto, qr, linea (barra llena) y marco (rectángulo sin
relleno); cada uno con su caja x, y, w, h dentro de la etiqueta. `contenido_svg` es el dibujo que se imprime; el editor usa el
espejo `static/js/impresora_etiqueta_core.js` (tests/test_etiquetas_libres.py comprueba que ambos dan el mismo SVG).

La DYMO compartida tiene puesto el rollo 30334 (57 x 32 mm) y su agente solo conoce esa medida: un diseño menor se centra en
ese rollo a su tamaño real (girado si es vertical) y uno mayor se rechaza con el motivo, nunca se recorta ni se reduce."""
import json
import math
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from app.database import db
from app.services import dymo_service as ds
from app.services.dymo_service import DymoService

ROLLO_COMPARTIDA = "30334"
PT_MAX, PT_MIN, PT_PASO = 144.0, 5.0, 0.5
UNIDAD = ds.FUENTE_AVANCE_EM * ds.PT_A_MM   # mm por punto y por carácter (fuente monoespaciada)
PUNTOS_QR_MIN = 3                           # menos de 3 puntos por módulo (0.25 mm) no se lee con el celular
EPS = 1e-6
_CONTROL = re.compile(r"[^\n\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")   # lo que XML 1.0 no admite


class NoEncontrada(LookupError):
    pass


def _asegurar() -> None:
    with db.get_db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS etiquetas_libres(
              id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL, ancho REAL NOT NULL, alto REAL NOT NULL,
              diseno TEXT NOT NULL, creado_por TEXT NOT NULL DEFAULT '', creado_en TEXT NOT NULL,
              actualizado_por TEXT NOT NULL DEFAULT '', actualizado_en TEXT NOT NULL,
              impresiones INTEGER NOT NULL DEFAULT 0, ultima_impresion TEXT)""")


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ------------------------------------------------------------------ diseño
def limpio(texto: Any) -> str:
    return _CONTROL.sub("", str(texto or "").replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    "))


def validar(d: Dict[str, Any]) -> Dict[str, Any]:
    """Diseño normalizado. ValueError si algo se sale de la etiqueta o no se podría imprimir."""
    out = []
    for i, e in enumerate(d["elementos"], 1):
        e = dict(e, texto=limpio(e.get("texto")))
        if e["x"] < -0.01 or e["y"] < -0.01 or e["x"] + e["w"] > d["ancho"] + 0.01 or e["y"] + e["h"] > d["alto"] + 0.01:
            raise ValueError(f"El elemento {i} ({e['tipo']}) se sale de la etiqueta de {d['ancho']:g} x {d['alto']:g} mm.")
        if e["tipo"] == "qr":
            if not e["texto"].strip():
                raise ValueError(f"El QR del elemento {i} no tiene contenido.")
            n = len(ds.matriz_qr(e["texto"]))
            if puntos_qr(e, n) < PUNTOS_QR_MIN:
                raise ValueError(f"El QR del elemento {i} es demasiado pequeño para leerse: hazlo de al menos {lado_min_qr(n):g} mm o acorta su contenido.")
        out.append(e)
    return {"ancho": d["ancho"], "alto": d["alto"], "elementos": out}


def puntos_qr(e: Dict[str, Any], modulos: int) -> int:
    """Puntos enteros del cabezal (300 dpi) por módulo, con su zona de silencio."""
    return math.floor(min(e["w"], e["h"]) * ds.DOTS_PER_MM / (modulos + 2 * ds.SILENCIO_MODULOS) + EPS)


def lado_min_qr(modulos: int) -> float:
    return math.ceil((modulos + 2 * ds.SILENCIO_MODULOS) * PUNTOS_QR_MIN / ds.DOTS_PER_MM * 10) / 10


def envolver(texto: str, cols: int) -> List[str]:
    """Renglones de `texto` en `cols` caracteres: respeta los saltos, corta por palabras y parte las que no caben."""
    out: List[str] = []
    for parrafo in texto.split("\n"):
        linea = ""
        for i, palabra in enumerate(parrafo.split(" ")):
            prueba = palabra if i == 0 else linea + " " + palabra
            if len(prueba) <= cols:
                linea = prueba
                continue
            if i:
                out.append(linea)
            while len(palabra) > cols:
                out.append(palabra[:cols])
                palabra = palabra[cols:]
            linea = palabra
        out.append(linea)
    return out


def _cabe(texto: str, pt: float, w: float, h: float) -> Tuple[bool, List[str]]:
    cols = max(1, math.floor(w / (pt * UNIDAD) + EPS))
    lineas = envolver(texto, cols)
    larga = max(len(p) for p in re.split(r"[ \n]", texto))
    return larga <= cols and len(lineas) * pt * ds.INTERLINEADO * ds.PT_A_MM <= h + EPS, lineas


def ajustar(e: Dict[str, Any]) -> Tuple[float, List[str], bool]:
    """(pt, renglones, cabe). Con `auto`, el tamaño más grande que cabe en la caja sin partir palabras."""
    w, h = (e["h"], e["w"]) if e["rotacion"] in (90, 270) else (e["w"], e["h"])
    if not e["auto"]:
        ok, lineas = _cabe(e["texto"], e["pt"], w, h)
        return e["pt"], lineas, ok
    pt = PT_MAX
    while pt > PT_MIN:
        ok, lineas = _cabe(e["texto"], pt, w, h)
        if ok:
            return pt, lineas, True
        pt -= PT_PASO
    ok, lineas = _cabe(e["texto"], PT_MIN, w, h)
    return PT_MIN, lineas, ok


def _svg_texto(e: Dict[str, Any]) -> str:
    pt, lineas, _ = ajustar(e)
    w = e["h"] if e["rotacion"] in (90, 270) else e["w"]
    alto = pt * ds.INTERLINEADO * ds.PT_A_MM
    x, ancla = {"izq": (-w / 2, "start"), "centro": (0.0, "middle"), "der": (w / 2, "end")}[e["alinea"]]
    filas = "".join(f'<text x="{x:.3f}" y="{(i + 0.5 - len(lineas) / 2) * alto:.3f}" text-anchor="{ancla}" dominant-baseline="central">'
                    f'{xml_escape(t).replace(" ", chr(160))}</text>' for i, t in enumerate(lineas) if t.strip())
    return (f'<g transform="translate({e["x"] + e["w"] / 2:.3f} {e["y"] + e["h"] / 2:.3f}) rotate({e["rotacion"]})" '
            f'font-family="{ds.FUENTE_SVG}" font-size="{pt * ds.PT_A_MM:.4f}" font-weight="{700 if e["negrita"] else 400}">{filas}</g>')


def _svg_qr(e: Dict[str, Any]) -> str:
    matriz = ds.matriz_qr(e["texto"])
    n = len(matriz)
    mod = puntos_qr(e, n) / ds.DOTS_PER_MM
    x0, y0 = e["x"] + (e["w"] - n * mod) / 2, e["y"] + (e["h"] - n * mod) / 2
    return '<g shape-rendering="crispEdges">' + "".join(
        f'<rect x="{x0 + c * mod:.4f}" y="{y0 + r * mod:.4f}" width="{mod:.4f}" height="{mod:.4f}"/>'
        for r, fila in enumerate(matriz) for c, v in enumerate(fila) if v) + "</g>"


def _svg_elemento(e: Dict[str, Any]) -> str:
    if e["tipo"] == "texto":
        return _svg_texto(e)
    if e["tipo"] == "qr":
        return _svg_qr(e)
    if e["tipo"] == "linea":
        return f'<rect x="{e["x"]:.3f}" y="{e["y"]:.3f}" width="{e["w"]:.3f}" height="{e["h"]:.3f}"/>'
    g = min(e["grosor"], e["w"] / 2, e["h"] / 2)   # marco: el trazo queda completo dentro de la caja
    return (f'<rect x="{e["x"] + g / 2:.3f}" y="{e["y"] + g / 2:.3f}" width="{e["w"] - g:.3f}" height="{e["h"] - g:.3f}" '
            f'fill="none" stroke="#000" stroke-width="{g:.3f}"/>')


def contenido_svg(d: Dict[str, Any]) -> str:
    return "".join(_svg_elemento(e) for e in d["elementos"])


def _hoja(ancho: float, alto: float, dentro: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho:g}mm" height="{alto:g}mm" viewBox="0 0 {ancho:g} {alto:g}">'
            f'<rect width="{ancho:g}" height="{alto:g}" fill="#fff"/><g fill="#000">{dentro}</g></svg>')


def svg(d: Dict[str, Any]) -> str:
    """Etiqueta a escala real (1 unidad = 1 mm) y en su propia medida."""
    return _hoja(d["ancho"], d["alto"], contenido_svg(d))


def en_rollo(d: Dict[str, Any], rollo: str = ROLLO_COMPARTIDA) -> str:
    """La etiqueta, a tamaño real y centrada, sobre el rollo de la impresora. ValueError si no cabe ni girada."""
    f = ds.obtener_formato(rollo)
    an, al = d["ancho"], d["alto"]
    if an <= f.ancho_mm + EPS and al <= f.alto_mm + EPS:
        mueve = f"translate({(f.ancho_mm - an) / 2:.3f} {(f.alto_mm - al) / 2:.3f})"
    elif al <= f.ancho_mm + EPS and an <= f.alto_mm + EPS:
        mueve = f"translate({(f.ancho_mm + al) / 2:.3f} {(f.alto_mm - an) / 2:.3f}) rotate(90)"
    else:
        raise ValueError(f"La etiqueta de {an:g} x {al:g} mm no cabe en el rollo {f.codigo} ({f.ancho_mm:g} x {f.alto_mm:g} mm).")
    return _hoja(f.ancho_mm, f.alto_mm, f'<g transform="{mueve}">{contenido_svg(d)}</g>')


def xml_dymo(png: str, rollo: str) -> str:
    """`.dymo` (DYMO Connect) con la etiqueta ya dibujada como imagen de 300 dpi que llena el rollo: sale igual que en pantalla."""
    f = ds.obtener_formato(rollo)
    negro, pul = DymoService._color(1, 0, 0, 0), ds._pulg
    caja = f"<DYMOPoint><X>0</X><Y>0</Y></DYMOPoint><Size><Width>{pul(f.ancho_mm)}</Width><Height>{pul(f.alto_mm)}</Height></Size>"
    return f"""<?xml version="1.0" encoding="utf-8"?>
<DesktopLabel Version="1">
  <DYMOLabel Version="3">
    <Description>TQT etiqueta libre {f.codigo} {f.ancho_mm:g}x{f.alto_mm:g} mm</Description>
    <Orientation>Landscape</Orientation>
    <LabelName>{f.nombre_dcd}</LabelName>
    <InitialLength>0</InitialLength>
    <BorderStyle>SolidLine</BorderStyle>
    <DYMORect>{caja}</DYMORect>
    <BorderColor>{negro}</BorderColor>
    <BorderThickness>1</BorderThickness>
    <Show_Border>False</Show_Border>
    <DynamicLayoutManager>
      <RotationBehavior>ClearObjects</RotationBehavior>
      <LabelObjects>
        <ImageObject>
          <Name>ETIQUETA</Name>
          {DymoService._brushes()}
          <Rotation>Rotation0</Rotation>
          <OutlineThickness>1</OutlineThickness>
          <IsOutlined>False</IsOutlined>
          <BorderStyle>SolidLine</BorderStyle>
          <Margin><DYMOThickness Left="0" Top="0" Right="0" Bottom="0" /></Margin>
          <Data>{png}</Data>
          <ScaleMode>Fill</ScaleMode>
          <HorizontalAlignment>Center</HorizontalAlignment>
          <VerticalAlignment>Middle</VerticalAlignment>
          <ObjectLayout>{caja}</ObjectLayout>
        </ImageObject>
      </LabelObjects>
    </DynamicLayoutManager>
  </DYMOLabel>
  <LabelApplication>Blank</LabelApplication>
  <DataTable>
    <Columns></Columns>
    <Rows></Rows>
  </DataTable>
</DesktopLabel>"""


# ------------------------------------------------------------------ diseños guardados
def _fila(r: Any, completo: bool = True) -> Dict[str, Any]:
    d = dict(r)
    crudo = d.pop("diseno", None)
    if completo:
        d["diseno"] = json.loads(crudo)
    return d


def listar() -> List[Dict[str, Any]]:
    _asegurar()
    with db.get_db() as c:
        return [_fila(r, False) for r in c.execute("SELECT * FROM etiquetas_libres ORDER BY actualizado_en DESC, id DESC")]


def obtener(eid: int) -> Dict[str, Any]:
    _asegurar()
    with db.get_db() as c:
        r = c.execute("SELECT * FROM etiquetas_libres WHERE id=?", (eid,)).fetchone()
    if not r:
        raise NoEncontrada("Esa etiqueta ya no existe.")
    return _fila(r)


def guardar(nombre: str, diseno: Dict[str, Any], por: str, eid: Optional[int] = None) -> Dict[str, Any]:
    """Alta (sin `eid`) o reemplazo de un diseño guardado."""
    _asegurar()
    d, ahora = validar(diseno), _ahora()
    crudo = json.dumps(d, ensure_ascii=False)
    with db.transaction() as c:
        if eid is None:
            eid = c.execute("INSERT INTO etiquetas_libres(nombre,ancho,alto,diseno,creado_por,creado_en,actualizado_por,actualizado_en) VALUES(?,?,?,?,?,?,?,?)",
                            (nombre, d["ancho"], d["alto"], crudo, por, ahora, por, ahora)).lastrowid
        elif not c.execute("UPDATE etiquetas_libres SET nombre=?,ancho=?,alto=?,diseno=?,actualizado_por=?,actualizado_en=? WHERE id=?",
                           (nombre, d["ancho"], d["alto"], crudo, por, ahora, eid)).rowcount:
            raise NoEncontrada("Esa etiqueta ya no existe; guárdala como nueva.")
    return obtener(eid)


def eliminar(eid: int) -> None:
    _asegurar()
    with db.get_db() as c:
        if not c.execute("DELETE FROM etiquetas_libres WHERE id=?", (eid,)).rowcount:
            raise NoEncontrada("Esa etiqueta ya no existe.")


def registrar_impresion(eid: int, copias: int) -> None:
    """Suma las copias enviadas; si el diseño se borró mientras tanto no pasa nada (la etiqueta ya salió)."""
    _asegurar()
    with db.get_db() as c:
        c.execute("UPDATE etiquetas_libres SET impresiones=impresiones+?,ultima_impresion=? WHERE id=?", (copias, _ahora(), eid))
