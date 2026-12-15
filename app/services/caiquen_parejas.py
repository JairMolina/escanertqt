"""Parejas Caiquén 212 (B-Electronics) + tarjeta ECUMATICS (v1.4.124).
El número de serie del Caiquén (5 dígitos) se captura a mano; la tarjeta es una placa de `caiquen_pcb`.
v1.4.129: firmware del Caiquén 212 (`fw`, opcional, editable y consultable).
Recibir por lotes: `serie_origen` ('fabricante' | 'interna'). Un Caiquén 212 sin serie recibe una serie asignada por TQT
X00001, X00002… (X + 5 dígitos, monótona: no se reutiliza aunque se deshaga la pareja; su rastro queda en eventos SERIE_INTERNA).
v1.4.136 (auditoría): las internas 0000N ya emitidas se conservan y cuentan para el siguiente número; deshacer una pareja devuelve
el Caiquén 212 a «sin tarjeta»; la serie se calcula una vez por transacción.
v1.4.136: un Caiquén 212 puede recibirse SIN tarjeta (`caiquen_212_sueltos`) y emparejarse después a mano.
`lote_parejas` pega varias líneas «tarjeta serie» con vista previa y confirmación en una sola transacción."""
import re
import sqlite3
from typing import Any, Dict, List, Optional

from app.config import settings
from app.database import db
from app.database.models import parse_caiquen
from app.services import caiquen as cq

_SERIE = re.compile(r"^\d{5}$", re.A)
_SERIE_INTERNA = re.compile(r"^X\d{5}$", re.A)
MSG_SERIE = "El número de serie del Caiquén debe tener 5 dígitos."
_FW = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._+\- ]{0,39}$", re.A)
MSG_FW = "El firmware del Caiquén admite hasta 40 letras, números, punto, guion o +."
MAX_LINEAS_PAREJAS = 1000
# «<tarjeta> <serie>»: la serie va al final (5 dígitos, X + 5 dígitos, o - / SIN / S/N si no trae serie)
_LINEA_PAREJA = re.compile(r"^(?P<tarjeta>.+?)[\s,;]+(?P<serie>\d{5}|X\d{5}|-|SIN|S/N)$", re.I | re.A)
_SIN_SERIE = ("-", "SIN", "S/N")
_COLUMNAS_PAREJAS = {   # ADD COLUMN idempotente; constantes para no reescribir la tabla
    "fw": "TEXT",
    "serie_origen": "TEXT NOT NULL DEFAULT 'fabricante'",
    "lote": "TEXT",   # v1.4.136: lote de recepción del Caiquén 212 (se hereda del «sin tarjeta» y vuelve al deshacer)
}
_DDL_SUELTOS = """CREATE TABLE IF NOT EXISTS caiquen_212_sueltos(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    serie TEXT NOT NULL UNIQUE,
    fw TEXT,
    lote TEXT,
    serie_origen TEXT NOT NULL DEFAULT 'fabricante',
    creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
    creado_por TEXT)"""
MAX_SUELTOS = 1000
_NUM = re.compile(r"^\d{5}$", re.A)
_X = re.compile(r"^X(\d{5})$", re.A)
MAX_X = 99999
MSG_AGOTADAS = "Se agotaron las series asignadas por TQT (X00001 a X99999)."
_fw_listo: set = set()   # rutas de BD ya migradas (los tests cambian de BD en el mismo proceso)


def asegurar() -> None:
    cq._asegurar()   # crea también caiquen_parejas
    clave = str(settings.DB_PATH)
    if clave not in _fw_listo:
        with db.transaction() as c:
            existentes = {r[1] for r in c.execute("PRAGMA table_info(caiquen_parejas)")}
            for col, tipo in _COLUMNAS_PAREJAS.items():
                if col not in existentes:
                    c.execute(f"ALTER TABLE caiquen_parejas ADD COLUMN {col} {tipo}")
            c.execute(_DDL_SUELTOS)
        _fw_listo.add(clave)


def validar_fw(valor: Any) -> Optional[str]:
    """Vacío → None (sin firmware). Se guarda tal cual se teclea, sin espacios extremos."""
    s = re.sub(r"\s+", " ", str(valor or "")).strip()
    if not s:
        return None
    if not _FW.match(s):
        raise cq.Invalida(MSG_FW)
    return s


