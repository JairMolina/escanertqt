"""Etiqueta DYMO 30334 (57 x 32 mm) del GABINETE de una tarjeta Skudo AntiJammer (v1.4.104).

v1.4.106: QR a la izquierda con el nombre de la placa y, a la derecha, «SKUDO 8» y «RX» grande.
v1.4.109: el QR es la URL directa a la app (`<base>/antijammer?pcb=SJ-V1-0020`) y, a la derecha, el nombre corto con su tipo
(«SJ-0020 RX») grande y debajo la compañera («SJ-0010 TX», o «Sin pareja»); sin «SKUDO n». Se imprime por pareja:
al pedir una placa se imprime también su compañera (ver `expandir`). Reutiliza la zona segura y la fuente de `dymo_service`.
Salidas: SVG a escala 1 unidad = 1 mm (vista previa, navegador y DYMO compartida) y `.dymo` (DYMO Connect local).
"""
import os
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from app.database import db
from app.services import antijammer as aj
from app.services import antijammer_parejas as parejas
from app.services import dymo_service as ds
from app.services.dymo_service import Caja, DymoService

PT_PLACA_MAX, PT_SOCIO_MAX, TEXTO_MIN_PT = 30.0, 18.0, 14.0   # TEXTO_MIN_PT: la placa nunca por debajo (el QR cede ppm)
SOCIO_RELATIVO = 0.75   # la compañera, como mucho 3/4 de la placa
MAX_PUNTOS_QR = 11
SIN_PAREJA = "Sin pareja"


def nombre_corto(nombre: str) -> str:
    """'SJ-V1-0020' -> 'SJ-0020' (sin versión); devuelve el texto tal cual si no es una placa AntiJammer."""
    n = aj._nombre_de_codigo(nombre)
    return f"SJ-{n.rsplit('-', 1)[1]}" if n else (nombre or "")


def url_qr(nombre: str, base: Optional[str] = None) -> str:
    """Texto del QR: `<base>/antijammer?pcb=<nombre canónico>`. base = argumento o TQT_PUBLIC_URL; sin ninguna, el nombre."""
    b = (base or os.getenv("TQT_PUBLIC_URL", "")).strip().rstrip("/")
    return f"{b}/antijammer?pcb={nombre}" if b else nombre


def datos_de(nombre: str, base: Optional[str] = None) -> Dict[str, Any]:
    """Datos de la etiqueta; NoEncontrada si no es AntiJammer o no existe, Invalida si aún no tiene número de pareja.
    {nombre, numero, tipo, socio, corto, socio_corto, socio_tipo, qr}; socio_* = None si la compañera aún no existe."""
    n = aj._nombre_de_codigo(nombre)
    if not n:
        raise aj.NoEncontrada(f"'{(nombre or '')[:40]}' no corresponde a una placa Skudo AntiJammer.")
    aj._asegurar()
    with db.get_db() as c:
        r = c.execute("SELECT id, nombre FROM antijammer_pcb WHERE nombre = ?", (n,)).fetchone()
    if not r:
        raise aj.NoEncontrada(f"{n} no está registrada.")
    par = parejas.de_placa(r["id"])
    if not par:
        raise aj.Invalida(f"{n} no tiene número de pareja: dáselo en Programar o en Emparejar.")
    socio = par["socio"]
    return {"nombre": r["nombre"], "numero": par["numero"], "tipo": par["tipo"], "socio": socio,
            "corto": nombre_corto(r["nombre"]), "socio_corto": nombre_corto(socio) if socio else None,
            "socio_tipo": ("TX" if par["tipo"] == "RX" else "RX") if socio else None, "qr": url_qr(r["nombre"], base)}


def lineas_de(datos: Dict[str, Any]) -> List[str]:
    """['SJ-0020 RX', 'SJ-0010 TX' | 'Sin pareja']."""
    corto = datos.get("corto") or nombre_corto(datos["nombre"])
    socio = datos.get("socio_corto") or (nombre_corto(datos["socio"]) if datos.get("socio") else None)
    socio_tipo = datos.get("socio_tipo") or ("TX" if datos["tipo"] == "RX" else "RX")
    return [f"{corto} {datos['tipo']}", f"{socio} {socio_tipo}" if socio else SIN_PAREJA]


def _qr(datos: Dict[str, Any]) -> str:
    return datos.get("qr") or url_qr(datos["nombre"])


def expandir(codigos: List[str]) -> List[str]:
    """Cada código seguido de su compañera de pareja (sin repetir): la etiqueta se imprime por pareja, RX primero."""
    out: List[str] = []
    for cod in codigos:
        n = aj._nombre_de_codigo(cod) or cod
        try:
            d = datos_de(n)
            grupo = [n, d["socio"]] if d["tipo"] == "RX" else [d["socio"], n]
        except aj.AntijammerError:
            grupo = [n]
        for x in grupo:
            if x and x not in out:
                out.append(x)
    return out


