"""v1.4.141: API de «Etiquetas libres» del módulo Impresora (/api/etiquetas-libres).

La sesión, el módulo y el rol (el consultor solo lee) los valida el middleware. 404 no existe, 422 diseño inválido, 503 sin
DYMO compartida disponible."""
import base64
import binascii
import logging
from typing import Any, Callable, List, Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from app.routers.activos import _por, _sin_cache
from app.services import dymo_remoto
from app.services import dymo_service as ds
from app.services import etiquetas_libres as svc

router = APIRouter(prefix="/api/etiquetas-libres", tags=["Impresora (etiquetas libres)"])
log = logging.getLogger(__name__)
PNG_MAX = 1_500_000   # base64 de una imagen de 89 x 28 mm a 300 dpi: de sobra


class Elemento(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    tipo: Literal["texto", "qr", "linea", "marco"]
    x: float = Field(..., ge=-0.01, le=200)
    y: float = Field(..., ge=-0.01, le=200)
    w: float = Field(..., ge=0.2, le=200)
    h: float = Field(..., ge=0.2, le=200)
    texto: str = Field("", max_length=500)
    auto: bool = True
    pt: float = Field(12, ge=svc.PT_MIN, le=svc.PT_MAX)
    negrita: bool = True
    alinea: Literal["izq", "centro", "der"] = "centro"
    rotacion: Literal[0, 90, 180, 270] = 0
    grosor: float = Field(0.5, ge=0.2, le=5)


class Diseno(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    ancho: float = Field(..., ge=15, le=105)
    alto: float = Field(..., ge=10, le=105)
    elementos: List[Elemento] = Field(..., min_length=1, max_length=30)


class GuardarIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    nombre: str = Field(..., min_length=1, max_length=80)
    diseno: Diseno


class ImprimirIn(BaseModel):
    diseno: Diseno
    copias: int = Field(1, ge=1, le=20)
    nombre: str = Field("", max_length=80)
    id: Optional[int] = Field(None, gt=0)


class ImpresoIn(BaseModel):
    copias: int = Field(1, ge=1, le=99)


class SvgIn(BaseModel):
    diseno: Diseno
    rollo: Optional[Literal["30334", "30252"]] = None


class QrIn(BaseModel):
    texto: str = Field(..., min_length=1, max_length=500)


class XmlIn(BaseModel):
    rollo: Literal["30334", "30252"]
    png: str = Field(..., max_length=PNG_MAX)


def _ejecutar(fn: Callable[..., Any], *args: Any) -> Any:
    try:
        return fn(*args)
    except svc.NoEncontrada as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.get("", summary="Etiquetas guardadas")
def listar():
    return {"items": svc.listar()}


@router.post("", status_code=201, summary="Guarda una etiqueta nueva")
def crear(body: GuardarIn, request: Request):
    return _ejecutar(svc.guardar, body.nombre, body.diseno.model_dump(), _por(request))


def _filas_qr(texto: str) -> List[str]:
    return ["".join("1" if v else "0" for v in fila) for fila in _ejecutar(ds.matriz_qr, texto)]


@router.post("/qr", summary="Matriz del QR (la misma que se imprime), para dibujarlo en el editor")
def qr(body: QrIn):
    texto = svc.limpio(body.texto)
    if not texto.strip():
        raise HTTPException(422, "El QR no tiene contenido.")
    return {"filas": _filas_qr(texto)}


@router.post("/svg", summary="SVG a escala real; con `rollo`, centrado en ese rollo")
def dibujar(body: SvgIn):
    d = _ejecutar(svc.validar, body.diseno.model_dump())
    return _sin_cache(_ejecutar(svc.en_rollo, d, body.rollo) if body.rollo else svc.svg(d), "image/svg+xml")


@router.post("/xml", summary="XML de DYMO Connect con la etiqueta como imagen (impresora USB de este equipo)")
def xml(body: XmlIn):
    try:
        datos = base64.b64decode(body.png, validate=True)
    except (binascii.Error, ValueError):
        datos = b""
    if not datos.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(422, "La imagen de la etiqueta no es un PNG válido.")
    return _sin_cache(svc.xml_dymo(body.png, body.rollo), "application/xml; charset=utf-8")


@router.post("/imprimir", summary="Envía el diseño a la DYMO compartida (rollo 57 x 32 mm)")
def imprimir(body: ImprimirIn, request: Request):
    d = _ejecutar(svc.validar, body.diseno.model_dump())
    _ejecutar(svc.en_rollo, d)   # si no cabe en el rollo se avisa antes de encolar
    nombre = " ".join(body.nombre.split()) or "sin nombre"
    try:
        t = dymo_remoto.encolar("libre", {"diseno": d}, body.copias, f"Etiqueta libre · {nombre}", _por(request))
    except ValueError as e:
        log.warning("Etiqueta libre: DYMO compartida no disponible (%s)", e)
        raise HTTPException(503, str(e))
    if body.id:
        svc.registrar_impresion(body.id, body.copias)
    return {"ok": True, "trabajo_id": t["id"]}


@router.get("/{eid}", summary="Etiqueta guardada con su diseño y las matrices de sus QR (el consultor no puede pedirlas por POST)")
def obtener(eid: int):
    e = _ejecutar(svc.obtener, eid)
    textos = {x["texto"] for x in e["diseno"]["elementos"] if x["tipo"] == "qr"}
    return {**e, "qr": {t: _filas_qr(t) for t in textos}}


@router.put("/{eid}", summary="Guarda los cambios de una etiqueta")
def editar(eid: int, body: GuardarIn, request: Request):
    return _ejecutar(svc.guardar, body.nombre, body.diseno.model_dump(), _por(request), eid)


@router.delete("/{eid}", status_code=204, summary="Elimina una etiqueta guardada")
def eliminar(eid: int):
    _ejecutar(svc.eliminar, eid)
    return Response(status_code=204)


@router.post("/{eid}/impreso", summary="El navegador avisa que imprimió con DYMO Connect local")
def impreso(eid: int, body: ImpresoIn):
    svc.registrar_impresion(eid, body.copias)
    return {"ok": True}


@router.get("/{eid}/etiqueta.svg", summary="Miniatura / vista previa a escala real")
def etiqueta_svg(eid: int):
    return _sin_cache(svc.svg(_ejecutar(svc.obtener, eid)["diseno"]), "image/svg+xml")
