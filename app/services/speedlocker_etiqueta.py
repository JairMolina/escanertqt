"""Etiqueta DYMO 30334 (57 x 32 mm) del módulo SpeedLocker (v1.4.143): «SpeedLocker» y debajo el número de 4 dígitos muy grande.
v1.4.144: QR a la izquierda con la dirección de la ficha (`<base>/speedlocker?pcb=SL-V2-0024`). El firmware no va escrito en el QR: la ficha
muestra siempre el actual, aunque la placa se reprograme después de imprimir. Reutiliza la zona segura y la fuente de `dymo_service`.
Salidas: SVG a escala 1 unidad = 1 mm (vista, navegador y DYMO compartida) y `.dymo` (DYMO Connect local)."""
import os
import re
from typing import List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from app.database import db
from app.database.models import VERSION_SPEEDLOCKER, parse_speedlocker
from app.services import dymo_service as ds
from app.services import speedlocker as sl
from app.services.dymo_service import Caja, DymoService

TITULO = "SpeedLocker"
TITULO_MIN_PT = 14.0   # el QR cede tamaño antes de que el título baje de aquí
MAX_PUNTOS_QR = 11


def numero_de(texto) -> Optional[str]:
    """'24' | '0024' | 'SL-0024' | 'SL-V2-0024' -> '0024'; None si no es válido (0000, no ASCII, otro texto)."""
    raw = texto.strip() if isinstance(texto, str) else ""
    if not raw:
        return None
    if re.fullmatch(r"[0-9]{1,4}", raw):
        n = int(raw)
    else:
        p = parse_speedlocker(raw)
        if not p or not re.fullmatch(r"[0-9]{4}", p["serie"]):
            return None
        n = int(p["serie"])
    return f"{n:04d}" if 1 <= n <= 9999 else None


def nombre_de(numero: str) -> str:
    """Placa registrada con ese número (si hay de varias versiones, la habitual y si no la más reciente); sin registrar, la V2 por omisión."""
    defecto = sl.nombre_canonico(VERSION_SPEEDLOCKER, numero)
    sl._asegurar()
    with db.get_db() as c:
        r = c.execute("SELECT nombre FROM speedlocker_pcb WHERE serie = ? ORDER BY nombre = ? DESC, id DESC LIMIT 1", (numero, defecto)).fetchone()
    return r["nombre"] if r else defecto


def texto_qr(numero: str) -> str:
    """`<TQT_PUBLIC_URL>/speedlocker?pcb=<placa>`; sin dirección pública configurada, el nombre de la placa."""
    b = os.getenv("TQT_PUBLIC_URL", "").strip().rstrip("/")
    n = nombre_de(numero)
    return f"{b}/speedlocker?pcb={n}" if b else n


def diseno(numero: str, qr: str, label_format: Optional[str] = None) -> Tuple[object, Caja, int, List[Tuple[str, Caja, float, bool]]]:
    """(formato, caja del QR, puntos por módulo, [(texto, caja, pt, negrita)]): QR a la izquierda; a la derecha «SpeedLocker» y el
    número debajo, más grande. Todo dentro de la zona segura y centrado en vertical."""
    f = ds.obtener_formato(label_format)
    m = ds.MARGEN_SEGURO_MM
    seg = Caja(m, m, f.ancho_mm - 2 * m, f.alto_mm - 2 * m)
    unidad = ds.FUENTE_AVANCE_EM * ds.PT_A_MM            # mm por pt y por carácter
    alto = lambda pt: pt * ds.INTERLINEADO * ds.PT_A_MM  # noqa: E731
    modulos = len(ds.matriz_qr(qr)) + 2 * ds.SILENCIO_MODULOS
    lado = lambda p: modulos * p / ds.DOTS_PER_MM        # noqa: E731
    ppm = MAX_PUNTOS_QR
    while ppm > 4 and (lado(ppm) > seg.h + 1e-9 or seg.w - lado(ppm) - ds.SEPARACION_MM < len(TITULO) * TITULO_MIN_PT * unidad):
        ppm -= 1
    lq = lado(ppm)
    caja_qr = Caja(seg.x, seg.y + (seg.h - lq) / 2, lq, lq)
    x = caja_qr.derecha + ds.SEPARACION_MM
    ancho = seg.derecha - x
    if lq > seg.h + 1e-9 or ancho <= 0:
        raise ValueError(f"El QR no cabe en la zona segura de {f.codigo}.")
    pt1 = ancho / (len(TITULO) * unidad)
    pt2 = min(ancho / (len(numero) * unidad), seg.h / (ds.INTERLINEADO * ds.PT_A_MM) - pt1)
    filas = [(TITULO, pt1), (numero, pt2)]
    y = seg.y + (seg.h - sum(alto(pt) for _, pt in filas)) / 2
    out = []
    for t, pt in filas:
        out.append((t, Caja(x, y, ancho, alto(pt)), pt, True))
        y += alto(pt)
    return f, caja_qr, ppm, out