def diseno(datos: Dict[str, Any], label_format: Optional[str] = None) -> Tuple[Any, Caja, int, List[Tuple[str, Caja, float, bool]]]:
    """(formato, caja del QR, puntos por módulo, [(texto, caja, pt, negrita)]): QR (URL de la placa, `datos["qr"]`) a la
    izquierda y, a la derecha, «SJ-0020 RX» grande arriba y la compañera «SJ-0010 TX» debajo, centrados en la zona segura."""
    f = ds.obtener_formato(label_format)
    m = ds.MARGEN_SEGURO_MM
    seguro = Caja(m, m, f.ancho_mm - 2 * m, f.alto_mm - 2 * m)
    unidad = ds.FUENTE_AVANCE_EM * ds.PT_A_MM   # mm por pt y por carácter
    modulos = len(ds.matriz_qr(_qr(datos)))
    textos = lineas_de(datos)
    largo = max(len(t) for t in textos)

    def lado(ppm: int) -> float:
        return (modulos + 2 * ds.SILENCIO_MODULOS) * ppm / ds.DOTS_PER_MM

    ppm = MAX_PUNTOS_QR
    while ppm > 4 and (lado(ppm) > seguro.h + 1e-9
                       or seguro.derecha - (seguro.x + lado(ppm) + ds.SEPARACION_MM) < largo * TEXTO_MIN_PT * unidad):
        ppm -= 1
    lq = lado(ppm)
    qr = Caja(seguro.x, seguro.y + (seguro.h - lq) / 2, lq, lq)
    x = qr.derecha + ds.SEPARACION_MM
    col = Caja(x, seguro.y, seguro.derecha - x, seguro.h)
    if lq > seguro.h + 1e-9 or col.w <= 0:
        raise ValueError(f"El QR no cabe en la zona segura de {f.codigo}.")
    alto = lambda pt: pt * ds.INTERLINEADO * ds.PT_A_MM   # noqa: E731
    filas = [(t, min(pt, col.w / (max(len(t), 1) * unidad))) for t, pt in zip(textos, (PT_PLACA_MAX, PT_SOCIO_MAX))]
    filas[1] = (filas[1][0], min(filas[1][1], filas[0][1] * SOCIO_RELATIVO))
    k = min(1.0, col.h / sum(alto(pt) for _, pt in filas))   # si no cabe en alto, se reduce todo
    filas = [(t, pt * k) for t, pt in filas]
    y = col.y + (col.h - sum(alto(pt) for _, pt in filas)) / 2
    lineas = []
    for t, pt in filas:
        lineas.append((t, Caja(col.x, y, col.w, alto(pt)), pt, True))
        y += alto(pt)
    return f, qr, ppm, lineas


def svg(datos: Dict[str, Any], label_format: Optional[str] = None, borde: bool = False) -> str:
    """SVG a escala real (1 unidad = 1 mm)."""
    f, qr, ppm, lineas = diseno(datos, label_format)
    mod = ppm / ds.DOTS_PER_MM
    x0, y0 = qr.x + ds.SILENCIO_MODULOS * mod, qr.y + ds.SILENCIO_MODULOS * mod
    celdas = "".join(f'<rect x="{x0 + c * mod:.4f}" y="{y0 + r * mod:.4f}" width="{mod:.4f}" height="{mod:.4f}"/>'
                     for r, fila in enumerate(ds.matriz_qr(_qr(datos))) for c, v in enumerate(fila) if v)
    marco = (f'<rect width="{f.ancho_mm:g}" height="{f.alto_mm:g}" rx="2.5" fill="#fff" stroke="#000" stroke-width="0.2"/>' if borde
             else f'<rect width="{f.ancho_mm:g}" height="{f.alto_mm:g}" fill="#fff"/>')
    texto = "".join(f'<text x="{c.x + c.w / 2:.3f}" y="{c.y + c.h / 2:.3f}" text-anchor="middle" dominant-baseline="central" '
                    f'font-size="{pt * ds.PT_A_MM:.4f}" font-weight="700">{xml_escape(t)}</text>' for t, c, pt, _b in lineas)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f.ancho_mm:g}mm" height="{f.alto_mm:g}mm" viewBox="0 0 {f.ancho_mm:g} {f.alto_mm:g}">'
            f'{marco}<g fill="#000" shape-rendering="crispEdges">{celdas}</g>'
            f'<g fill="#000" font-family="{ds.FUENTE_SVG}">{texto}</g></svg>')