def validar_serie(valor: Any) -> str:
    """5 dígitos (fabricante) o X + 5 dígitos (interna, solo si ya fue emitida: se comprueba al emparejar)."""
    s = re.sub(r"\s+", "", str(valor or "")).upper()
    if not (_SERIE.match(s) or _SERIE_INTERNA.match(s)):
        raise cq.Invalida(MSG_SERIE)
    return s


def _pcb(fila: Dict[str, Any]) -> Dict[str, Any]:
    f = cq._con_etiqueta(dict(fila))
    return {"id": f["id"], "nombre": f["nombre"], "etiqueta": f["etiqueta"]}


def _formatear(r: sqlite3.Row) -> Dict[str, Any]:
    return {"id": r["id"], "serie": r["serie"], "fw": r["fw"], "serie_origen": r["serie_origen"], "lote": r["lote"] or "",
            "pcb": _pcb({"id": r["pcb_id"], "nombre": r["nombre"], "codigo_qr": r["codigo_qr"]}),
            "creado_en": r["creado_en"], "creado_por": r["creado_por"], "impresa_en": r["impresa_en"]}


_SEL = ("SELECT p.id, p.pcb_id, p.serie, p.fw, p.serie_origen, datetime(p.creado_en, 'localtime') AS creado_en, "
        "p.creado_por, p.impresa_en, COALESCE(NULLIF(p.lote, ''), b.lote, '') AS lote, b.nombre, b.codigo_qr "
        "FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id")


def listar() -> Dict[str, Any]:
    asegurar()
    with db.get_db() as c:
        parejas = [_formatear(r) for r in c.execute(f"{_SEL} ORDER BY p.id DESC")]
        sueltas = [{**_pcb(dict(r)), "firmware": r["firmware"], "estado": r["estado"]} for r in c.execute(
            "SELECT * FROM caiquen_pcb WHERE id NOT IN (SELECT pcb_id FROM caiquen_parejas) AND estado <> 'BAJA' "
            "ORDER BY CAST(version AS REAL), CAST(serie AS INTEGER), id")]
        sin_tarjeta = [dict(r) for r in c.execute(
            "SELECT id, serie, fw, lote, serie_origen, datetime(creado_en, 'localtime') AS creado_en, creado_por "
            "FROM caiquen_212_sueltos ORDER BY serie")]
    return {"parejas": parejas, "sin_pareja": sueltas, "sueltos_212": sin_tarjeta}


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


def de_pcb(pcb_id: int) -> Optional[Dict[str, Any]]:
    """Pareja de una placa (para Consultar) o None."""
    asegurar()
    with db.get_db() as c:
        r = c.execute(f"{_SEL} WHERE p.pcb_id = ?", (pcb_id,)).fetchone()
    return _formatear(r) if r else None


def _max_emitida(c: sqlite3.Connection) -> int:
    """Mayor número de serie asignada por TQT ya emitido: X + 5 dígitos en parejas, sueltos y eventos SERIE_INTERNA, y las
    internas legadas 0000N (solo las registradas en eventos SERIE_INTERNA; una serie de fábrica de 5 dígitos nunca cuenta).
    Es monótona: no se reutiliza aunque se deshaga la pareja o se quite el suelto (el rastro queda en eventos)."""
    m = 0
    for (s,) in c.execute("SELECT serie FROM caiquen_parejas WHERE serie LIKE 'X%' "
                          "UNION SELECT serie FROM caiquen_212_sueltos WHERE serie LIKE 'X%'"):
        x = _X.match(s or "")
        if x:
            m = max(m, int(x.group(1)))
    for (d,) in c.execute("SELECT detalle FROM caiquen_eventos WHERE accion = 'SERIE_INTERNA'"):
        x = _X.match(d or "")
        if x:
            m = max(m, int(x.group(1)))
        elif _NUM.match(d or ""):   # legada 0000N (hasta 09999): conserva su lugar en la cuenta
            m = max(m, int(d))
    return m


def _fmt_x(n: int) -> str:
    return f"X{n:05d}"


def _siguiente_interna(c: sqlite3.Connection) -> str:
    """Siguiente serie asignada por TQT (X00008…): máximo emitido + 1."""
    n = _max_emitida(c) + 1
    if n > MAX_X:
        raise cq.Invalida(MSG_AGOTADAS)
    return _fmt_x(n)


