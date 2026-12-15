"""Módulo Caiquén (v1.4.37). Clon del módulo SpeedLocker (app/services/speedlocker.py) con tablas propias
`caiquen_pcb` y `caiquen_eventos` (se crean solas, migración idempotente). Misma forma de datos y operaciones.
No escribe en `escaneos`, ni en el inventario TQT, ni usa log_evento. El QR se interpreta con `models.parse_caiquen`
(QR real 'ECUMATICS_V11_0001' → nombre interno 'CQ-V11-0001'; también acepta el formato anterior 'CQ-0001'; el mismo parse hace que Escáner TQT, TPMS, AntiJammer y SpeedLocker las rechacen).
"""
import re
import sqlite3
from typing import Any, Dict, Iterable, List, Optional, Tuple

from app.database import db
from app.database.inventario import normalizar_serie
from app.database.models import VERSION_CAIQUEN, parse_antijammer, parse_caiquen, parse_sigfox, parse_speedlocker, parse_tarjeta_code, parse_tpms

ESTADOS = ("RECIBIDA", "PROGRAMADA", "FALLA", "BAJA")
ACCIONES_MASA = ("firmware", "version", "lote", "estado", "eliminar")
SIN_FIRMWARE = "__sin"
_AHORA = "datetime('now','localtime')"
_SOLO_SERIE = re.compile(r"^\d{1,4}$", re.A)
_VERSION = re.compile(r"^(\d{1,2})(?:\.(\d))?$", re.A)
_ECUMATICS = re.compile(r"^ECUMATICS[\s_\-]", re.I)


# ============================================================================
# Errores de negocio (el router los traduce a 404 / 409 / 422)
# ============================================================================
class CaiquenError(Exception):
    pass


class NoEncontrada(CaiquenError):
    pass


class Duplicada(CaiquenError):
    pass


class Invalida(CaiquenError):
    pass


# ============================================================================
# Esquema
# ============================================================================
_COLUMNAS_NUEVAS = {   # ALTER TABLE ADD COLUMN solo admite valores por omisión constantes
    "firmware": "TEXT",
    "estado": "TEXT NOT NULL DEFAULT 'RECIBIDA'",
    "nota": "TEXT NOT NULL DEFAULT ''",
    "programada_en": "TEXT",
    "actualizado_en": "TEXT",
}


def _asegurar() -> None:
    """Crea o migra las tablas (idempotente; mismo esquema que tpms_pcb)."""
    with db.transaction() as c:   # BEGIN IMMEDIATE (fix v1.4.29 de TPMS): espera su turno, sin "database is locked"
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS caiquen_pcb(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              nombre TEXT NOT NULL UNIQUE,          -- 'CQ-V1-0001'
              version TEXT NOT NULL,
              serie TEXT NOT NULL,
              codigo_qr TEXT NOT NULL DEFAULT '',   -- texto leído tal cual
              lote TEXT NOT NULL DEFAULT '',
              operador TEXT,
              recibida_en TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            )
            """
        )
        existentes = {r[1] for r in c.execute("PRAGMA table_info(caiquen_pcb)")}
        for col, tipo in _COLUMNAS_NUEVAS.items():
            if col not in existentes:
                c.execute(f"ALTER TABLE caiquen_pcb ADD COLUMN {col} {tipo}")
        c.execute("UPDATE caiquen_pcb SET actualizado_en = recibida_en WHERE actualizado_en IS NULL")
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS caiquen_eventos(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              pcb_id INTEGER,
              nombre TEXT NOT NULL DEFAULT '',
              accion TEXT NOT NULL,
              detalle TEXT NOT NULL DEFAULT '',
              operador TEXT,
              creado_en TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS caiquen_parejas(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              pcb_id INTEGER NOT NULL UNIQUE REFERENCES caiquen_pcb(id),
              serie TEXT NOT NULL UNIQUE,
              creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
              creado_por TEXT,
              impresa_en TEXT
            )
            """
        )
        for sql in ("CREATE INDEX IF NOT EXISTS ix_caiquen_pcb_lote ON caiquen_pcb(lote)",
                    "CREATE INDEX IF NOT EXISTS ix_caiquen_pcb_estado ON caiquen_pcb(estado)",
                    "CREATE INDEX IF NOT EXISTS ix_caiquen_pcb_version ON caiquen_pcb(version)",
                    "CREATE INDEX IF NOT EXISTS ix_caiquen_pcb_firmware ON caiquen_pcb(firmware)",
                    "CREATE INDEX IF NOT EXISTS ix_caiquen_eventos_pcb ON caiquen_eventos(pcb_id, id)",
                    "CREATE INDEX IF NOT EXISTS ix_caiquen_eventos_nombre ON caiquen_eventos(nombre)",
                    "CREATE INDEX IF NOT EXISTS ix_caiquen_eventos_accion ON caiquen_eventos(accion)"):
            c.execute(sql)


