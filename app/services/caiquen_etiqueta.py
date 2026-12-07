"""Etiqueta DYMO 30334 (57 x 32 mm) de una pareja Caiquén 212 + tarjeta ECUMATICS (v1.4.124).

QR a la izquierda con el texto plano «CAIQUEN 212 SN 12345\\nECUMATICS_V11_0001»; a la derecha «CAIQUÉN 212»,
«SN 12345» grande y la etiqueta de la tarjeta. Reutiliza el motor de antijammer_etiqueta (zona segura, QR, fuente) y la cola
de la DYMO compartida (dymo_remoto, tipo «caiquen»)."""
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from app.services import dymo_service as ds
from app.services.antijammer_etiqueta import MAX_PUNTOS_QR
from app.services.dymo_service import Caja

TITULO = "CAIQUÉN 212"
PT_TITULO_MAX, PT_SERIE_MAX, PT_TARJETA_MAX, TEXTO_MIN_PT = 14.0, 26.0, 12.0, 8.0


def texto_qr(serie: str, etiqueta: str) -> str:
    return f"CAIQUEN 212 SN {serie}\n{etiqueta}"


def datos_de(pareja: Dict[str, Any]) -> Dict[str, Any]:
    """pareja = dict de caiquen_parejas.formatear (o {serie, etiqueta})."""
    serie = pareja["serie"]
    etiqueta = pareja["pcb"]["etiqueta"] if "pcb" in pareja else pareja["etiqueta"]
    return {"serie": serie, "etiqueta": etiqueta, "qr": texto_qr(serie, etiqueta)}


def lineas_de(d: Dict[str, Any]) -> List[str]:
    return [TITULO, f"SN {d['serie']}", d["etiqueta"]]


def diseno(d: Dict[str, Any], label_format: Optional[str] = None) -> Tuple[Any, Caja, int, List[Tuple[str, Caja, float, bool]]]:
    f = ds.obtener_formato(label_format)
    m = ds.MARGEN_SEGURO_MM
    seguro = Caja(m, m, f.ancho_mm - 2 * m, f.alto_mm - 2 * m)
    unidad = ds.FUENTE_AVANCE_EM * ds.PT_A_MM
    modulos = len(ds.matriz_qr(d["qr"]))
    textos = lineas_de(d)

    def lado(ppm: int) -> float:
        return (modulos + 2 * ds.SILENCIO_MODULOS) * ppm / ds.DOTS_PER_MM

    ppm = MAX_PUNTOS_QR
    while ppm > 3 and (lado(ppm) > seguro.h + 1e-9
                       or seguro.derecha - (seguro.x + lado(ppm) + ds.SEPARACION_MM) < max(len(t) for t in textos) * TEXTO_MIN_PT * unidad):
        ppm -= 1
    lq = lado(ppm)
    qr = Caja(seguro.x, seguro.y + (seguro.h - lq) / 2, lq, lq)
    x = qr.derecha + ds.SEPARACION_MM
    col = Caja(x, seguro.y, seguro.derecha - x, seguro.h)
    if lq > seguro.h + 1e-9 or col.w <= 0:
        raise ValueError(f"El QR no cabe en la zona segura de {f.codigo}.")
    alto = lambda pt: pt * ds.INTERLINEADO * ds.PT_A_MM   # noqa: E731
    filas = [(t, min(pt, col.w / (max(len(t), 1) * unidad))) for t, pt in zip(textos, (PT_TITULO_MAX, PT_SERIE_MAX, PT_TARJETA_MAX))]
    k = min(1.0, col.h / sum(alto(pt) for _, pt in filas))
    filas = [(t, pt * k) for t, pt in filas]
    y = col.y + (col.h - sum(alto(pt) for _, pt in filas)) / 2
    lineas = []
    for t, pt in filas:
        lineas.append((t, Caja(col.x, y, col.w, alto(pt)), pt, True))
        y += alto(pt)
    return f, qr, ppm, lineas


def svg(d: Dict[str, Any], label_format: Optional[str] = None, borde: bool = False) -> str:
    f, qr, ppm, lineas = diseno(d, label_format)
    mod = ppm / ds.DOTS_PER_MM
    x0, y0 = qr.x + ds.SILENCIO_MODULOS * mod, qr.y + ds.SILENCIO_MODULOS * mod
    celdas = "".join(f'<rect x="{x0 + c * mod:.4f}" y="{y0 + r * mod:.4f}" width="{mod:.4f}" height="{mod:.4f}"/>'
                     for r, fila in enumerate(ds.matriz_qr(d["qr"])) for c, v in enumerate(fila) if v)
    marco = (f'<rect width="{f.ancho_mm:g}" height="{f.alto_mm:g}" rx="2.5" fill="#fff" stroke="#000" stroke-width="0.2"/>' if borde
             else f'<rect width="{f.ancho_mm:g}" height="{f.alto_mm:g}" fill="#fff"/>')
    texto = "".join(f'<text x="{c.x + c.w / 2:.3f}" y="{c.y + c.h / 2:.3f}" text-anchor="middle" dominant-baseline="central" '
                    f'font-size="{pt * ds.PT_A_MM:.4f}" font-weight="700">{xml_escape(t)}</text>' for t, c, pt, _b in lineas)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f.ancho_mm:g}mm" height="{f.alto_mm:g}mm" viewBox="0 0 {f.ancho_mm:g} {f.alto_mm:g}">'
            f'{marco}<g fill="#000" shape-rendering="crispEdges">{celdas}</g>'
            f'<g fill="#000" font-family="{ds.FUENTE_SVG}">{texto}</g></svg>')
