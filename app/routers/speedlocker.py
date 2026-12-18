"""API del módulo SpeedLocker (v1.4.32): misma forma que /api/antijammer (rutas, parámetros y JSON), solo cambia el prefijo
y el nombre de la placa. El consultor solo lee (lo aplica el middleware de roles)."""
from typing import List, Literal, Optional

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.routers.auth import usuario_actual
from app.database import db
from app.services import dymo_remoto
from app.services import speedlocker as svc
from app.services import speedlocker_etiqueta as etq
from app.services.dymo_service import FORMATO_POR_DEFECTO as FORMATO_ETQ

router = APIRouter(prefix="/api/speedlocker", tags=["SpeedLocker"])


class EscaneoSl(BaseModel):
    codigo: str = Field(..., max_length=200)
    lote: str = Field("", max_length=60)


class AltaManual(BaseModel):
    version: str = Field(..., min_length=1, max_length=10)
    serie: str = Field(..., min_length=1, max_length=10)
    lote: str = Field("", max_length=60)


class FirmwareSl(BaseModel):
    firmware: Optional[str] = Field(None, max_length=60)


class EdicionSl(BaseModel):
    version: Optional[str] = Field(None, max_length=10)
    serie: Optional[str] = Field(None, max_length=10)
    lote: Optional[str] = Field(None, max_length=60)
    estado: Optional[str] = Field(None, max_length=20)
    nota: Optional[str] = Field(None, max_length=500)


class RenombrarLote(BaseModel):
    de: str = Field(..., max_length=60)
    a: str = Field(..., max_length=60)


class MasaSl(BaseModel):
    ids: List[int] = Field(..., min_length=1, max_length=5000)
    accion: Literal["firmware", "version", "lote", "estado", "eliminar"]
    valor: Optional[str] = Field(None, max_length=60)


def _http(e: svc.SpeedlockerError) -> HTTPException:
    if isinstance(e, svc.NoEncontrada):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    if isinstance(e, svc.Duplicada):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    return HTTPException(status_code=422, detail=str(e))


async def _ejecutar(fn, *args):
    try:
        return await run_in_threadpool(fn, *args)
    except svc.SpeedlockerError as e:
        raise _http(e)


def _email(request: Request) -> Optional[str]:
    return usuario_actual(request).get("email")


class EtiquetasSl(BaseModel):
    numeros: List[str] = Field(..., min_length=1, max_length=100)
    copias: int = Field(1, ge=1, le=20)


def _lista(texto: str) -> List[str]:
    """Valores separados por comas, sin vacíos ni repetidos; más de 100 -> 422 (no se recorta en silencio)."""
    out = list(dict.fromkeys(c.strip() for c in (texto or "").split(",") if c.strip()))
    if len(out) > 100:
        raise HTTPException(422, "Máximo 100 por solicitud.")
    return out


def _numeros(valores: List[str]):
    """([números canónicos sin repetir, en orden], [errores])."""
    nums, errores = [], []
    for v in valores:
        n = etq.numero_de(v)
        if n is None:
            errores.append({"codigo": str(v)[:40], "detail": f"«{str(v)[:40]}» no es un número SpeedLocker válido (1 a 9999)."})
        elif n not in nums:
            nums.append(n)
    return nums, errores


@router.get("/etiquetas/estado", summary="Estado de la DYMO compartida para imprimir etiquetas SpeedLocker")
async def etiquetas_estado():
    return await run_in_threadpool(dymo_remoto.estado)


@router.get("/etiquetas/vista", summary="Vista previa SVG (1 unidad = 1 mm) de etiquetas SpeedLocker por número")
async def etiquetas_vista(numeros: str = Query(..., min_length=1, max_length=4000, description="números separados por comas (máx. 100)")):
    nums, errores = _numeros(_lista(numeros))
    items = await run_in_threadpool(lambda: [{"numero": n, "svg": etq.svg(n, FORMATO_ETQ)} for n in nums])
    return {"items": items, "errores": errores}


@router.get("/etiquetas/trabajos", summary="Avance de trabajos de impresión SpeedLocker")
async def etiquetas_trabajos(ids: str = Query(..., min_length=1, max_length=4000, description="ids separados por comas (máx. 100)")):
    lista = _lista(ids)

    def _go():
        est = dymo_remoto.trabajos(lista)
        tipos = {}
        if est:
            with db.get_db() as c:
                tipos = {r["id"]: r["tipo"] for r in c.execute(
                    f"SELECT id,tipo FROM dymo_trabajos WHERE id IN ({','.join('?' * len(est))})", list(est))}
        out = []
        for i in lista:
            e = est.get(i)
            if e is None or tipos.get(i) != "speedlocker":
                out.append({"trabajo": i, "estado": "error", "detalle": "Trabajo no encontrado o no es una etiqueta SpeedLocker.", "copias": 0, "hechas": 0})
            else:
                out.append({"trabajo": i, "estado": e["estado"], "detalle": e["detalle"] or "", "copias": e["copias"], "hechas": e["hechas"]})
        return {"trabajos": out, "terminado": all(t["estado"] in dymo_remoto.FINALES for t in out)}
    return await run_in_threadpool(_go)