# ============================================================================
# Utilidades
# ============================================================================
def normalizar_version(valor: Optional[str]) -> str:
    """'V1' / '1' / '1.0' -> '1'; '1.1' / 'v1_1' -> '1.1' (mismo criterio que parse_caiquen)."""
    s = str(valor or "").strip().upper().replace("_", ".")
    if s.startswith("V"):
        s = s[1:]
    m = _VERSION.fullmatch(s)
    if not m or int(m.group(1)) == 0:
        raise Invalida(f"Versión inválida: '{valor}'. Usa un número como 1 o 1.1.")
    menor = m.group(2)
    return f"{int(m.group(1))}.{menor}" if menor and menor != "0" else str(int(m.group(1)))


def _serie(valor: Optional[str]) -> str:
    try:
        return normalizar_serie(valor)
    except ValueError as e:
        raise Invalida(str(e))


def nombre_canonico(version: str, serie: str) -> str:
    return f"CQ-V{version}-{serie}"


# v1.4.129: el nombre interno CQ-V11-0004 no se muestra nunca; lo visible es el QR ECUMATICS_V11_0004.
# La versión se conserva tal cual (V11 = versión 11; V1.1 = 1.1) para que parse_caiquen la lea de vuelta igual.
_CQ_TXT = re.compile(r"\bCQ-V(\d+(?:\.\d+)?)-(\d{1,9})\b")


def ecumatics(nombre: Optional[str]) -> str:
    """CQ-V11-0004 → ECUMATICS_V11_0004; CQ-V1.1-0002 → ECUMATICS_V1.1_0002. Otro texto se devuelve igual."""
    m = _CQ_TXT.fullmatch((nombre or "").strip())
    return f"ECUMATICS_V{m.group(1)}_{m.group(2)}" if m else (nombre or "")


def ecu_txt(texto: Optional[str]) -> str:
    """Reemplaza cualquier CQ-V…-… dentro de un mensaje o detalle por su nombre ECUMATICS."""
    return _CQ_TXT.sub(lambda m: ecumatics(m.group(0)), texto or "")


def _texto(valor: Optional[str], largo: int) -> str:
    return (valor or "").strip()[:largo]


def _estado(valor: Optional[str]) -> str:
    e = str(valor or "").strip().upper()
    if e not in ESTADOS:
        raise Invalida(f"Estado inválido: '{valor}'. Usa {', '.join(ESTADOS)}.")
    return e


def _evento(c: sqlite3.Connection, pcb_id: Optional[int], nombre: str, accion: str, detalle: str,
            operador: Optional[str]) -> None:
    c.execute("INSERT INTO caiquen_eventos(pcb_id, nombre, accion, detalle, operador) VALUES (?,?,?,?,?)",
              (pcb_id, nombre, accion, detalle[:300], operador))


def _fila(c: sqlite3.Connection, pcb_id: int) -> Dict[str, Any]:
    r = c.execute("SELECT * FROM caiquen_pcb WHERE id = ?", (pcb_id,)).fetchone()
    if not r:
        raise NoEncontrada(f"ECUMATICS con ID {pcb_id} no encontrada.")
    return _con_etiqueta(dict(r))


def _nombre_ocupado(c: sqlite3.Connection, nombre: str, excluir: Iterable[int] = ()) -> bool:
    excl = list(excluir)
    sql = "SELECT 1 FROM caiquen_pcb WHERE nombre = ?"
    if excl:
        sql += f" AND id NOT IN ({','.join('?' * len(excl))})"
    return c.execute(sql, (nombre, *excl)).fetchone() is not None


def _aplicar_firmware(c: sqlite3.Connection, fila: Dict[str, Any], firmware: Optional[str]) -> None:
    """Con firmware y RECIBIDA => PROGRAMADA; sin firmware y PROGRAMADA => RECIBIDA."""
    estado = fila["estado"]
    if firmware:
        if estado == "RECIBIDA":
            c.execute(f"UPDATE caiquen_pcb SET firmware = ?, estado = 'PROGRAMADA', programada_en = {_AHORA}, "
                      f"actualizado_en = {_AHORA} WHERE id = ?", (firmware, fila["id"]))
            return
        c.execute(f"UPDATE caiquen_pcb SET firmware = ?, programada_en = COALESCE(programada_en, {_AHORA}), "
                  f"actualizado_en = {_AHORA} WHERE id = ?", (firmware, fila["id"]))
        return
    if estado == "PROGRAMADA":
        c.execute(f"UPDATE caiquen_pcb SET firmware = NULL, estado = 'RECIBIDA', programada_en = NULL, "
                  f"actualizado_en = {_AHORA} WHERE id = ?", (fila["id"],))
    else:
        c.execute(f"UPDATE caiquen_pcb SET firmware = NULL, actualizado_en = {_AHORA} WHERE id = ?", (fila["id"],))


# ============================================================================
# Operaciones
# ============================================================================
MAX_LINEAS_TARJETAS = 1000
MAX_LINEA = 120
MAX_TEXTO_LOTE = 150000
_AJENOS = (
    (parse_sigfox, "es una placa Skudo Sigfox: regístrala en el módulo Skudo Sigfox."),
    (parse_speedlocker, "es una placa SpeedLocker: regístrala en el módulo SpeedLocker."),
    (parse_antijammer, "es una placa Skudo AntiJammer: regístrala en el módulo Skudo AntiJammer."),
    (parse_tpms, "es una placa TPMS: regístrala en el módulo TPMS."),
    (parse_tarjeta_code, "es una placa de Escáner TQT."),
)


