"""v1.4.2: DYMO compartida. Cola de etiquetas que imprime un agente remoto (Raspberry Pi con la LabelWriter por USB).

El agente solo hace conexiones salientes: latido, long-poll de `siguiente`, descarga del SVG y resultado. Un trabajo se
entrega UNA vez; si el agente lo vuelve a pedir (se reinició) recibe el mismo id y no lo reimprime. Lo que no se toma en
PENDIENTE_TTL se cancela (evita que salgan etiquetas viejas cuando la Raspberry vuelve) y lo tomado sin resultado en
ENVIADA_TTL queda «desconocido» (nunca se reimprime solo).

v1.4.142: la Raspberry imprime una sola etiqueta por trabajo aunque reciba copias > 1, así que cada copia es una fila propia
(copias = 1) y todas comparten `grupo` = id de la primera. La web solo conoce ese id: trabajo()/trabajos() juntan las copias. Si una
falla o queda sin confirmar, las que aún no salen se cancelan."""

import hashlib, json, secrets, sqlite3, time
from app.database import db

TIPOS = ("tarjeta", "aprobada", "cable", "r3", "r3_aprobada", "activo", "antijammer", "caiquen", "libre", "speedlocker")   # v1.4.14: «activo» lo encola el módulo Impresora
FINALES = ("impresa", "error", "desconocido", "cancelada")
EN_LINEA_S = 45          # latido cada 15 s
PENDIENTE_TTL = 600
ENVIADA_TTL = 600