def siguiente_serie() -> str:
    """Lectura (no reserva) de la próxima serie asignada por TQT, para mostrarla en la web."""
    asegurar()
    with db.get_db() as c:
        return _siguiente_interna(c)


def _emitida(c: sqlite3.Connection, serie: str) -> bool:
    return c.execute("SELECT 1 FROM caiquen_eventos WHERE accion = 'SERIE_INTERNA' AND detalle = ?", (serie,)).fetchone() is not None


def _suelto(c: sqlite3.Connection, serie: Optional[str]) -> Optional[Dict[str, Any]]:
    r = c.execute("SELECT * FROM caiquen_212_sueltos WHERE serie = ?", (serie,)).fetchone() if serie else None
    return dict(r) if r else None


def _aplicar_pareja(c: sqlite3.Connection, pcb: Dict[str, Any], serie: str, fw: Optional[str],
                    operador: Optional[str], origen: str, lote: str = "") -> int:
    e = cq._con_etiqueta(dict(pcb))["etiqueta"]
    cur = c.execute("INSERT INTO caiquen_parejas(pcb_id, serie, fw, creado_por, serie_origen, lote) VALUES (?,?,?,?,?,?)",
                    (pcb["id"], serie, fw, operador, origen, (lote or "")[:60]))
    cq._evento(c, pcb["id"], pcb["nombre"], "emparejada", f"Caiquén 212 SN {serie}{' FW ' + fw if fw else ''} ↔ {e}", operador)
    c.execute("DELETE FROM caiquen_212_sueltos WHERE serie = ?", (serie,))   # v1.4.136: si estaba suelto, ya tiene tarjeta
    return cur.lastrowid


def emparejar(ref: Any, serie: Any, operador: Optional[str] = None, fw: Any = None, sin_serie: bool = False,
              alta_tarjeta: bool = False, version: Optional[str] = None, lote: str = "") -> Dict[str, Any]:
    f = validar_fw(fw)
    s0 = None if sin_serie else validar_serie(serie)
    asegurar()
    with db.transaction() as c:
        try:
            pcb = _resolver_pcb(c, ref)
        except cq.NoEncontrada:
            txt = ref.strip() if isinstance(ref, str) else ""
            if not alta_tarjeta or not txt or re.fullmatch(r"#\d{1,9}", txt):
                raise
            p = cq._parse_linea(txt, version)   # alta_tarjeta: registra la ECUMATICS si no existe (como /parejas/lote)
            if not p:
                raise cq.Invalida(cq.ecu_txt(cq._motivo_invalido(txt, version)))
            pcb = cq._alta(c, p, txt if parse_caiquen(txt) else "", lote, operador, "Alta al emparejar")
        e = cq._con_etiqueta(dict(pcb))["etiqueta"]
        if pcb["estado"] == "BAJA":
            raise cq.Invalida(f"La tarjeta {e} está dada de baja: no se puede emparejar.")
        x = c.execute("SELECT serie FROM caiquen_parejas WHERE pcb_id = ?", (pcb["id"],)).fetchone()
        if x:
            raise cq.Duplicada(f"La tarjeta {e} ya está emparejada con el Caiquén 212 {x['serie']}.")
        sl = None
        if s0 is not None:
            if s0.startswith("X") and not _emitida(c, s0):
                raise cq.Invalida(f"La serie {s0} no fue emitida por Caiquén. Usa «No trae serie» para asignar una nueva.")
            x = c.execute("SELECT b.nombre, b.codigo_qr, b.id FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id "
                          "WHERE p.serie = ?", (s0,)).fetchone()
            if x:
                raise cq.Duplicada(f"El Caiquén 212 {s0} ya está emparejado con la tarjeta {_pcb(dict(x))['etiqueta']}.")
            sl = _suelto(c, s0)   # v1.4.136: si ya estaba recibido sin tarjeta, hereda su FW, lote y origen
            origen = sl["serie_origen"] if sl else ("interna" if s0.startswith("X") else "fabricante")
        else:
            s0 = _siguiente_interna(c)
            origen = "interna"
            cq._evento(c, pcb["id"], pcb["nombre"], "SERIE_INTERNA", s0, operador)
        if sl:
            f = f or sl["fw"] or None
            lote = (lote or sl["lote"] or "")
        pid = _aplicar_pareja(c, pcb, s0, f, operador, origen, lote)
        estado = pcb["estado"]
    aviso = None if estado == "PROGRAMADA" else (
        f"La tarjeta {e} está en estado {estado.capitalize()}, no Programada: revisa que ya tenga su firmware.")
    return {**obtener(pid), "aviso": aviso}