def _parse_linea(codigo: str, version: Optional[str] = None) -> Optional[Dict[str, str]]:
    """QR completo (su versión manda) o serie de 1 a 4 dígitos con `version`. Sin versión no se adivina."""
    p = parse_caiquen(codigo)
    if p:
        return p
    raw = (codigo or "").strip()
    if version and _SOLO_SERIE.fullmatch(raw) and int(raw):
        v, s = normalizar_version(version), raw.zfill(4)
        return {"version": v, "serie": s, "nombre": nombre_canonico(v, s)}
    return None


def _motivo_invalido(codigo: str, version: Optional[str] = None) -> str:
    """Mensaje para un código que no es de Caiquén (otro módulo o formato no reconocido)."""
    raw = (codigo or "").strip()
    for parser, texto in _AJENOS:
        r = parser(codigo)
        if r:
            return f"{r['nombre']} {texto}"
    if _SOLO_SERIE.fullmatch(raw) and not version:
        return f"'{raw[:40]}' es solo la serie: indica la versión (p. ej. V11) o escribe el QR completo."
    return f"'{(codigo or '')[:40]}' no es un QR de ECUMATICS (ej. ECUMATICS_V11_0001)."


def _alta(c: sqlite3.Connection, p: Dict[str, str], codigo: str, lote: str, operador: Optional[str], detalle: str) -> Dict[str, Any]:
    """Inserta la placa y su evento RECIBIDA con la conexión abierta (lo usan el escaneo y el lote)."""
    cur = c.execute("INSERT INTO caiquen_pcb(nombre, version, serie, codigo_qr, lote, operador) VALUES (?,?,?,?,?,?)",
                    (p["nombre"], p["version"], p["serie"], (codigo or "").strip()[:120], _texto(lote, 60), operador))
    _evento(c, cur.lastrowid, p["nombre"], "RECIBIDA", detalle, operador)
    return _fila(c, cur.lastrowid)


def escanear(codigo: str, lote: str = "", operador: Optional[str] = None, version: Optional[str] = None) -> Dict[str, Any]:
    """Alta idempotente: AGREGADA | REPETIDA | INVALIDA (nunca lanza por negocio)."""
    p = _parse_linea(codigo, version)
    if not p:
        return {"resultado": "INVALIDA", "mensaje": _motivo_invalido(codigo, version), "pcb": None}
    _asegurar()
    with db.transaction() as c:
        fila = c.execute("SELECT * FROM caiquen_pcb WHERE nombre = ?", (p["nombre"],)).fetchone()
        if fila:
            return {"resultado": "REPETIDA", "mensaje": f"{ecumatics(p['nombre'])} ya estaba registrada.", "pcb": _con_etiqueta(dict(fila))}
        fila = _alta(c, p, codigo, lote, operador, "Alta por QR")
    return {"resultado": "AGREGADA", "mensaje": f"{ecumatics(p['nombre'])} registrada.", "pcb": fila}


def lineas_de_texto(texto: Optional[str], maximo: int) -> List[Tuple[int, str]]:
    """Líneas no vacías y sin «#» (con su número de línea original). Acepta CRLF, BOM y saltos sueltos."""
    t = (texto or "").replace("\ufeff", "")
    if len(t) > MAX_TEXTO_LOTE:
        raise Invalida(f"El texto pasa de {MAX_TEXTO_LOTE} caracteres. Pega menos líneas.")
    out = [(n, raw.strip()) for n, raw in enumerate(t.splitlines(), start=1)]
    out = [(n, s) for n, s in out if s and not s.startswith("#")]
    if len(out) > maximo:
        raise Invalida(f"Máximo {maximo} líneas por lote; pegaste {len(out)}.")
    return out