def init():
    with db.get_db() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS dymo_agentes(id TEXT PRIMARY KEY, nombre TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
              creado REAL NOT NULL, last_seen REAL NOT NULL DEFAULT 0, estado TEXT);
            CREATE TABLE IF NOT EXISTS dymo_trabajos(id TEXT PRIMARY KEY, tipo TEXT NOT NULL, params TEXT NOT NULL,
              copias INTEGER NOT NULL, descripcion TEXT NOT NULL, operador TEXT NOT NULL, estado TEXT NOT NULL,
              agente TEXT, creado REAL NOT NULL, actualizado REAL NOT NULL, detalle TEXT, cups_id TEXT);
            CREATE INDEX IF NOT EXISTS dymo_trabajos_estado ON dymo_trabajos(estado, creado);
            """
        )
        if "grupo" not in [r["name"] for r in c.execute("PRAGMA table_info(dymo_trabajos)")]:
            try:
                c.execute("ALTER TABLE dymo_trabajos ADD COLUMN grupo TEXT")
            except sqlite3.OperationalError as e:   # otra petición la agregó al mismo tiempo
                if "duplicate column" not in str(e):
                    raise
            c.execute("UPDATE dymo_trabajos SET grupo=id WHERE grupo IS NULL")
        c.execute("CREATE INDEX IF NOT EXISTS dymo_trabajos_grupo ON dymo_trabajos(grupo)")


def _h(token):
    return hashlib.sha256(token.encode()).hexdigest()


def agente_crear(nombre):
    """Alta de un agente (la ejecuta un administrador en el servidor). Devuelve el token una sola vez."""
    init()
    aid, token = secrets.token_hex(8), secrets.token_urlsafe(32)
    with db.get_db() as c:
        c.execute("INSERT INTO dymo_agentes(id,nombre,token_hash,creado) VALUES(?,?,?,?)", (aid, nombre[:60], _h(token), time.time()))
    return {"id": aid, "nombre": nombre, "token": token}


def agente_auth(token):
    init()
    with db.get_db() as c:
        r = c.execute("SELECT id,nombre FROM dymo_agentes WHERE token_hash=?", (_h(token),)).fetchone()
    if not r:
        raise ValueError("Credencial de agente DYMO inválida.")
    return dict(r)


def _vencer(c, now):
    c.execute("UPDATE dymo_trabajos SET estado='desconocido',detalle='La Raspberry no confirmó la impresión.',actualizado=? "
              "WHERE estado='enviada' AND actualizado<?", (now, now - ENVIADA_TTL))
    c.execute("UPDATE dymo_trabajos SET estado='cancelada',detalle='Se detuvo porque falló una copia anterior.',actualizado=? WHERE estado='pendiente' "
              "AND EXISTS(SELECT 1 FROM dymo_trabajos h WHERE h.grupo=dymo_trabajos.grupo AND h.estado IN ('error','desconocido'))", (now,))
    # v1.4.143: mientras la cola avance (algo tomado o impreso hace poco), lo que espera turno no vence: una tanda grande tarda más de 10 min
    c.execute("UPDATE dymo_trabajos SET estado='cancelada',detalle='La DYMO compartida no lo tomó a tiempo; no se imprimió.',actualizado=? "
              "WHERE estado='pendiente' AND creado<? AND NOT EXISTS(SELECT 1 FROM dymo_trabajos h WHERE h.estado IN ('enviada','impresa') AND h.actualizado>=?)",
              (now, now - PENDIENTE_TTL, now - PENDIENTE_TTL))


def _juntar(filas):
    """Las copias de un envío como un solo trabajo: {estado, detalle, copias, hechas}."""
    n, hechas = len(filas), sum(1 for f in filas if f["estado"] == "impresa")
    out = {"estado": "impresa", "detalle": filas[0]["detalle"], "copias": filas[0]["copias"] if n == 1 else n, "hechas": hechas}
    estados = {f["estado"] for f in filas}
    if estados & {"pendiente", "enviada"}:
        return dict(out, estado="pendiente" if estados == {"pendiente"} else "enviada", detalle=None)
    for e in ("error", "desconocido", "cancelada"):
        if e in estados:
            det = next(f["detalle"] for f in filas if f["estado"] == e) or ""
            return dict(out, estado=e, detalle=det if n == 1 else f"{det} Copias confirmadas: {hechas} de {n}.".strip())
    return out


def latido(aid, estado):
    with db.get_db() as c:
        _vencer(c, time.time())   # v1.4.9: vencer también aquí; antes solo en tomar() y un agente atorado lo frenaba
        c.execute("UPDATE dymo_agentes SET last_seen=?,estado=? WHERE id=?", (time.time(), json.dumps(estado, ensure_ascii=False)[:2000], aid))
    return {"ok": True}


def estado():
    """Para la web: si hay una DYMO compartida en línea y lista."""
    init()
    now = time.time()
    with db.get_db() as c:
        _vencer(c, now)
        ags = [dict(r) for r in c.execute("SELECT id,nombre,last_seen,estado FROM dymo_agentes ORDER BY last_seen DESC")]
        cola = c.execute("SELECT COUNT(*) n FROM dymo_trabajos WHERE estado IN ('pendiente','enviada')").fetchone()["n"]
    out = []
    for a in ags:
        st = json.loads(a["estado"]) if a["estado"] else {}
        out.append({"nombre": a["nombre"], "en_linea": now - a["last_seen"] < EN_LINEA_S,
                    "impresora_ok": bool(st.get("impresora_ok")), "detalle": str(st.get("detalle") or "")[:200]})
    lista = any(a["en_linea"] and a["impresora_ok"] for a in out)
    return {"disponible": lista, "agentes": out, "en_cola": cola}


def encolar(tipo, params, copias, descripcion, operador):
    if tipo not in TIPOS:
        raise ValueError("Tipo de etiqueta inválido.")
    if not estado()["disponible"]:
        raise ValueError("La DYMO compartida no está en línea o la impresora no está lista; no se envió la etiqueta.")
    ids, now = [secrets.token_hex(12) for _ in range(max(1, int(copias)))], time.time()
    with db.transaction() as c:
        c.executemany("INSERT INTO dymo_trabajos(id,grupo,tipo,params,copias,descripcion,operador,estado,creado,actualizado) VALUES(?,?,?,?,1,?,?,?,?,?)",
                      [(i, ids[0], tipo, json.dumps(params), descripcion[:120], operador, "pendiente", now, now) for i in ids])
    return trabajo(ids[0])


def trabajo(jid):
    init()
    with db.get_db() as c:
        _vencer(c, time.time())
        filas = c.execute("SELECT id,tipo,copias,descripcion,operador,estado,creado,actualizado,detalle FROM dymo_trabajos WHERE grupo=? ORDER BY rowid", (jid,)).fetchall()
        r = filas[0] if filas else None
        pos = c.execute("SELECT COUNT(*) n FROM dymo_trabajos WHERE estado='pendiente' AND creado<(SELECT creado FROM dymo_trabajos WHERE id=?)", (jid,)).fetchone()["n"] if r else 0
    if not r:
        raise ValueError("Trabajo de impresión no encontrado.")
    return dict(r, **_juntar(filas), actualizado=max(f["actualizado"] for f in filas), delante=pos)


def trabajos(ids):
    """v1.4.16: estado de varios trabajos de una vez (para el avance de un lote). {id: {estado, detalle, copias, hechas, delante}}; los ids
    que no existen no aparecen."""
    ids = list(dict.fromkeys(ids))[:500]
    if not ids:
        return {}
    init()
    with db.get_db() as c:
        _vencer(c, time.time())
        marcas = ",".join("?" * len(ids))
        grupos = {}
        for r in c.execute(f"SELECT grupo,estado,detalle,copias,creado FROM dymo_trabajos WHERE grupo IN ({marcas}) ORDER BY rowid", ids):
            grupos.setdefault(r["grupo"], []).append(r)
        pend = [r["creado"] for r in c.execute("SELECT creado FROM dymo_trabajos WHERE estado='pendiente'")]
    out = {}
    for g, filas in grupos.items():
        j = _juntar(filas)
        out[g] = dict(j, detalle=j["detalle"] or "", delante=sum(1 for x in pend if x < filas[0]["creado"]) if j["estado"] == "pendiente" else 0)
    return out


def cancelar(jid):
    with db.get_db() as c:
        n = c.execute("UPDATE dymo_trabajos SET estado='cancelada',detalle='Cancelada por el operador.',actualizado=? WHERE grupo=? AND estado='pendiente'",
                      (time.time(), jid)).rowcount
    if not n:
        raise ValueError("Solo se cancela una etiqueta que aún no se envió a la impresora.")
    return trabajo(jid)


def tomar(aid):
    """El siguiente trabajo para el agente: primero el que ya tenía sin resultado (se reinició), luego el pendiente más viejo."""
    init()
    now = time.time()
    with db.transaction() as c:
        _vencer(c, now)
        r = c.execute("SELECT * FROM dymo_trabajos WHERE estado='enviada' AND agente=? ORDER BY creado,rowid LIMIT 1", (aid,)).fetchone()
        if not r:
            r = c.execute("SELECT * FROM dymo_trabajos WHERE estado='pendiente' ORDER BY creado,rowid LIMIT 1").fetchone()
            if not r:
                return None
            c.execute("UPDATE dymo_trabajos SET estado='enviada',agente=?,actualizado=? WHERE id=?", (aid, now, r["id"]))
    return {"id": r["id"], "tipo": r["tipo"], "params": json.loads(r["params"]), "copias": r["copias"], "descripcion": r["descripcion"]}


def del_agente(aid, jid):
    with db.get_db() as c:
        r = c.execute("SELECT * FROM dymo_trabajos WHERE id=? AND agente=?", (jid, aid)).fetchone()
    if not r:
        raise ValueError("El trabajo no está asignado a este agente.")
    return dict(r, params=json.loads(r["params"]))


def resultado(aid, jid, estado_, detalle, cups_id):
    if estado_ not in ("impresa", "error", "desconocido"):
        raise ValueError("Estado de resultado inválido.")
    with db.transaction() as c:
        r = c.execute("SELECT estado FROM dymo_trabajos WHERE id=? AND agente=?", (jid, aid)).fetchone()
        if not r:
            raise ValueError("El trabajo no está asignado a este agente.")
        if r["estado"] == "enviada" or (r["estado"] == "desconocido" and estado_ != "desconocido"):
            c.execute("UPDATE dymo_trabajos SET estado=?,detalle=?,cups_id=?,actualizado=? WHERE id=?",
                      (estado_, str(detalle or "")[:500], str(cups_id or "")[:64], time.time(), jid))
    return {"ok": True}


if __name__ == "__main__":   # alta del agente desde el servidor: python -m app.services.dymo_remoto "Raspberry DYMO"
    import sys
    print(json.dumps(agente_crear(" ".join(sys.argv[1:]) or "Raspberry DYMO"), ensure_ascii=False))