def svg(numero: str, label_format: Optional[str] = None, borde: bool = False) -> str:
    qr = texto_qr(numero)
    f, caja, ppm, lineas = diseno(numero, qr, label_format)
    mod = ppm / ds.DOTS_PER_MM
    x0, y0 = caja.x + ds.SILENCIO_MODULOS * mod, caja.y + ds.SILENCIO_MODULOS * mod
    celdas = "".join(f'<rect x="{x0 + c * mod:.4f}" y="{y0 + r * mod:.4f}" width="{mod:.4f}" height="{mod:.4f}"/>'
                     for r, fila in enumerate(ds.matriz_qr(qr)) for c, v in enumerate(fila) if v)
    marco = (f'<rect width="{f.ancho_mm:g}" height="{f.alto_mm:g}" rx="2.5" fill="#fff" stroke="#000" stroke-width="0.2"/>' if borde
             else f'<rect width="{f.ancho_mm:g}" height="{f.alto_mm:g}" fill="#fff"/>')
    texto = "".join(f'<text x="{c.x + c.w / 2:.3f}" y="{c.y + c.h / 2:.3f}" text-anchor="middle" dominant-baseline="central" '
                    f'font-size="{pt * ds.PT_A_MM:.4f}" font-weight="700">{xml_escape(t)}</text>' for t, c, pt, _b in lineas)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f.ancho_mm:g}mm" height="{f.alto_mm:g}mm" viewBox="0 0 {f.ancho_mm:g} {f.alto_mm:g}">'
            f'{marco}<g fill="#000" shape-rendering="crispEdges">{celdas}</g><g fill="#000" font-family="{ds.FUENTE_SVG}">{texto}</g></svg>')


def dymo_xml(numero: str, label_format: Optional[str] = None) -> str:
    """`.dymo` (DYMO Connect): BarcodeObject QR y dos TextObject centrados."""
    qr = texto_qr(numero)
    f, caja, _ppm, lineas = diseno(numero, qr, label_format)
    m = ds.MARGEN_SEGURO_MM
    pul = ds._pulg
    negro = DymoService._color(1, 0, 0, 0)
    margen = '<Margin><DYMOThickness Left="0" Top="0" Right="0" Bottom="0" /></Margin>'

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
    <Description>{TITULO} {numero} {f.ancho_mm:g}x{f.alto_mm:g} mm</Description>
    <Orientation>Landscape</Orientation>
    <LabelName>{f.nombre_dcd}</LabelName>
    <InitialLength>0</InitialLength>
    <BorderStyle>SolidLine</BorderStyle>
    <DYMORect>
      <DYMOPoint><X>{pul(m)}</X><Y>{pul(m)}</Y></DYMOPoint>
      <Size><Width>{pul(f.ancho_mm - 2 * m)}</Width><Height>{pul(f.alto_mm - 2 * m)}</Height></Size>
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
              <DataString>{xml_escape(qr)}</DataString>
            </MultiDataString>
          </Data>
          <HorizontalAlignment>Center</HorizontalAlignment>
          <VerticalAlignment>Middle</VerticalAlignment>
          <Size>Medium</Size>
          <TextPosition>None</TextPosition>
          <FontInfo><FontName>{ds.FUENTE}</FontName><FontSize>8</FontSize><IsBold>False</IsBold><IsItalic>False</IsItalic><IsUnderline>False</IsUnderline><FontBrush>{negro}</FontBrush></FontInfo>
          {layout(caja)}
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