def lote_tarjetas(texto: Optional[str], version: Optional[str] = None, lote: str = "", confirmar: bool = False,
                  operador: Optional[str] = None) -> Dict[str, Any]:
    """Tarjetas ECUMATICS en lote. confirmar=false: vista previa sin escribir. true: registra las NUEVA en una transacción."""
    lineas = lineas_de_texto(texto, MAX_LINEAS_TARJETAS)
    if not lineas:
        raise Invalida("Pega al menos una línea.")
    _asegurar()
    clave = {"NUEVA": "nuevas", "REPETIDA": "repetidas", "DUPLICADA_EN_LOTE": "duplicadas_en_lote",
             "INVALIDA": "invalidas", "AGREGADA": "agregadas"}
    res = {"lineas": len(lineas), **{v: 0 for v in clave.values()}}
    items: List[Dict[str, Any]] = []
    vistos: set = set()
    ctx = db.transaction() if confirmar else db.get_db()
    with ctx as c:
        for n, s in lineas:
            it = {"linea": n, "texto": ecu_txt(s), "etiqueta": "", "resultado": "", "mensaje": "", "pcb_id": None}
            p = None if len(s) > MAX_LINEA else _parse_linea(s, version)
            if len(s) > MAX_LINEA:
                it.update(resultado="INVALIDA", mensaje=f"Línea de más de {MAX_LINEA} caracteres.")
            elif not p:
                it.update(resultado="INVALIDA", mensaje=ecu_txt(_motivo_invalido(s, version)))
            else:
                it["etiqueta"] = ecumatics(p["nombre"])
                if p["nombre"] in vistos:
                    it.update(resultado="DUPLICADA_EN_LOTE", mensaje=f"{it['etiqueta']} aparece antes en este lote.")
                else:
                    vistos.add(p["nombre"])
                    fila = c.execute("SELECT id FROM caiquen_pcb WHERE nombre = ?", (p["nombre"],)).fetchone()
                    if fila:
                        it.update(resultado="REPETIDA", mensaje=f"{it['etiqueta']} ya estaba registrada.", pcb_id=fila["id"])
                    elif confirmar:
                        f = _alta(c, p, s if parse_caiquen(s) else "", lote, operador, "Alta por lote")
                        it.update(resultado="AGREGADA", mensaje=f"{it['etiqueta']} registrada.", pcb_id=f["id"])
                    else:
                        it.update(resultado="NUEVA", mensaje=f"{it['etiqueta']} se registrará.")
            res[clave[it["resultado"]]] += 1
            items.append(it)
    return {"confirmado": confirmar, "resumen": res, "items": items}


def alta_manual(version: str, serie: str, lote: str = "", operador: Optional[str] = None) -> Dict[str, Any]:
    v, s = normalizar_version(version), _serie(serie)
    nombre = nombre_canonico(v, s)
    _asegurar()
    with db.transaction() as c:
        if _nombre_ocupado(c, nombre):
            raise Duplicada(f"{nombre} ya está registrada.")
        cur = c.execute("INSERT INTO caiquen_pcb(nombre, version, serie, codigo_qr, lote, operador) VALUES (?,?,?,'',?,?)",
                        (nombre, v, s, _texto(lote, 60), operador))
        _evento(c, cur.lastrowid, nombre, "RECIBIDA", "Alta manual", operador)
        return _fila(c, cur.lastrowid)


def _con_etiqueta(fila: Dict[str, Any]) -> Dict[str, Any]:
    """Añade `etiqueta`: el QR ECUMATICS tal como se leyó (ECUMATICS_V11_0001) si todavía corresponde a la
    placa; si no (alta manual, QR CQ/CAIQUEN antiguo o versión/serie editadas después), el ECUMATICS derivado del
    nombre interno (v1.4.129: nunca CQ)."""
    qr = (fila.get("codigo_qr") or "").strip()
    p = parse_caiquen(qr) if _ECUMATICS.match(qr) else None
    fila["etiqueta"] = qr if p and p["nombre"] == fila["nombre"] else ecumatics(fila["nombre"])
    return fila


def listar(lote: Optional[str] = None, limit: int = 500, q: Optional[str] = None, estado: Optional[str] = None,
           version: Optional[str] = None, firmware: Optional[str] = None) -> Dict[str, Any]:
    _asegurar()
    where: List[str] = []
    args: List[Any] = []
    if lote is not None:
        where.append("lote = ?"); args.append(lote)
    if estado:
        where.append("estado = ?"); args.append(_estado(estado))
    if version:
        where.append("version = ?"); args.append(normalizar_version(version))
    if firmware == SIN_FIRMWARE:
        where.append("(firmware IS NULL OR firmware = '')")
    elif firmware:
        where.append("firmware = ?"); args.append(firmware)
    if q and q.strip():
        patron = f"%{q.strip()}%"
        where.append("(nombre LIKE ? OR codigo_qr LIKE ? OR serie LIKE ? OR IFNULL(firmware,'') LIKE ? OR nota LIKE ?)")
        args += [patron] * 5
    filtro = (" WHERE " + " AND ".join(where)) if where else ""
    with db.get_db() as c:
        # El ID refleja cuándo se capturó el QR, no su número de placa. Ordenar
        # por la serie numérica mantiene 1, 2, …, 20 tanto en la lista completa
        # como en cualquier combinación de filtros.
        # v1.4.136: cada placa trae su Caiquén 212 (serie y firmware) si ya está emparejada.
        from app.services import caiquen_parejas   # import tardío: caiquen_parejas importa este módulo
        caiquen_parejas.asegurar()   # columna fw de la tabla de parejas
        base = ("SELECT * FROM (SELECT b.*, (SELECT p.serie FROM caiquen_parejas p WHERE p.pcb_id = b.id) AS serie_212, "
                "(SELECT p.fw FROM caiquen_parejas p WHERE p.pcb_id = b.id) AS fw_212 FROM caiquen_pcb b)")
        items = [_con_etiqueta(dict(r)) for r in c.execute(
            f"{base}{filtro} ORDER BY CAST(version AS REAL), CAST(serie AS INTEGER), id LIMIT ?",
            (*args, limit))]
        total = c.execute(f"SELECT COUNT(*) FROM caiquen_pcb{filtro}", args).fetchone()[0]
    return {"items": items, "total": total}