def cambiar_fw(pareja_id: int, fw: Any, operador: Optional[str] = None) -> Dict[str, Any]:
    f = validar_fw(fw)
    p = obtener(pareja_id)
    if p["fw"] == f:
        return p
    with db.transaction() as c:
        c.execute("UPDATE caiquen_parejas SET fw = ? WHERE id = ?", (f, pareja_id))
        cq._evento(c, p["pcb"]["id"], p["pcb"]["nombre"], "fw_caiquen",
                   f"Caiquén 212 SN {p['serie']}: FW {p['fw'] or 'sin dato'} → {f or 'sin dato'}", operador)
    return obtener(pareja_id)


def deshacer(pareja_id: int, operador: Optional[str] = None) -> Dict[str, Any]:
    """Deshace la pareja: la ECUMATICS queda sin pareja y el Caiquén 212 vuelve a «sin tarjeta» con su serie, FW,
    origen de la serie y lote (nunca se pierde)."""
    p = obtener(pareja_id)
    with db.transaction() as c:
        # Lote propio del Caiquén 212 (no el de la ECUMATICS que muestra _SEL como respaldo).
        fila = c.execute("SELECT COALESCE(lote, '') FROM caiquen_parejas WHERE id = ?", (pareja_id,)).fetchone()
        lote_212 = fila[0] if fila else ""
        c.execute("DELETE FROM caiquen_parejas WHERE id = ?", (pareja_id,))
        c.execute("INSERT OR IGNORE INTO caiquen_212_sueltos(serie, fw, lote, serie_origen, creado_por) VALUES (?,?,?,?,?)",
                  (p["serie"], p["fw"], lote_212, p["serie_origen"], p["creado_por"] or operador))
        cq._evento(c, p["pcb"]["id"], p["pcb"]["nombre"], "desemparejada",
                   f"Caiquén 212 SN {p['serie']} ↔ {p['pcb']['etiqueta']}; el Caiquén 212 vuelve a «sin tarjeta»", operador)
    return {"ok": True}


def marcar_impresa(pareja_id: int) -> None:
    with db.transaction() as c:
        c.execute("UPDATE caiquen_parejas SET impresa_en = datetime('now','localtime') WHERE id = ?", (pareja_id,))


def _partir(linea: str, vacia_es_sin_serie: bool):
    """→ (texto de la tarjeta, serie o None si no trae, ¿línea reconocida?)."""
    m = _LINEA_PAREJA.match(linea)
    if m:
        tok = m.group("serie").upper()
        return m.group("tarjeta").strip(), (None if tok in _SIN_SERIE else tok), True
    if vacia_es_sin_serie:
        return linea.strip(), None, True
    return linea, None, False


def _resumen_series(items: List[Dict[str, Any]], asignadas: List[str]) -> Dict[str, Any]:
    """Resumen llano de series para la vista previa y la confirmación (B5)."""
    traen = sum(1 for it in items if it.get("traia_serie") and it["resultado"] in ("VALIDA", "EMPAREJADA", "REGISTRADA"))
    return {"traen_serie": traen, "asignadas": len(asignadas),
            "primera_asignada": asignadas[0] if asignadas else None, "ultima_asignada": asignadas[-1] if asignadas else None}


