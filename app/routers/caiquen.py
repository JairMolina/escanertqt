"""API del módulo Caiquén (v1.4.37): misma forma que /api/speedlocker (rutas, parámetros y JSON), solo cambia el prefijo
y el nombre de la placa. El consultor solo lee (lo aplica el middleware de roles)."""
from typing import List, Literal, Optional, Union

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.routers.auth import usuario_actual
from app.services import caiquen as svc
from app.services import caiquen_etiqueta as etq
from app.services import caiquen_parejas as parejas_svc
from app.services import dymo_remoto
from app.services.dymo_service import FORMATO_POR_DEFECTO as FORMATO_ETQ

router = APIRouter(prefix="/api/caiquen", tags=["Caiquén"])


class EscaneoSl(BaseModel):
    codigo: str = Field(..., max_length=200)
    lote: str = Field("", max_length=60)
    version: str = Field("", max_length=10, description="Versión para series sueltas (p. ej. 11 = V11)")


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


def _http(e: svc.CaiquenError) -> HTTPException:
    msg = svc.ecu_txt(str(e))   # v1.4.129: los mensajes nunca muestran el nombre interno CQ
    if isinstance(e, svc.NoEncontrada):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=msg)
    if isinstance(e, svc.Duplicada):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)
    return HTTPException(status_code=422, detail=msg)


async def _ejecutar(fn, *args):
    try:
        return await run_in_threadpool(fn, *args)
    except svc.CaiquenError as e:
        raise _http(e)


def _email(request: Request) -> Optional[str]:
    return usuario_actual(request).get("email")


@router.post("/escanear", summary="Registrar una placa Caiquén por su QR (idempotente)")
async def escanear(body: EscaneoSl, request: Request):
    return await run_in_threadpool(svc.escanear, body.codigo, body.lote, _email(request), body.version or None)


# Rutas fijas antes de /pcb/{pcb_id}
@router.post("/pcb/manual", status_code=status.HTTP_201_CREATED, summary="Alta manual por versión y serie")
async def alta_manual(body: AltaManual, request: Request):
    return {"pcb": await _ejecutar(svc.alta_manual, body.version, body.serie, body.lote, _email(request))}


@router.post("/pcb/masa", summary="Acción sobre varias placas (todo o nada)")
async def masa(body: MasaSl, request: Request):
    return await _ejecutar(svc.masa, body.ids, body.accion, body.valor, _email(request))


@router.get("/pcb/por-codigo", summary="Placa por QR, nombre o serie, con su historial")
async def por_codigo(codigo: str = Query(..., min_length=1, max_length=200),
                     version: Optional[str] = Query(None, max_length=10)):
    return await _ejecutar(svc.por_codigo, codigo, version)


@router.get("/pcb", summary="Placas Caiquén registradas (por versión y serie, ascendente)")
async def listar(q: Optional[str] = Query(None, max_length=100), estado: Optional[str] = Query(None, max_length=20),
                 version: Optional[str] = Query(None, max_length=10), firmware: Optional[str] = Query(None, max_length=60),
                 lote: Optional[str] = Query(None, max_length=60), limit: int = Query(500, ge=1, le=5000)):
    return await _ejecutar(svc.listar, lote, limit, q, estado, version, firmware)


@router.get("/eventos", summary="Movimientos Caiquén (filtrados y paginados)")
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
    nombre = f"Caiquen_placas_{datetime.now():%Y%m%d}.xlsx"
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


# ---- v1.4.124: parejas Caiquén 212 (serie de 5 dígitos) + tarjeta ECUMATICS
class LoteSueltosCq(BaseModel):
    """v1.4.136: Caiquén 212 sin tarjeta. Cada elemento es la serie de 5 dígitos, o vacío si no trae serie."""
    series: List[Optional[str]] = Field(..., description="Una entrada por Caiquén: 5 dígitos, o vacío / «-» si no trae serie")
    fw: Optional[str] = Field(None, max_length=60)
    lote: str = Field("", max_length=60)
    confirmar: bool = False