def _nombre_de_codigo(codigo: str, version: Optional[str] = None) -> Optional[str]:
    """Búsqueda: serie sola → con `version` (si se da) o V1 (VERSION_CAIQUEN, compatibilidad)."""
    raw = (codigo or "").strip()
    if _SOLO_SERIE.fullmatch(raw):
        v = normalizar_version(version) if version else VERSION_CAIQUEN
        return nombre_canonico(v, raw.zfill(4)) if int(raw) else None
    p = parse_caiquen(raw)
    return p["nombre"] if p else None


def por_codigo(codigo: str, version: Optional[str] = None) -> Dict[str, Any]:
    """QR, 'CQ-V1-0001' o solo la serie ('1' => V1, VERSION_CAIQUEN) -> {pcb, eventos}."""
    nombre = _nombre_de_codigo(codigo, version)
    if not nombre:
        raise NoEncontrada(f"'{(codigo or '')[:40]}' no corresponde a una ECUMATICS.")
    _asegurar()
    with db.get_db() as c:
        r = c.execute("SELECT * FROM caiquen_pcb WHERE nombre = ?", (nombre,)).fetchone()
        if not r:
            raise NoEncontrada(f"{ecumatics(nombre)} no está registrada.")
        eventos = [_evento_visible(dict(e)) for e in c.execute(
            "SELECT id, accion, detalle, operador, creado_en FROM caiquen_eventos WHERE pcb_id = ? ORDER BY id DESC", (r["id"],))]
    return {"pcb": _con_etiqueta(dict(r)), "eventos": eventos}


def _evento_visible(e: Dict[str, Any]) -> Dict[str, Any]:
    """v1.4.129: `etiqueta` ECUMATICS del evento (la columna nombre guarda el CQ interno) y detalle sin CQ."""
    if "nombre" in e:
        e["etiqueta"] = ecumatics(e["nombre"])
    e["detalle"] = ecu_txt(e.get("detalle"))
    return e


def poner_firmware(pcb_id: int, firmware: Optional[str], operador: Optional[str] = None) -> Dict[str, Any]:
    fw = _texto(firmware, 60) or None
    _asegurar()
    with db.transaction() as c:
        fila = _fila(c, pcb_id)
        _aplicar_firmware(c, fila, fw)
        if fw:
            _evento(c, pcb_id, fila["nombre"], "PROGRAMADA", f"Firmware {fw}", operador)
        else:
            _evento(c, pcb_id, fila["nombre"], "EDITADA", "Firmware quitado", operador)
        return _fila(c, pcb_id)


def editar(pcb_id: int, cambios: Dict[str, Any], operador: Optional[str] = None) -> Dict[str, Any]:
    """Cambia version/serie/lote/estado/nota (las claves ausentes o None no se tocan)."""
    _asegurar()
    with db.transaction() as c:
        fila = _fila(c, pcb_id)
        nuevo: Dict[str, Any] = {}
        if cambios.get("version") is not None:
            nuevo["version"] = normalizar_version(cambios["version"])
        if cambios.get("serie") is not None:
            nuevo["serie"] = _serie(cambios["serie"])
        if cambios.get("lote") is not None:
            nuevo["lote"] = _texto(cambios["lote"], 60)
        if cambios.get("estado") is not None:
            nuevo["estado"] = _estado(cambios["estado"])
        if cambios.get("nota") is not None:
            nuevo["nota"] = _texto(cambios["nota"], 500)
        nuevo = {k: v for k, v in nuevo.items() if v != fila[k]}
        if not nuevo:
            return fila
        if "version" in nuevo or "serie" in nuevo:
            nombre = nombre_canonico(nuevo.get("version", fila["version"]), nuevo.get("serie", fila["serie"]))
            if _nombre_ocupado(c, nombre, [pcb_id]):
                raise Duplicada(f"{nombre} ya está registrada.")
            nuevo["nombre"] = nombre
        sets = ", ".join(f"{k} = ?" for k in nuevo)
        extra = ", programada_en = COALESCE(programada_en, " + _AHORA + ")" if nuevo.get("estado") == "PROGRAMADA" else ""
        try:
            c.execute(f"UPDATE caiquen_pcb SET {sets}{extra}, actualizado_en = {_AHORA} WHERE id = ?", (*nuevo.values(), pcb_id))
        except sqlite3.IntegrityError:
            raise Duplicada(f"{nuevo.get('nombre', fila['nombre'])} ya está registrada.")
        detalle = "; ".join(f"{k}: {fila[k]!s} -> {v}" for k, v in nuevo.items() if k != "nombre")
        _evento(c, pcb_id, nuevo.get("nombre", fila["nombre"]), "EDITADA", detalle, operador)
        return _fila(c, pcb_id)