def lote_parejas(texto: Optional[str], version: Optional[str] = None, fw: Any = None, lote: str = "",
                 alta_tarjeta: bool = True, vacia_es_sin_serie: bool = False, confirmar: bool = False,
                 operador: Optional[str] = None) -> Dict[str, Any]:
    """Pegado en lote «tarjeta serie». confirmar=false: vista previa sin escribir (ya con la serie X real que se asignará).
    true: aplica las VALIDA/SIN_SERIE en una sola transacción, revalidando todo (el servidor manda aunque la vista previa
    haya cambiado). La siguiente serie asignada se calcula una vez y se incrementa en memoria."""
    f = validar_fw(fw)
    lineas = cq.lineas_de_texto(texto, MAX_LINEAS_PAREJAS)
    if not lineas:
        raise cq.Invalida("Pega al menos una línea.")
    asegurar()
    items: List[Dict[str, Any]] = []
    vistos_t: set = set()
    vistos_s: set = set()
    emparejadas: List[int] = []
    asignadas: List[str] = []
    ctx = db.transaction() if confirmar else db.get_db()
    with ctx as c:
        n = _max_emitida(c) + 1
        for ln, raw in lineas:
            it = {"linea": ln, "texto": cq.ecu_txt(raw), "tarjeta": "", "tarjeta_nueva": False, "serie": None,
                  "serie_origen": None, "resultado": "", "mensaje": "", "pareja_id": None, "traia_serie": False}
            items.append(it)
            if len(raw) > cq.MAX_LINEA:
                it.update(resultado="INVALIDA", mensaje=f"Línea de más de {cq.MAX_LINEA} caracteres.")
                continue
            txt, tok, reconocida = _partir(raw, vacia_es_sin_serie)
            if not reconocida:
                it.update(resultado="INVALIDA", mensaje="Serie no reconocida: usa 5 dígitos, X + 5 dígitos, o «-» si no trae serie.")
                continue
            it["traia_serie"] = tok is not None
            try:
                p = cq._parse_linea(txt, version)
            except cq.Invalida:
                p = None
            if not p:
                it.update(resultado="INVALIDA", mensaje=cq.ecu_txt(cq._motivo_invalido(txt, version)))
                continue
            it["tarjeta"] = cq.ecumatics(p["nombre"])
            pcb = c.execute("SELECT * FROM caiquen_pcb WHERE nombre = ?", (p["nombre"],)).fetchone()
            pcb = dict(pcb) if pcb else None
            if pcb is None and not alta_tarjeta:
                it.update(resultado="CONFLICTO", mensaje=f"{it['tarjeta']} no está registrada (activa «dar de alta la tarjeta»).")
                continue
            if p["nombre"] in vistos_t or (tok and tok in vistos_s):
                it.update(resultado="REPETIDA", mensaje="La tarjeta o la serie aparecen antes en este lote.")
                continue
            if pcb is not None:
                x = c.execute("SELECT serie, serie_origen FROM caiquen_parejas WHERE pcb_id = ?", (pcb["id"],)).fetchone()
                if x:
                    if tok is None or x["serie"] == tok:   # B6: «-» o la misma serie sobre una tarjeta ya emparejada = idempotente
                        it.update(resultado="SIN_CAMBIO", mensaje=f"Ya estaba emparejada con el Caiquén 212 SN {x['serie']}.",
                                  serie=x["serie"], serie_origen=x["serie_origen"])
                    else:
                        it.update(resultado="CONFLICTO", mensaje=f"La tarjeta ya está emparejada con el Caiquén 212 SN {x['serie']}.")
                    vistos_t.add(p["nombre"])
                    continue
            sl = None
            if tok:
                if tok.startswith("X") and not _emitida(c, tok):   # las X solo si ya se emitieron
                    it.update(resultado="INVALIDA", mensaje=f"La serie {tok} no fue emitida por Caiquén.")
                    continue
                y = c.execute("SELECT b.nombre FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id WHERE p.serie = ?", (tok,)).fetchone()
                if y:
                    it.update(resultado="CONFLICTO", mensaje=f"El Caiquén 212 SN {tok} ya está emparejado con {cq.ecumatics(y['nombre'])}.")
                    continue
                sl = _suelto(c, tok)   # estaba recibido sin tarjeta: hereda FW, lote y origen
            else:
                if n > MAX_X:
                    it.update(resultado="INVALIDA", mensaje=MSG_AGOTADAS)
                    continue
            vistos_t.add(p["nombre"])
            if tok:
                vistos_s.add(tok)
            it["tarjeta_nueva"] = pcb is None
            auto = tok is None
            if auto:
                tok = _fmt_x(n)
                n += 1
                asignadas.append(tok)
            origen = sl["serie_origen"] if sl else ("interna" if auto or tok.startswith("X") else "fabricante")
            if not confirmar:
                it.update(resultado="SIN_SERIE" if auto else "VALIDA",
                          mensaje=(f"Recibirá la serie {tok} asignada por TQT." if auto else f"Se emparejará con SN {tok}."),
                          serie=tok, serie_origen=origen)
                continue
            if pcb is None:
                pcb = cq._alta(c, p, txt if parse_caiquen(txt) else "", lote, operador, "Alta por lote de Caiquén 212")
            if auto:
                cq._evento(c, pcb["id"], pcb["nombre"], "SERIE_INTERNA", tok, operador)
            fw_it = f or (sl["fw"] if sl else None) or None
            lote_it = (lote or (sl["lote"] if sl else "") or "")
            pid = _aplicar_pareja(c, pcb, tok, fw_it, operador, origen, lote_it)
            emparejadas.append(pid)
            it.update(resultado="EMPAREJADA", mensaje=f"Emparejada con el Caiquén 212 SN {tok}.", serie=tok,
                      serie_origen=origen, pareja_id=pid)
    cuenta = {"validas": 0, "sin_serie": 0, "repetidas": 0, "ya_emparejadas": 0, "conflictos": 0,
              "invalidas": 0, "emparejadas": 0, "tarjetas_nuevas": 0}
    clave = {"REPETIDA": "repetidas", "SIN_CAMBIO": "ya_emparejadas", "CONFLICTO": "conflictos",
             "INVALIDA": "invalidas", "EMPAREJADA": "emparejadas"}
    for it in items:
        r = it["resultado"]
        if r in ("VALIDA", "SIN_SERIE", "EMPAREJADA"):
            cuenta["validas"] += 1
            cuenta["tarjetas_nuevas"] += bool(it["tarjeta_nueva"])
            if r == "SIN_SERIE" or (r == "EMPAREJADA" and not it["traia_serie"]):
                cuenta["sin_serie"] += 1
            if r == "EMPAREJADA":
                cuenta["emparejadas"] += 1
        elif r in clave:
            cuenta[clave[r]] += 1
    return {"confirmado": confirmar, "resumen": {"lineas": len(items), **cuenta, **_resumen_series(items, asignadas)},
            "items": items, "pareja_ids": emparejadas}