def dymo_xml(datos: Dict[str, Any], label_format: Optional[str] = None) -> str:
    """`.dymo` (DYMO Connect) para `openLabelXml`: BarcodeObject QR (URL de la placa) + un TextObject centrado por línea."""
    f, qr, _ppm, lineas = diseno(datos, label_format)
    seg = Caja(ds.MARGEN_SEGURO_MM, ds.MARGEN_SEGURO_MM, f.ancho_mm - 2 * ds.MARGEN_SEGURO_MM, f.alto_mm - 2 * ds.MARGEN_SEGURO_MM)
    negro = DymoService._color(1, 0, 0, 0)
    margen = '<Margin><DYMOThickness Left="0" Top="0" Right="0" Bottom="0" /></Margin>'
    pul = ds._pulg

    def layout(c: Caja) -> str:
        return (f"<ObjectLayout><DYMOPoint><X>{pul(c.x)}</X><Y>{pul(c.y)}</Y></DYMOPoint>"
                f"<Size><Width>{pul(c.w)}</Width><Height>{pul(c.h)}</Height></Size></ObjectLayout>")

    def texto(i: int, valor: str, pt: float, c: Caja, negrita: bool) -> str:
        fuente = (f"<FontInfo><FontName>{ds.FUENTE}</FontName><FontSize>{round(pt, 1):g}</FontSize><IsBold>{negrita}</IsBold>"
                  f"<IsItalic>False</IsItalic><IsUnderline>False</IsUnderline><FontBrush>{negro}</FontBrush></FontInfo>")
        return f"""        <TextObject>
          <Name>TEXTO{i}</Name>
          {DymoService._brushes()}
          <Rotation>Rotation0</Rotation>
          <OutlineThickness>1</OutlineThickness>
          <IsOutlined>False</IsOutlined>
          <BorderStyle>SolidLine</BorderStyle>
          {margen}
          <HorizontalAlignment>Center</HorizontalAlignment>
          <VerticalAlignment>Middle</VerticalAlignment>
          <FitMode>AlwaysFit</FitMode>
          <IsVertical>False</IsVertical>
          <FormattedText>
            <FitMode>AlwaysFit</FitMode>
            <HorizontalAlignment>Center</HorizontalAlignment>
            <VerticalAlignment>Middle</VerticalAlignment>
            <IsVertical>False</IsVertical>
            <LineTextSpan><TextSpan><Text>{xml_escape(valor)}</Text>{fuente}</TextSpan></LineTextSpan>
          </FormattedText>
          {layout(c)}
        </TextObject>
"""

    textos = "".join(texto(i + 1, t, pt, c, b) for i, (t, c, pt, b) in enumerate(lineas))
    return f"""<?xml version="1.0" encoding="utf-8"?>
<DesktopLabel Version="1">
  <DYMOLabel Version="3">
    <Description>Skudo AntiJammer {xml_escape(" / ".join(lineas_de(datos)))} {datos['nombre']} {f.ancho_mm:g}x{f.alto_mm:g} mm</Description>
    <Orientation>Landscape</Orientation>
    <LabelName>{f.nombre_dcd}</LabelName>
    <InitialLength>0</InitialLength>
    <BorderStyle>SolidLine</BorderStyle>
    <DYMORect>
      <DYMOPoint><X>{pul(seg.x)}</X><Y>{pul(seg.y)}</Y></DYMOPoint>
      <Size><Width>{pul(seg.w)}</Width><Height>{pul(seg.h)}</Height></Size>
    </DYMORect>
    <BorderColor>{negro}</BorderColor>
    <BorderThickness>1</BorderThickness>
    <Show_Border>False</Show_Border>
    <DynamicLayoutManager>
      <RotationBehavior>ClearObjects</RotationBehavior>
      <LabelObjects>
        <BarcodeObject>
          <Name>QR</Name>
          {DymoService._brushes()}
          <Rotation>Rotation0</Rotation>
          <OutlineThickness>1</OutlineThickness>
          <IsOutlined>False</IsOutlined>
          <BorderStyle>SolidLine</BorderStyle>
          {margen}
          <BarcodeFormat>QRCode</BarcodeFormat>
          <Data>
            <MultiDataString>
              <DataString>{xml_escape(_qr(datos))}</DataString>
            </MultiDataString>
          </Data>
          <HorizontalAlignment>Center</HorizontalAlignment>
          <VerticalAlignment>Middle</VerticalAlignment>
          <Size>Medium</Size>
          <TextPosition>None</TextPosition>
          <FontInfo><FontName>{ds.FUENTE}</FontName><FontSize>8</FontSize><IsBold>False</IsBold><IsItalic>False</IsItalic><IsUnderline>False</IsUnderline><FontBrush>{negro}</FontBrush></FontInfo>
          {layout(qr)}
        </BarcodeObject>
{textos}      </LabelObjects>
    </DynamicLayoutManager>
  </DYMOLabel>
  <LabelApplication>Blank</LabelApplication>
  <DataTable>
    <Columns></Columns>
    <Rows></Rows>
  </DataTable>
</DesktopLabel>"""