def _sin_pareja(c: sqlite3.Connection, ids: List[int]) -> None:
    """v1.4.124: una placa emparejada con un Caiquén 212 no se borra (FK de caiquen_parejas); antes daba 500."""
    x = c.execute(f"SELECT b.nombre, p.serie FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id "
                  f"WHERE p.pcb_id IN ({','.join('?' * len(ids))}) LIMIT 1", ids).fetchone()
    if x:
        raise Duplicada(f"La ECUMATICS {ecumatics(x['nombre'])} está emparejada con el Caiquén {x['serie']}; deshaz la pareja antes de eliminarla.")


def eliminar(pcb_id: int, operador: Optional[str] = None) -> Dict[str, Any]:
    _asegurar()
    with db.transaction() as c:
        fila = _fila(c, pcb_id)
        _sin_pareja(c, [pcb_id])
        c.execute("DELETE FROM caiquen_pcb WHERE id = ?", (pcb_id,))
        _evento(c, pcb_id, fila["nombre"], "ELIMINADA", "ECUMATICS eliminada", operador)
    return {"ok": True}


def masa(ids: List[int], accion: str, valor: Optional[str] = None, operador: Optional[str] = None) -> Dict[str, Any]:
    """Aplica una acción a varias placas: todo o nada (si una falla, no cambia ninguna)."""
    if accion not in ACCIONES_MASA:
        raise Invalida(f"Acción inválida: '{accion}'. Usa {', '.join(ACCIONES_MASA)}.")
    ids = list(dict.fromkeys(int(i) for i in ids))
    if not ids:
        raise Invalida("Selecciona al menos una ECUMATICS.")
    if accion == "version":
        valor = normalizar_version(valor)
    elif accion == "estado":
        valor = _estado(valor)
    elif accion == "firmware":
        valor = _texto(valor, 60) or None
    elif accion == "lote":
        valor = _texto(valor, 60)
    _asegurar()
    with db.transaction() as c:
        filas = [dict(r) for r in c.execute(f"SELECT * FROM caiquen_pcb WHERE id IN ({','.join('?' * len(ids))})", ids)]
        faltan = sorted(set(ids) - {f["id"] for f in filas})
        if faltan:
            raise NoEncontrada(f"ECUMATICS no encontradas: {', '.join(map(str, faltan[:20]))}.")
        if accion == "version":
            nombres = [nombre_canonico(valor, f["serie"]) for f in filas]
            repetidos = {n for n in nombres if nombres.count(n) > 1}
            ocupados = [n for n in nombres if _nombre_ocupado(c, n, ids)]
            if repetidos or ocupados:
                raise Duplicada(f"Nombre duplicado: {sorted(repetidos | set(ocupados))[0]}.")
        if accion == "eliminar":
            _sin_pareja(c, ids)
        try:
            for f in filas:
                if accion == "firmware":
                    _aplicar_firmware(c, f, valor)
                elif accion == "version":
                    c.execute(f"UPDATE caiquen_pcb SET version = ?, nombre = ?, actualizado_en = {_AHORA} WHERE id = ?",
                              (valor, nombre_canonico(valor, f["serie"]), f["id"]))
                elif accion == "lote":
                    c.execute(f"UPDATE caiquen_pcb SET lote = ?, actualizado_en = {_AHORA} WHERE id = ?", (valor, f["id"]))
                elif accion == "estado":
                    extra = f", programada_en = COALESCE(programada_en, {_AHORA})" if valor == "PROGRAMADA" else ""
                    c.execute(f"UPDATE caiquen_pcb SET estado = ?{extra}, actualizado_en = {_AHORA} WHERE id = ?", (valor, f["id"]))
                else:
                    c.execute("DELETE FROM caiquen_pcb WHERE id = ?", (f["id"],))
                nombre = nombre_canonico(valor, f["serie"]) if accion == "version" else f["nombre"]
                detalle = "eliminada" if accion == "eliminar" else f"{accion}: {'' if valor is None else valor}"
                _evento(c, f["id"], nombre, "MASA", detalle, operador)
        except sqlite3.IntegrityError as e:
            raise Duplicada(f"Nombre duplicado: {e}")
    return {"afectadas": len(filas)}