# ---------------------------------------------------------------- v1.4.136: Caiquén 212 sin tarjeta (por cantidad / pegar lista)
def _usados(c: sqlite3.Connection) -> set:
    return {r[0] for r in c.execute("SELECT serie FROM caiquen_parejas UNION SELECT serie FROM caiquen_212_sueltos")}


def lote_sueltos(series: List[Any], fw: Any = None, lote: str = "", confirmar: bool = False,
                 operador: Optional[str] = None) -> Dict[str, Any]:
    """Recibe Caiquén 212 sin tarjeta. Una entrada por Caiquén: serie de 5 dígitos (la que trae) o vacía/«-» (sin serie:
    recibe la siguiente asignada por TQT X00008… en orden). confirmar=false revisa (con la serie real a asignar); true guarda
    todo o nada en una transacción. Solo falla por «series agotadas» si alguna línea necesita serie asignada."""
    f = validar_fw(fw)
    if not series:
        raise cq.Invalida("Indica al menos un Caiquén 212.")
    if len(series) > MAX_SUELTOS:
        raise cq.Invalida(f"Máximo {MAX_SUELTOS} Caiquén 212 por lote.")
    asegurar()
    lote = (lote or "").strip()[:60]
    items: List[Dict[str, Any]] = []
    vistos: set = set()
    asignadas: List[str] = []
    ctx = db.transaction() if confirmar else db.get_db()
    with ctx as c:
        usados = _usados(c)
        n = _max_emitida(c) + 1   # una vez por transacción; después se incrementa en memoria
        for i, raw in enumerate(series, 1):
            t = str(raw or "").strip().upper()
            it = {"linea": i, "serie": None, "serie_origen": None, "resultado": "", "mensaje": "", "traia_serie": t not in ("", "-", "SIN", "S/N")}
            items.append(it)
            if not it["traia_serie"]:
                while n <= MAX_X and _fmt_x(n) in usados:
                    n += 1
                if n > MAX_X:
                    it.update(resultado="INVALIDA", mensaje=MSG_AGOTADAS)
                    continue
                it.update(serie=_fmt_x(n), serie_origen="interna", resultado="SIN_SERIE",
                          mensaje=f"Sin serie: recibirá la {_fmt_x(n)} asignada por TQT.")
                usados.add(_fmt_x(n))
                asignadas.append(_fmt_x(n))
                n += 1
                continue
            if not _NUM.match(t):
                it.update(resultado="INVALIDA", mensaje="La serie son 5 dígitos (por ejemplo 12345), o vacía si no trae serie.")
                continue
            it.update(serie=t, serie_origen="fabricante")
            if t in vistos:
                it.update(resultado="DUPLICADA_EN_LOTE", mensaje=f"La serie {t} aparece más de una vez en el lote.")
                continue
            if t in usados:
                it.update(resultado="CONFLICTO", mensaje=f"Ya existe un Caiquén 212 con la serie {t}.")
                continue
            vistos.add(t)
            usados.add(t)
            it.update(resultado="VALIDA", mensaje=f"Serie {t}.")
        if confirmar:
            for it in items:
                if it["resultado"] not in ("VALIDA", "SIN_SERIE"):
                    continue
                c.execute("INSERT INTO caiquen_212_sueltos(serie, fw, lote, serie_origen, creado_por) VALUES (?,?,?,?,?)",
                          (it["serie"], f, lote, it["serie_origen"], operador))
                if it["serie_origen"] == "interna":
                    cq._evento(c, None, "", "SERIE_INTERNA", it["serie"], operador)
                cq._evento(c, None, "", "212_recibido", f"Caiquén 212 SN {it['serie']}{' FW ' + f if f else ''} sin tarjeta", operador)
                it["resultado"] = "REGISTRADA"
                it["mensaje"] = f"Registrado (SN {it['serie']}), pendiente de emparejar."
    cuenta = {"validas": 0, "sin_serie": 0, "conflictos": 0, "invalidas": 0, "repetidas": 0}
    for it in items:
        r = it["resultado"]
        if r in ("VALIDA", "SIN_SERIE", "REGISTRADA"):
            cuenta["validas"] += 1
            cuenta["sin_serie"] += r == "SIN_SERIE" or (r == "REGISTRADA" and it["serie_origen"] == "interna")
        elif r == "CONFLICTO":
            cuenta["conflictos"] += 1
        elif r == "DUPLICADA_EN_LOTE":
            cuenta["repetidas"] += 1
        else:
            cuenta["invalidas"] += 1
    return {"confirmado": confirmar, "resumen": {"lineas": len(items), **cuenta, **_resumen_series(items, asignadas)}, "items": items}


