"""Etiqueta DYMO 30334 (57 x 32 mm) del módulo SpeedLocker (v1.4.143): SOLO «SpeedLocker» y debajo el número de 4 dígitos muy grande.
Sin QR, versión, línea ni marco. Reutiliza la zona segura y la fuente de `dymo_service`.
Salidas: SVG a escala 1 unidad = 1 mm (vista, navegador y DYMO compartida) y `.dymo` (DYMO Connect local)."""
import re
from typing import List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from app.database.models import parse_speedlocker
from app.services import dymo_service as ds
from app.services.dymo_service import Caja, DymoService

TITULO = "SpeedLocker"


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


def diseno(numero: str, label_format: Optional[str] = None) -> Tuple[object, List[Tuple[str, Caja, float, bool]]]:
    """(formato, [(texto, caja, pt, negrita)]): «SpeedLocker» casi al ancho útil y el número debajo, más grande; bloque centrado."""
    f = ds.obtener_formato(label_format)
    m = ds.MARGEN_SEGURO_MM
    seg = Caja(m, m, f.ancho_mm - 2 * m, f.alto_mm - 2 * m)
    unidad = ds.FUENTE_AVANCE_EM * ds.PT_A_MM            # mm por pt y por carácter
    alto = lambda pt: pt * ds.INTERLINEADO * ds.PT_A_MM  # noqa: E731
    pt1 = seg.w / (len(TITULO) * unidad)                  # el título ocupa todo el ancho útil
    pt2_ancho = seg.w / (len(numero) * unidad)
    pt2 = min(pt2_ancho, seg.h / (ds.INTERLINEADO * ds.PT_A_MM) - pt1)   # lo que quede de alto
    if pt2 < pt1 * 1.2:                                   # alto insuficiente: se reduce el título para que el número domine
        pt1 = seg.h / (ds.INTERLINEADO * ds.PT_A_MM) / 2.4
        pt2 = min(pt2_ancho, seg.h / (ds.INTERLINEADO * ds.PT_A_MM) - pt1)
    filas = [(TITULO, pt1), (numero, pt2)]
    y = seg.y + (seg.h - sum(alto(pt) for _, pt in filas)) / 2
    out = []
    for t, pt in filas:
        out.append((t, Caja(seg.x, y, seg.w, alto(pt)), pt, True))
        y += alto(pt)
    return f, out


def svg(numero: str, label_format: Optional[str] = None, borde: bool = False) -> str:
    f, lineas = diseno(numero, label_format)
    marco = (f'<rect width="{f.ancho_mm:g}" height="{f.alto_mm:g}" rx="2.5" fill="#fff" stroke="#000" stroke-width="0.2"/>' if borde
             else f'<rect width="{f.ancho_mm:g}" height="{f.alto_mm:g}" fill="#fff"/>')
    texto = "".join(f'<text x="{c.x + c.w / 2:.3f}" y="{c.y + c.h / 2:.3f}" text-anchor="middle" dominant-baseline="central" '
                    f'font-size="{pt * ds.PT_A_MM:.4f}" font-weight="700">{xml_escape(t)}</text>' for t, c, pt, _b in lineas)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f.ancho_mm:g}mm" height="{f.alto_mm:g}mm" viewBox="0 0 {f.ancho_mm:g} {f.alto_mm:g}">'
            f'{marco}<g fill="#000" font-family="{ds.FUENTE_SVG}">{texto}</g></svg>')


def dymo_xml(numero: str, label_format: Optional[str] = None) -> str:
    """`.dymo` (DYMO Connect): dos TextObject centrados, sin más objetos."""
    f, lineas = diseno(numero, label_format)
    m = ds.MARGEN_SEGURO_MM
    pul = ds._pulg
    negro = DymoService._color(1, 0, 0, 0)
    margen = '<Margin><DYMOThickness Left="0" Top="0" Right="0" Bottom="0" /></Margin>'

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
          <ObjectLayout><DYMOPoint><X>{pul(c.x)}</X><Y>{pul(c.y)}</Y></DYMOPoint><Size><Width>{pul(c.w)}</Width><Height>{pul(c.h)}</Height></Size></ObjectLayout>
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
{textos}      </LabelObjects>
    </DynamicLayoutManager>
  </DYMOLabel>
  <LabelApplication>Blank</LabelApplication>
  <DataTable>
    <Columns></Columns>
    <Rows></Rows>
  </DataTable>
</DesktopLabel>"""