def resumen() -> Dict[str, Any]:
    _asegurar()
    from app.services import caiquen_parejas   # import tardío: caiquen_parejas importa este módulo
    caiquen_parejas.asegurar()
    with db.get_db() as c:
        total = c.execute("SELECT COUNT(*) FROM caiquen_pcb").fetchone()[0]
        c212_emp = c.execute("SELECT COUNT(*) FROM caiquen_parejas").fetchone()[0]
        c212_sin = c.execute("SELECT COUNT(*) FROM caiquen_212_sueltos").fetchone()[0]
        por_estado = {e: 0 for e in ESTADOS}
        for r in c.execute("SELECT estado, COUNT(*) FROM caiquen_pcb GROUP BY estado"):
            por_estado[r[0]] = r[1]
        versiones = [{"version": r[0], "n": r[1]} for r in
                     c.execute("SELECT version, COUNT(*) FROM caiquen_pcb GROUP BY version ORDER BY version")]
        firmwares = [{"firmware": r[0], "n": r[1]} for r in c.execute(   # firmware None = placas sin firmware (filtro «__sin»)
            "SELECT NULLIF(firmware, ''), COUNT(*) FROM caiquen_pcb GROUP BY NULLIF(firmware, '') ORDER BY firmware IS NULL, firmware")]
        lotes = [{"lote": r[0], "n": r[1]} for r in
                 c.execute("SELECT lote, COUNT(*) FROM caiquen_pcb GROUP BY lote ORDER BY lote")]
        hoy = c.execute("SELECT COUNT(*) FROM caiquen_pcb WHERE date(recibida_en) = date('now','localtime')").fetchone()[0]
        # v1.4.136: pendientes del flujo (alimentan la vista Inicio)
        parejas_sin_imprimir = c.execute("SELECT COUNT(*) FROM caiquen_parejas WHERE impresa_en IS NULL OR impresa_en = ''").fetchone()[0]
        sin_firmware = c.execute("SELECT COUNT(*) FROM caiquen_pcb WHERE estado = 'RECIBIDA' AND (firmware IS NULL OR firmware = '')").fetchone()[0]
        sin_pareja = c.execute("SELECT COUNT(*) FROM caiquen_pcb WHERE id NOT IN (SELECT pcb_id FROM caiquen_parejas) AND estado <> 'BAJA'").fetchone()[0]
        actividad = _actividad(c, 14)
        ultimos = [_evento_visible(dict(r)) for r in c.execute(f"SELECT {_COLS_EVENTO} FROM caiquen_eventos ORDER BY id DESC LIMIT 8")]
    return {"total": total, "por_estado": por_estado, "versiones": versiones, "firmwares": firmwares,
            "lotes": lotes, "hoy": hoy, "actividad": actividad, "ultimos": ultimos,
            "c212": {"total": c212_emp + c212_sin, "emparejados": c212_emp, "sin_tarjeta": c212_sin},
            "parejas_sin_imprimir": parejas_sin_imprimir, "sin_firmware": sin_firmware, "sin_pareja": sin_pareja,
            "sueltos_212": c212_sin}


# ============================================================================
# v1.4.28b: consola (actividad, eventos, lotes, exportar)
# ============================================================================
_COLS_EVENTO = "id, pcb_id, nombre, accion, detalle, operador, creado_en"
_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$", re.A)


def _actividad(c: sqlite3.Connection, dias: int) -> List[Dict[str, Any]]:
    """Recibidas y programadas por día de los últimos `dias` días (incluye días en 0), del más antiguo al de hoy."""
    fechas = [r[0] for r in c.execute(
        "WITH RECURSIVE d(n) AS (SELECT 0 UNION ALL SELECT n + 1 FROM d WHERE n < ?) "
        "SELECT date('now','localtime', '-' || n || ' days') FROM d ORDER BY n DESC", (dias - 1,))]
    desde = fechas[0]
    rec = dict(c.execute("SELECT date(recibida_en), COUNT(*) FROM caiquen_pcb WHERE date(recibida_en) >= ? "
                         "GROUP BY date(recibida_en)", (desde,)).fetchall())
    prog = dict(c.execute("SELECT date(programada_en), COUNT(*) FROM caiquen_pcb WHERE programada_en IS NOT NULL "
                          "AND date(programada_en) >= ? GROUP BY date(programada_en)", (desde,)).fetchall())
    return [{"dia": f, "recibidas": rec.get(f, 0), "programadas": prog.get(f, 0)} for f in fechas]


def _fecha(valor: Optional[str], campo: str) -> Optional[str]:
    if not valor:
        return None
    if not _FECHA.fullmatch(valor.strip()):
        raise Invalida(f"Fecha inválida en «{campo}»: '{valor}'. Usa AAAA-MM-DD.")
    return valor.strip()


def eventos(accion: Optional[str] = None, q: Optional[str] = None, desde: Optional[str] = None,
            hasta: Optional[str] = None, limit: int = 200, offset: int = 0) -> Dict[str, Any]:
    _asegurar()
    where: List[str] = []
    args: List[Any] = []
    if accion:
        where.append("UPPER(accion) = ?"); args.append(accion.strip().upper())
    if q and q.strip():
        patron = f"%{q.strip()}%"
        where.append("(nombre LIKE ? OR detalle LIKE ? OR IFNULL(operador,'') LIKE ?)"); args += [patron] * 3
    d, h = _fecha(desde, "desde"), _fecha(hasta, "hasta")
    if d:
        where.append("date(creado_en) >= ?"); args.append(d)
    if h:
        where.append("date(creado_en) <= ?"); args.append(h)
    filtro = (" WHERE " + " AND ".join(where)) if where else ""
    with db.get_db() as c:
        items = [_evento_visible(dict(r)) for r in c.execute(
            f"SELECT {_COLS_EVENTO} FROM caiquen_eventos{filtro} ORDER BY id DESC LIMIT ? OFFSET ?", (*args, limit, offset))]
        total = c.execute(f"SELECT COUNT(*) FROM caiquen_eventos{filtro}", args).fetchone()[0]
    return {"items": items, "total": total}