def quitar_suelto(suelto_id: int, operador: Optional[str] = None) -> Dict[str, Any]:
    asegurar()
    with db.transaction() as c:
        r = c.execute("SELECT serie FROM caiquen_212_sueltos WHERE id = ?", (suelto_id,)).fetchone()
        if not r:
            raise cq.NoEncontrada(f"Caiquén 212 sin tarjeta con ID {suelto_id} no encontrado.")
        c.execute("DELETE FROM caiquen_212_sueltos WHERE id = ?", (suelto_id,))
        cq._evento(c, None, "", "212_quitado", f"Caiquén 212 SN {r[0]} quitado del registro sin tarjeta", operador)
    return {"ok": True}


def inventario_212() -> Dict[str, Any]:
    """v1.4.137: todos los Caiquén 212 para la vista Inventario: emparejados (con su tarjeta) y sin tarjeta."""
    asegurar()
    with db.get_db() as c:
        items = [{"tipo": "pareja", "id": r["id"], "serie": r["serie"], "fw": r["fw"], "serie_origen": r["serie_origen"],
                  "nombre": r["nombre"], "etiqueta": cq.ecumatics(r["nombre"]), "lote": r["lote"], "estado": r["estado"],
                  "recibido": r["recibido"]}
                 for r in c.execute(
                     "SELECT p.id, p.serie, p.fw, p.serie_origen, b.nombre, COALESCE(NULLIF(p.lote, ''), b.lote, '') AS lote, b.estado, "
                     "datetime(p.creado_en, 'localtime') AS recibido "
                     "FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id")]
        items += [{"tipo": "suelto", "id": r["id"], "serie": r["serie"], "fw": r["fw"], "serie_origen": r["serie_origen"],
                   "nombre": None, "etiqueta": None, "lote": r["lote"], "estado": None, "recibido": r["recibido"]}
                  for r in c.execute(
                      "SELECT id, serie, fw, serie_origen, lote, datetime(creado_en, 'localtime') AS recibido "
                      "FROM caiquen_212_sueltos")]
    items.sort(key=lambda x: (x["serie"] or ""))
    return {"items": items, "resumen": {"total": len(items),
                                        "emparejados": sum(1 for x in items if x["tipo"] == "pareja"),
                                        "sin_tarjeta": sum(1 for x in items if x["tipo"] == "suelto")}}
