"""Parejas Caiquén 212 (B-Electronics) + tarjeta ECUMATICS (v1.4.124).
El número de serie del Caiquén (5 dígitos) se captura a mano; la tarjeta es una placa de `caiquen_pcb`.
v1.4.129: firmware del Caiquén 212 (`fw`, opcional, editable y consultable).
Recibir por lotes: `serie_origen` ('fabricante' | 'interna'). Un Caiquén 212 sin serie recibe una serie interna
00001, 00002… (de 00001 a 09999, monótona: no se reutiliza aunque se deshaga la pareja; su rastro queda en eventos SERIE_INTERNA).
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
MAX_LINEAS_PAREJAS = 200
# «<tarjeta> <serie>»: la serie va al final (5 dígitos, X + 5 dígitos, o - / SIN / S/N si no trae serie)
_LINEA_PAREJA = re.compile(r"^(?P<tarjeta>.+?)[\s,;]+(?P<serie>\d{5}|X\d{5}|-|SIN|S/N)$", re.I | re.A)
_SIN_SERIE = ("-", "SIN", "S/N")
_COLUMNAS_PAREJAS = {   # ADD COLUMN idempotente; constantes para no reescribir la tabla
    "fw": "TEXT",
    "serie_origen": "TEXT NOT NULL DEFAULT 'fabricante'",
}
_DDL_SUELTOS = """CREATE TABLE IF NOT EXISTS caiquen_212_sueltos(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    serie TEXT NOT NULL UNIQUE,
    fw TEXT,
    lote TEXT,
    serie_origen TEXT NOT NULL DEFAULT 'fabricante',
    creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
    creado_por TEXT)"""
MAX_SUELTOS = 200
_NUM = re.compile(r"^\d{5}$", re.A)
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
    return {"id": r["id"], "serie": r["serie"], "fw": r["fw"], "serie_origen": r["serie_origen"],
            "pcb": _pcb({"id": r["pcb_id"], "nombre": r["nombre"], "codigo_qr": r["codigo_qr"]}),
            "creado_en": r["creado_en"], "creado_por": r["creado_por"], "impresa_en": r["impresa_en"]}


_SEL = ("SELECT p.id, p.pcb_id, p.serie, p.fw, p.serie_origen, datetime(p.creado_en, 'localtime') AS creado_en, "
        "p.creado_por, p.impresa_en, b.nombre, b.codigo_qr "
        "FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id")


def listar() -> Dict[str, Any]:
    asegurar()
    with db.get_db() as c:
        parejas = [_formatear(r) for r in c.execute(f"{_SEL} ORDER BY p.id DESC")]
        sueltas = [_pcb(dict(r)) for r in c.execute(
            "SELECT * FROM caiquen_pcb WHERE id NOT IN (SELECT pcb_id FROM caiquen_parejas) "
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


def _siguiente_interna(c: sqlite3.Connection) -> str:
    """Siguiente serie interna 00001…09999: máximo emitido + 1 (parejas, sueltos y rastro SERIE_INTERNA),
    así nunca se reutiliza una. Las series de fábrica (5xxxx) quedan por encima y no cuentan."""
    m = 0
    for (s,) in c.execute("SELECT serie FROM caiquen_parejas UNION SELECT serie FROM caiquen_212_sueltos"):
        if _NUM.match(s or "") and int(s) < 10000:
            m = max(m, int(s))
    for (d,) in c.execute("SELECT detalle FROM caiquen_eventos WHERE accion = 'SERIE_INTERNA'"):
        if _NUM.match(d or "") and int(d) < 10000:
            m = max(m, int(d))
    if m >= 9999:
        raise cq.Invalida("Se agotaron las series internas 00001 a 09999.")
    return f"{m + 1:05d}"


def _emitida(c: sqlite3.Connection, serie: str) -> bool:
    return c.execute("SELECT 1 FROM caiquen_eventos WHERE accion = 'SERIE_INTERNA' AND detalle = ?", (serie,)).fetchone() is not None


def _aplicar_pareja(c: sqlite3.Connection, pcb: Dict[str, Any], serie: str, fw: Optional[str],
                    operador: Optional[str], origen: str) -> int:
    e = cq._con_etiqueta(dict(pcb))["etiqueta"]
    cur = c.execute("INSERT INTO caiquen_parejas(pcb_id, serie, fw, creado_por, serie_origen) VALUES (?,?,?,?,?)",
                    (pcb["id"], serie, fw, operador, origen))
    cq._evento(c, pcb["id"], pcb["nombre"], "emparejada", f"Caiquén 212 SN {serie}{' FW ' + fw if fw else ''} ↔ {e}", operador)
    c.execute("DELETE FROM caiquen_212_sueltos WHERE serie = ?", (serie,))   # v1.4.136: si estaba suelto, ya tiene tarjeta
    return cur.lastrowid


def emparejar(ref: Any, serie: Any, operador: Optional[str] = None, fw: Any = None, sin_serie: bool = False) -> Dict[str, Any]:
    f = validar_fw(fw)
    s0 = None if sin_serie else validar_serie(serie)
    asegurar()
    with db.transaction() as c:
        pcb = _resolver_pcb(c, ref)
        e = cq._con_etiqueta(dict(pcb))["etiqueta"]
        if c.execute("SELECT serie FROM caiquen_parejas WHERE pcb_id = ?", (pcb["id"],)).fetchone():
            x = c.execute("SELECT serie FROM caiquen_parejas WHERE pcb_id = ?", (pcb["id"],)).fetchone()
            raise cq.Duplicada(f"La tarjeta {e} ya está emparejada con el Caiquén {x['serie']}.")
        if s0 is not None:
            if s0.startswith("X") and not _emitida(c, s0):
                raise cq.Invalida(f"La serie {s0} no fue emitida por Caiquén. Usa «-» para generar una nueva.")
            x = c.execute("SELECT b.nombre, b.codigo_qr, b.id FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id "
                          "WHERE p.serie = ?", (s0,)).fetchone()
            if x:
                raise cq.Duplicada(f"El Caiquén {s0} ya está emparejado con la tarjeta {_pcb(dict(x))['etiqueta']}.")
            origen = "interna" if s0.startswith("X") else "fabricante"
        else:
            s0 = _siguiente_interna(c)
            origen = "interna"
            cq._evento(c, pcb["id"], pcb["nombre"], "SERIE_INTERNA", s0, operador)
        pid = _aplicar_pareja(c, pcb, s0, f, operador, origen)
    return obtener(pid)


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
    p = obtener(pareja_id)
    with db.transaction() as c:
        c.execute("DELETE FROM caiquen_parejas WHERE id = ?", (pareja_id,))
        cq._evento(c, p["pcb"]["id"], p["pcb"]["nombre"], "desemparejada", f"Caiquén 212 SN {p['serie']} ↔ {p['pcb']['etiqueta']}", operador)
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


def lote_parejas(texto: Optional[str], version: Optional[str] = None, fw: Any = None, lote: str = "",
                 alta_tarjeta: bool = True, vacia_es_sin_serie: bool = False, confirmar: bool = False,
                 operador: Optional[str] = None) -> Dict[str, Any]:
    """Pegado en lote «tarjeta serie». confirmar=false: vista previa sin escribir. true: aplica las VALIDA/SIN_SERIE
    en una sola transacción, revalidando todo (el servidor manda aunque la vista previa haya cambiado)."""
    f = validar_fw(fw)
    lineas = cq.lineas_de_texto(texto, MAX_LINEAS_PAREJAS)
    if not lineas:
        raise cq.Invalida("Pega al menos una línea.")
    asegurar()
    items: List[Dict[str, Any]] = []
    vistos_t: set = set()
    vistos_s: set = set()
    emparejadas: List[int] = []
    ctx = db.transaction() if confirmar else db.get_db()
    with ctx as c:
        for n, raw in lineas:
            it = {"linea": n, "texto": cq.ecu_txt(raw), "tarjeta": "", "tarjeta_nueva": False, "serie": None,
                  "serie_origen": None, "resultado": "", "mensaje": "", "pareja_id": None}
            items.append(it)
            if len(raw) > cq.MAX_LINEA:
                it.update(resultado="INVALIDA", mensaje=f"Línea de más de {cq.MAX_LINEA} caracteres.")
                continue
            txt, tok, reconocida = _partir(raw, vacia_es_sin_serie)
            if not reconocida:
                it.update(resultado="INVALIDA", mensaje="Serie no reconocida: usa 5 dígitos, X + 5 dígitos, o «-» si no trae serie.")
                continue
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
                x = c.execute("SELECT serie FROM caiquen_parejas WHERE pcb_id = ?", (pcb["id"],)).fetchone()
                if x:
                    if tok and x["serie"] == tok:
                        it.update(resultado="SIN_CAMBIO", mensaje=f"Ya estaba emparejada con el Caiquén SN {tok}.", serie=tok)
                    else:
                        it.update(resultado="CONFLICTO", mensaje=f"La tarjeta ya está emparejada con el Caiquén SN {x['serie']}.")
                    vistos_t.add(p["nombre"])
                    continue
            if tok:
                if tok.startswith("X") and not _emitida(c, tok):   # las X antiguas solo si ya se emitieron
                    it.update(resultado="INVALIDA", mensaje=f"La serie {tok} no fue emitida por Caiquén.")
                    continue
                y = c.execute("SELECT b.nombre FROM caiquen_parejas p JOIN caiquen_pcb b ON b.id = p.pcb_id WHERE p.serie = ?", (tok,)).fetchone()
                if y:
                    it.update(resultado="CONFLICTO", mensaje=f"El Caiquén SN {tok} ya está emparejado con {cq.ecumatics(y['nombre'])}.")
                    continue
            vistos_t.add(p["nombre"])
            if tok:
                vistos_s.add(tok)
            it["tarjeta_nueva"] = pcb is None
            if not confirmar:
                it.update(resultado="SIN_SERIE" if tok is None else "VALIDA",
                          mensaje=("Se asignará la siguiente serie interna." if tok is None else f"Se emparejará con SN {tok}."),
                          serie=tok, serie_origen="interna" if tok is None else "fabricante")
                continue
            if pcb is None:
                pcb = cq._alta(c, p, txt if parse_caiquen(txt) else "", lote, operador, "Alta por lote de Caiquén 212")
            auto = tok is None
            if auto:
                tok = _siguiente_interna(c)
                cq._evento(c, pcb["id"], pcb["nombre"], "SERIE_INTERNA", tok, operador)
            origen = "interna" if auto or tok.startswith("X") else "fabricante"
            pid = _aplicar_pareja(c, pcb, tok, f, operador, origen)
            emparejadas.append(pid)
            it.update(resultado="EMPAREJADA", mensaje=f"Emparejada con el Caiquén SN {tok}.", serie=tok,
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
            if r == "SIN_SERIE" or (r == "EMPAREJADA" and it["serie_origen"] == "interna"):
                cuenta["sin_serie"] += 1
            if r == "EMPAREJADA":
                cuenta["emparejadas"] += 1
        elif r in clave:
            cuenta[clave[r]] += 1
    return {"confirmado": confirmar, "resumen": {"lineas": len(items), **cuenta}, "items": items, "pareja_ids": emparejadas}



# ---------------------------------------------------------------- v1.4.136: Caiquén 212 sin tarjeta (rango de lote)
def _usados(c: sqlite3.Connection) -> set:
    return {r[0] for r in c.execute("SELECT serie FROM caiquen_parejas UNION SELECT serie FROM caiquen_212_sueltos")}


def lote_sueltos(series: List[Any], fw: Any = None, lote: str = "", confirmar: bool = False,
                 operador: Optional[str] = None) -> Dict[str, Any]:
    """Recibe Caiquén 212 sin tarjeta. Una entrada por Caiquén: serie de 5 dígitos (la que trae) o vacía/«-» (sin serie:
    recibe la siguiente interna 00001…09999 en orden). confirmar=false revisa; true guarda todo o nada en una transacción."""
    f = validar_fw(fw)
    if not series:
        raise cq.Invalida("Indica al menos un Caiquén.")
    if len(series) > MAX_SUELTOS:
        raise cq.Invalida(f"Máximo {MAX_SUELTOS} Caiquén por lote.")
    asegurar()
    lote = (lote or "").strip()[:60]
    items: List[Dict[str, Any]] = []
    vistos: set = set()
    ctx = db.transaction() if confirmar else db.get_db()
    with ctx as c:
        usados = _usados(c)
        n = int(_siguiente_interna(c))
        for i, raw in enumerate(series, 1):
            t = str(raw or "").strip().upper()
            it = {"linea": i, "serie": None, "serie_origen": None, "resultado": "", "mensaje": ""}
            items.append(it)
            if t in ("", "-", "SIN", "S/N"):
                while f"{n:05d}" in usados:
                    n += 1
                if n > 9999:
                    it.update(resultado="INVALIDA", mensaje="Se agotaron las series internas 00001 a 09999.")
                    continue
                it.update(serie=f"{n:05d}", serie_origen="interna", resultado="SIN_SERIE",
                          mensaje=f"Sin serie: recibirá la {n:05d}.")
                usados.add(f"{n:05d}")
                n += 1
                continue
            if not _NUM.match(t):
                it.update(resultado="INVALIDA", mensaje="La serie son 5 dígitos (por ejemplo 00123), o vacía si no trae serie.")
                continue
            it.update(serie=t, serie_origen="fabricante")
            if t in vistos:
                it.update(resultado="DUPLICADA_EN_LOTE", mensaje=f"La serie {t} aparece más de una vez en el lote.")
                continue
            if t in usados:
                it.update(resultado="CONFLICTO", mensaje=f"Ya existe un Caiquén con la serie {t}.")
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
    return {"confirmado": confirmar, "resumen": {"lineas": len(items), **cuenta}, "items": items}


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
                     "SELECT p.id, p.serie, p.fw, p.serie_origen, b.nombre, b.lote, b.estado, "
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
