"""Parejas Caiquén 212 (B-Electronics) + tarjeta ECUMATICS (v1.4.124).
El número de serie del Caiquén (5 dígitos) se captura a mano; la tarjeta es una placa de `caiquen_pcb`."""
import re
import sqlite3
from typing import Any, Dict, Optional

from app.database import db
from app.services import caiquen as cq

_SERIE = re.compile(r"^\d{5}$", re.A)
MSG_SERIE = "El número de serie del Caiquén debe tener 5 dígitos."


def asegurar() -> None:
    cq._asegurar()   # crea también caiquen_parejas


def validar_serie(valor: Any) -> str:
    s = re.sub(r"\s+", "", str(valor or ""))
    if not _SERIE.match(s):
        raise cq.Invalida(MSG_SERIE)
    return s


def _pcb(fila: Dict[str, Any]) -> Dict[str, Any]:
    f = cq._con_etiqueta(dict(fila))
    return {"id": f["id"], "nombre": f["nombre"], "etiqueta": f["etiqueta"]}


def _formatear(r: sqlite3.Row) -> Dict[str, Any]:
    return {"id": r["id"], "serie": r["serie"],
            "pcb": _pcb({"id": r["pcb_id"], "nombre": r["nombre"], "codigo_qr": r["codigo_qr"]}),
            "creado_en": r["creado_en"], "creado_por": r["creado_por"], "impresa_en": r["impresa_en"]}


_SEL = ("SELECT p.id, p.pcb_id, p.serie, p.creado_en, p.creado_por, p.impresa_en, b.nombre, b.codigo_qr "
        "FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id")


def listar() -> Dict[str, Any]:
    asegurar()
    with db.get_db() as c:
        parejas = [_formatear(r) for r in c.execute(f"{_SEL} ORDER BY p.id DESC")]
        sueltas = [_pcb(dict(r)) for r in c.execute(
            "SELECT * FROM caiquen_pcb WHERE id NOT IN (SELECT pcb_id FROM caiquen_parejas) "
            "ORDER BY CAST(version AS REAL), CAST(serie AS INTEGER), id")]
    return {"parejas": parejas, "sin_pareja": sueltas}


def obtener(pareja_id: int) -> Dict[str, Any]:
    asegurar()
    with db.get_db() as c:
        r = c.execute(f"{_SEL} WHERE p.id = ?", (pareja_id,)).fetchone()
    if not r:
        raise cq.NoEncontrada(f"Pareja Caiquén con ID {pareja_id} no encontrada.")
    return _formatear(r)


def _resolver_pcb(c: sqlite3.Connection, ref: Any) -> Dict[str, Any]:
    if isinstance(ref, str) and re.fullmatch(r"#\d{1,9}", ref.strip()):   # «#42» = id (lista de tarjetas)
        ref = int(ref.strip()[1:])
    if isinstance(ref, int) and not isinstance(ref, bool):
        r = None if not 0 < ref < 2 ** 63 else c.execute("SELECT * FROM caiquen_pcb WHERE id = ?", (ref,)).fetchone()
    else:
        nombre = cq._nombre_de_codigo(str(ref or ""))
        r = c.execute("SELECT * FROM caiquen_pcb WHERE nombre = ?", (nombre,)).fetchone() if nombre else None
    if not r:
        raise cq.NoEncontrada(f"La tarjeta '{str(ref)[:40]}' no está registrada en Caiquén.")
    return dict(r)


def emparejar(ref: Any, serie: Any, operador: Optional[str] = None) -> Dict[str, Any]:
    s = validar_serie(serie)
    asegurar()
    with db.transaction() as c:
        pcb = _resolver_pcb(c, ref)
        e = cq._con_etiqueta(dict(pcb))["etiqueta"]
        x = c.execute("SELECT serie FROM caiquen_parejas WHERE pcb_id = ?", (pcb["id"],)).fetchone()
        if x:
            raise cq.Duplicada(f"La tarjeta {e} ya está emparejada con el Caiquén {x['serie']}.")
        x = c.execute("SELECT b.nombre, b.codigo_qr, b.id FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id "
                      "WHERE p.serie = ?", (s,)).fetchone()
        if x:
            raise cq.Duplicada(f"El Caiquén {s} ya está emparejado con la tarjeta {_pcb(dict(x))['etiqueta']}.")
        cur = c.execute("INSERT INTO caiquen_parejas(pcb_id, serie, creado_por) VALUES (?,?,?)", (pcb["id"], s, operador))
        cq._evento(c, pcb["id"], pcb["nombre"], "emparejada", f"Caiquén 212 SN {s} ↔ {e}", operador)
        pid = cur.lastrowid
    return obtener(pid)


def deshacer(pareja_id: int, operador: Optional[str] = None) -> Dict[str, Any]:
    p = obtener(pareja_id)
    with db.transaction() as c:
        c.execute("DELETE FROM caiquen_parejas WHERE id = ?", (pareja_id,))
        cq._evento(c, p["pcb"]["id"], p["pcb"]["nombre"], "desemparejada", f"Caiquén 212 SN {p['serie']} ↔ {p['pcb']['etiqueta']}", operador)
    return {"ok": True}


def marcar_impresa(pareja_id: int) -> None:
    with db.transaction() as c:
        c.execute("UPDATE caiquen_parejas SET impresa_en = datetime('now','localtime') WHERE id = ?", (pareja_id,))