class ParejaCq(BaseModel):
    pcb: Union[int, str] = Field(..., description="QR leído, nombre ECUMATICS_… o id (entero)")
    serie: str = Field("", max_length=40)
    sin_serie: bool = Field(False, description="El Caiquén 212 no trae serie → TQT asigna la siguiente (X00008…)")
    fw: Optional[str] = Field(None, max_length=60, description="v1.4.129: firmware del Caiquén 212 (opcional)")
    imprimir: bool = False
    alta_tarjeta: bool = Field(False, description="v1.4.136: registra la ECUMATICS si no existe (como /parejas/lote)")
    version: Optional[str] = Field(None, max_length=10, description="Versión si la tarjeta se escribe solo con su serie (p. ej. 11)")
    lote: str = Field("", max_length=60)


class FwCq(BaseModel):
    fw: Optional[str] = Field(None, max_length=60, description="Firmware del Caiquén 212; vacío lo quita")


def _imprimir(p: dict, por: Optional[str], copias: int = 1) -> dict:
    """Encola la etiqueta en la DYMO compartida y marca impresa_en. ValueError si la DYMO no está lista."""
    d = etq.datos_de(p)
    t = dymo_remoto.encolar("caiquen", {"serie": d["serie"], "etiqueta": d["etiqueta"]}, copias,
                            f"Caiquén 212 SN {d['serie']} {d['etiqueta']}", por or "")
    parejas_svc.marcar_impresa(p["id"])
    return {"ok": True, "trabajo": t["id"], "mensaje": f"Etiqueta enviada a la DYMO (Caiquén 212 {d['serie']})."}


@router.get("/etiquetas/estado", summary="Estado de la DYMO compartida (en línea / lista)")
async def etiquetas_estado():
    return await run_in_threadpool(dymo_remoto.estado)


@router.get("/parejas", summary="Parejas Caiquén 212 + ECUMATICS (más reciente primero) y tarjetas sin pareja")
async def parejas():
    return await _ejecutar(parejas_svc.listar)


@router.get("/212/inventario", summary="v1.4.137: todos los Caiquén 212 (emparejados y sin tarjeta) para el Inventario")
async def inventario_212():
    return await _ejecutar(parejas_svc.inventario_212)


@router.get("/212/siguiente-serie", summary="v1.4.136: próxima serie asignada por TQT (X00008…), solo lectura: no la reserva")
async def siguiente_serie_212():
    return {"serie": await _ejecutar(parejas_svc.siguiente_serie)}


@router.post("/212/lote", summary="v1.4.136: Caiquén 212 sin tarjeta por rango (confirmar=false revisa, true registra)")
async def lote_212(body: LoteSueltosCq, request: Request):
    return await _ejecutar(parejas_svc.lote_sueltos, body.series, body.fw, body.lote, body.confirmar, _email(request))


@router.delete("/212/sueltos/{suelto_id}", summary="v1.4.136: quitar un Caiquén 212 sin tarjeta registrado por error")
async def quitar_212(suelto_id: int, request: Request):
    return await _ejecutar(parejas_svc.quitar_suelto, suelto_id, _email(request))


@router.post("/parejas", status_code=status.HTTP_201_CREATED, summary="Emparejar una tarjeta ECUMATICS con un Caiquén 212 (serie de 5 dígitos)")
async def emparejar(body: ParejaCq, request: Request):
    try:   # v1.4.136: los errores de validación son 422 (antes 400)
        serie = "" if body.sin_serie else parejas_svc.validar_serie(body.serie)
        parejas_svc.validar_fw(body.fw)
    except svc.Invalida as e:
        raise _http(e)
    p = await _ejecutar(parejas_svc.emparejar, body.pcb, serie, _email(request), body.fw, body.sin_serie,
                        body.alta_tarjeta, body.version, body.lote)
    imp = {"ok": False, "mensaje": "Sin imprimir."}
    if body.imprimir:
        try:
            r = await run_in_threadpool(_imprimir, p, _email(request))
            imp = {"ok": True, "mensaje": r["mensaje"]}
            p["impresa_en"] = (await _ejecutar(parejas_svc.obtener, p["id"]))["impresa_en"]
        except ValueError as e:   # DYMO fuera de línea: la pareja ya quedó guardada
            imp = {"ok": False, "mensaje": str(e)}
    return {**p, "impresion": imp}


@router.put("/parejas/{pareja_id}/fw", summary="v1.4.129: poner, cambiar o quitar el firmware del Caiquén 212")
async def fw_pareja(pareja_id: int, body: FwCq, request: Request):
    return await _ejecutar(parejas_svc.cambiar_fw, pareja_id, body.fw, _email(request))