def lotes() -> Dict[str, Any]:
    _asegurar()
    with db.get_db() as c:
        items = [dict(r) for r in c.execute(
            "SELECT lote, COUNT(*) AS placas, "
            "SUM(estado = 'RECIBIDA') AS recibidas, SUM(estado = 'PROGRAMADA') AS programadas, "
            "SUM(estado = 'FALLA') AS falla, SUM(estado = 'BAJA') AS baja, "
            "MIN(recibida_en) AS primera, MAX(recibida_en) AS ultima "
            "FROM caiquen_pcb GROUP BY lote ORDER BY MAX(recibida_en) DESC")]
    return {"items": items}


def renombrar_lote(de: str, a: str, operador: Optional[str] = None) -> Dict[str, Any]:
    origen, destino = _texto(de, 60), _texto(a, 60)
    if origen == destino:
        raise Invalida("El nombre nuevo del lote es igual al actual.")
    _asegurar()
    with db.transaction() as c:
        filas = [dict(r) for r in c.execute("SELECT id, nombre FROM caiquen_pcb WHERE lote = ?", (origen,))]
        c.execute(f"UPDATE caiquen_pcb SET lote = ?, actualizado_en = {_AHORA} WHERE lote = ?", (destino, origen))
        for f in filas:
            _evento(c, f["id"], f["nombre"], "EDITADA", f"lote: {origen} -> {destino}", operador)
    return {"afectadas": len(filas)}


COLUMNAS_XLSX = [("Tarjeta ECUMATICS", 22), ("Hardware", 10), ("Serie", 8), ("Firmware", 16), ("Estado", 12), ("Lote", 20),
                 ("Nota", 30), ("Operador", 26), ("Recibida", 20), ("Programada", 20),
                 ("Caiquén 212 (serie)", 18), ("FW Caiquén 212", 16)]   # v1.4.129: pareja Caiquén 212
COLUMNAS_PAREJAS = [("Tarjeta ECUMATICS", 24), ("Serie Caiquén 212", 18), ("Origen de la serie", 20), ("FW Caiquén 212", 16),
                    ("Lote", 20), ("Creada", 20), ("Impresa", 20)]   # v1.4.136
COLUMNAS_MOV = [("Fecha", 20), ("Tarjeta ECUMATICS", 22), ("Acción", 12), ("Detalle", 40), ("Operador", 26)]


def exportar_xlsx(q: Optional[str] = None, estado: Optional[str] = None, version: Optional[str] = None,
                  firmware: Optional[str] = None, lote: Optional[str] = None) -> bytes:
    """Libro con hoja «Placas» (ECUMATICS, mismos filtros que la lista), «Movimientos» (últimos 2000 eventos) y «Parejas» (ECUMATICS + Caiquén 212)."""
    import io
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    placas = listar(lote, 1_000_000, q, estado, version, firmware)["items"]
    movs = eventos(limit=2000)["items"]
    from app.services import caiquen_parejas   # import tardío: caiquen_parejas importa este módulo
    caiquen_parejas.asegurar()
    with db.get_db() as c:
        par = {r["pcb_id"]: (r["serie"], r["fw"] or "") for r in c.execute("SELECT pcb_id, serie, fw FROM caiquen_parejas")}
        filas_par = [[ecumatics(r["nombre"]), r["serie"], "Asignada por TQT" if r["serie_origen"] == "interna" else "De fábrica",
                      r["fw"] or "", r["lote"] or "", r["creada"] or "", r["impresa_en"] or ""]
                     for r in c.execute(
                         "SELECT b.nombre, p.serie, p.serie_origen, p.fw, COALESCE(NULLIF(p.lote,''), b.lote, '') AS lote, "
                         "datetime(p.creado_en,'localtime') AS creada, p.impresa_en "
                         "FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id ORDER BY p.id")]
    def _texto_plano(fila_xl) -> None:   # sin fórmulas: un texto que empieza con = se guarda como texto, tal cual
        for celda in fila_xl:
            if isinstance(celda.value, str) and celda.value[:1] == "=":
                celda.data_type = "s"
    wb = Workbook()
    ws = wb.active
    ws.title = "Placas"
    hojas = [(ws, COLUMNAS_XLSX, [[p["etiqueta"], f"V{p['version']}", p["serie"], p["firmware"] or "", p["estado"], p["lote"],
                                  p["nota"], p["operador"] or "", p["recibida_en"], p["programada_en"] or "",
                                  *par.get(p["id"], ("", ""))] for p in placas]),
             (wb.create_sheet("Movimientos"), COLUMNAS_MOV,
              [[e["creado_en"], e["etiqueta"], e["accion"], e["detalle"], e["operador"] or ""] for e in movs]),
             (wb.create_sheet("Parejas"), COLUMNAS_PAREJAS, filas_par)]
    for hoja, columnas, filas in hojas:
        hoja.append([t for t, _ in columnas])
        for i, (_, ancho) in enumerate(columnas, start=1):
            hoja.cell(row=1, column=i).font = Font(bold=True)
            hoja.column_dimensions[get_column_letter(i)].width = ancho
        for f in filas:
            hoja.append(f)
            _texto_plano(hoja[hoja.max_row])
        hoja.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