@router.get("/etiquetas/{numero}/xml", summary="XML .dymo de la etiqueta SpeedLocker para DYMO Connect local")
async def etiqueta_xml(numero: str):
    n = etq.numero_de(numero)
    if n is None:
        raise HTTPException(422, "Número SpeedLocker inválido (1 a 9999).")
    return Response(content=await run_in_threadpool(etq.dymo_xml, n, FORMATO_ETQ), media_type="application/xml", headers={"Cache-Control": "no-store"})


@router.post("/etiquetas/imprimir", summary="Encola etiquetas SpeedLocker en la DYMO compartida; 503 si no hay DYMO disponible")
async def etiquetas_imprimir(body: EtiquetasSl, request: Request):
    nums, errores = _numeros(body.numeros)
    if not nums:
        raise HTTPException(422, "Ningún número SpeedLocker válido.")
    por = _email(request) or ""

    def _go():
        if not dymo_remoto.estado()["disponible"]:
            raise HTTPException(503, "La DYMO compartida no está en línea o la impresora no está lista; no se envió ninguna etiqueta.")
        enc, errs = [], list(errores)
        for n in nums:
            try:
                t = dymo_remoto.encolar("speedlocker", {"numero": n}, body.copias, f"SpeedLocker {n}", por)
                enc.append({"numero": n, "trabajo": t["id"]})
            except ValueError as e:
                errs.append({"codigo": n, "detail": str(e)})
        return {"encolados": len(enc), "trabajos": enc, "errores": errs}
    return await run_in_threadpool(_go)


@router.post("/escanear", summary="Registrar una placa SpeedLocker por su QR (idempotente)")
async def escanear(body: EscaneoSl, request: Request):
    return await run_in_threadpool(svc.escanear, body.codigo, body.lote, _email(request))


# Rutas fijas antes de /pcb/{pcb_id}
@router.post("/pcb/manual", status_code=status.HTTP_201_CREATED, summary="Alta manual por versión y serie")
async def alta_manual(body: AltaManual, request: Request):
    return {"pcb": await _ejecutar(svc.alta_manual, body.version, body.serie, body.lote, _email(request))}


@router.post("/pcb/masa", summary="Acción sobre varias placas (todo o nada)")
async def masa(body: MasaSl, request: Request):
    return await _ejecutar(svc.masa, body.ids, body.accion, body.valor, _email(request))


@router.get("/pcb/por-codigo", summary="Placa por QR, nombre o serie, con su historial")
async def por_codigo(codigo: str = Query(..., min_length=1, max_length=200)):
    return await _ejecutar(svc.por_codigo, codigo)


@router.get("/pcb", summary="Placas SpeedLocker registradas (más recientes primero)")
async def listar(q: Optional[str] = Query(None, max_length=100), estado: Optional[str] = Query(None, max_length=20),
                 version: Optional[str] = Query(None, max_length=10), firmware: Optional[str] = Query(None, max_length=60),
                 lote: Optional[str] = Query(None, max_length=60), limit: int = Query(500, ge=1, le=5000)):
    return await _ejecutar(svc.listar, lote, limit, q, estado, version, firmware)


@router.get("/eventos", summary="Movimientos SpeedLocker (filtrados y paginados)")
async def eventos(accion: Optional[str] = Query(None, max_length=20), q: Optional[str] = Query(None, max_length=100),
                  desde: Optional[str] = Query(None, max_length=10), hasta: Optional[str] = Query(None, max_length=10),
                  limit: int = Query(200, ge=1, le=2000), offset: int = Query(0, ge=0)):
    return await _ejecutar(svc.eventos, accion, q, desde, hasta, limit, offset)


@router.get("/lotes", summary="Lotes con conteos por estado")
async def lotes():
    return await _ejecutar(svc.lotes)


@router.post("/lotes/renombrar", summary="Renombrar un lote (todas sus placas)")
async def renombrar_lote(body: RenombrarLote, request: Request):
    return await _ejecutar(svc.renombrar_lote, body.de, body.a, _email(request))


@router.get("/exportar", summary="Exportar placas y movimientos a Excel (.xlsx)")
async def exportar(q: Optional[str] = Query(None, max_length=100), estado: Optional[str] = Query(None, max_length=20),
                   version: Optional[str] = Query(None, max_length=10), firmware: Optional[str] = Query(None, max_length=60),
                   lote: Optional[str] = Query(None, max_length=60)):
    datos = await _ejecutar(svc.exportar_xlsx, q, estado, version, firmware, lote)
    nombre = f"SpeedLocker_placas_{datetime.now():%Y%m%d}.xlsx"
    return Response(content=datos, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"', "Cache-Control": "no-store"})


@router.put("/pcb/{pcb_id}/firmware", summary="Asignar o quitar firmware")
async def firmware(pcb_id: int, body: FirmwareSl, request: Request):
    return {"pcb": await _ejecutar(svc.poner_firmware, pcb_id, body.firmware, _email(request))}


@router.patch("/pcb/{pcb_id}", summary="Editar versión, serie, lote, estado o nota")
async def editar(pcb_id: int, body: EdicionSl, request: Request):
    return {"pcb": await _ejecutar(svc.editar, pcb_id, body.model_dump(exclude_none=True), _email(request))}


@router.delete("/pcb/{pcb_id}", summary="Eliminar una placa")
async def eliminar(pcb_id: int, request: Request):
    return await _ejecutar(svc.eliminar, pcb_id, _email(request))


@router.get("/resumen", summary="Conteos por estado, versión, firmware y lote")
async def resumen():
    return await _ejecutar(svc.resumen)