@router.get("/pcb/{pcb_id}/pareja", summary="v1.4.129: pareja Caiquén 212 de una placa (serie y FW) o null")
async def pareja_de_pcb(pcb_id: int):
    return await _ejecutar(parejas_svc.de_pcb, pcb_id)


@router.delete("/parejas/{pareja_id}", summary="Deshacer una pareja")
async def deshacer_pareja(pareja_id: int, request: Request):
    return await _ejecutar(parejas_svc.deshacer, pareja_id, _email(request))


@router.get("/parejas/{pareja_id}/etiqueta.svg", summary="Vista previa SVG de la etiqueta (1 unidad = 1 mm)")
async def etiqueta_svg(pareja_id: int):
    p = await _ejecutar(parejas_svc.obtener, pareja_id)
    return Response(content=etq.svg(etq.datos_de(p), FORMATO_ETQ), media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


@router.post("/parejas/{pareja_id}/imprimir", summary="Imprime la etiqueta en la DYMO compartida; 503 si no está en línea")
async def imprimir_pareja(pareja_id: int, request: Request):
    p = await _ejecutar(parejas_svc.obtener, pareja_id)
    try:
        return await run_in_threadpool(_imprimir, p, _email(request))
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))


# ---- Recibir por lotes (vista previa + confirmación; idempotente)
class LoteTarjetasSl(BaseModel):
    texto: str = Field(..., min_length=1, max_length=150000, description="Una tarjeta por línea (QR completo o serie)")
    version: Optional[str] = Field(None, max_length=10, description="Versión para series sueltas (p. ej. 11)")
    lote: str = Field("", max_length=60)
    confirmar: bool = False


class LoteParejasSl(BaseModel):
    texto: str = Field(..., min_length=1, max_length=150000, description="«<tarjeta> <serie 5 dígitos | - >» por línea")
    version: Optional[str] = Field(None, max_length=10)
    fw: Optional[str] = Field(None, max_length=60)
    lote: str = Field("", max_length=60)
    alta_tarjeta: bool = True
    vacia_es_sin_serie: bool = False
    imprimir: bool = False
    confirmar: bool = False


class ImprimirLoteSl(BaseModel):
    ids: List[int] = Field(..., min_length=1, max_length=1000)


def _imprimir_varias(ids: List[int], por: Optional[str]) -> dict:
    """Encola las etiquetas una a una; si la DYMO no está lista, lo que queda va a «pendientes» (las parejas siguen guardadas)."""
    enviadas, pendientes, msg = 0, [], ""
    for i, pid in enumerate(ids):
        try:
            _imprimir(parejas_svc.obtener(pid), por)
            enviadas += 1
        except svc.NoEncontrada:
            continue
        except ValueError as e:
            pendientes = list(ids[i:])
            msg = str(e)
            break
    return {"pedida": True, "enviadas": enviadas, "pendientes": pendientes,
            "mensaje": msg or f"{enviadas} etiqueta(s) enviada(s) a la DYMO."}


@router.post("/pcb/lote", summary="Tarjetas ECUMATICS en lote: confirmar=false revisa, true registra")
async def lote_tarjetas(body: LoteTarjetasSl, request: Request):
    return await _ejecutar(svc.lote_tarjetas, body.texto, body.version, body.lote, body.confirmar, _email(request))


@router.post("/parejas/lote", summary="Caiquén 212 + tarjeta en lote: confirmar=false revisa, true empareja")
async def lote_parejas(body: LoteParejasSl, request: Request):
    por = _email(request)
    r = await _ejecutar(parejas_svc.lote_parejas, body.texto, body.version, body.fw, body.lote,
                        body.alta_tarjeta, body.vacia_es_sin_serie, body.confirmar, por)
    ids = r.pop("pareja_ids")
    if body.confirmar and body.imprimir and ids:
        r["impresion"] = await run_in_threadpool(_imprimir_varias, ids, por)
    else:
        r["impresion"] = {"pedida": body.imprimir, "enviadas": 0, "pendientes": [],
                          "mensaje": "Se imprime al confirmar." if body.imprimir else "Sin imprimir."}
    return r


@router.post("/parejas/imprimir", summary="Imprime etiquetas (p. ej. las pendientes) en la DYMO compartida")
async def imprimir_parejas(body: ImprimirLoteSl, request: Request):
    return await run_in_threadpool(_imprimir_varias, body.ids, _email(request))

