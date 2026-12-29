#!/usr/bin/env python3
"""Contingencia: trabajar en el servidor local y llevar después SOLO esos cambios a producción, sin pisar los suyos.

Fusión de tres vías por fila: BASE (foto al empezar), LOCAL (al terminar) y DESTINO (producción).
  preparar   --db local.db --base base.db          sube los ID nuevos a 5 000 001+ y guarda la foto BASE
  exportar   --base base.db --local local.db --paquete cambios.db
  aplicar    --paquete cambios.db --db produccion.db --reporte dir  [--aplicar --respaldo antes.db]
  verificar  --paquete cambios.db --antes antes.db --despues produccion.db

Reglas: lo nuevo se agrega; lo editado en local se aplica si producción no tocó ese mismo dato; si ambos lo tocaron GANA
PRODUCCIÓN y queda en el reporte. Sin --aplicar todo se deshace al final (simulación). Solo biblioteca estándar.
Guía completa: docs/CONTINGENCIA_LOCAL_20261221.md
"""
import argparse, base64, hashlib, json, sqlite3, sys, time, uuid
from pathlib import Path

DESFASE = 5_000_000
FORMATO = 1
MARCA = "fusion_contingencia:"

# Padres antes que hijos: así se traducen los ID al insertar.
ORDEN = ("lotes_mensuales firmware_catalogo stm32_firmwares esp32_firmwares "
         "activos activos_eventos etiquetas_libres "
         "antijammer_pcb antijammer_parejas antijammer_eventos caiquen_pcb caiquen_212_sueltos caiquen_parejas caiquen_eventos "
         "sigfox_pcb sigfox_eventos speedlocker_pcb speedlocker_eventos tpms_pcb tpms_eventos "
         "costeo_meta costeo_componentes costeo_minimos costeo_movimientos costeo_pcb_tarjeta costeo_consumos "
         "pcb_inventario dymo_r3_impresas tarjetas_produccion pruebas_historial escaneos validaciones_ble "
         "tqt_devoluciones tqt_finalizada_manual tqt_prueba_confirmada skytec_candados dymo_cable_r3_hechas "
         "inv_tqtr_meta inv_tqtr_catalogo inv_tqtr_componentes inv_tqtr_productos inv_tqtr_bom inv_tqtr_costos "
         "inv_tqtr_movimientos inv_tqtr_pedidos inv_tqtr_consumo_base inv_tqtr_consumos inv_tqtr_tarjetas_borradas "
         "esp32_unit_keys esp32_ota_jobs r2_enrollments r2_programming_attempts r2_programming_state stm32_jobs "
         "tqt_test_runs tqt_test_events tqt_resistencia tqt_resistencia_ciclos").split()
# Propias de cada servidor (sesiones, agentes, colas, claves): nunca viajan. `usuarios` solo se informa.
EXCLUIDAS = set("ajustes usuarios usuarios_reset dymo_agentes dymo_trabajos stm32_stations r2_agent_presence tqt_ble_leases "
                "tqt_resistencia_banco tqt_test_commands tqt_test_presence".split())
SOLO_ALTAS = {"tqt_test_events"}   # cientos de miles de filas que nunca se editan: basta comparar la clave
# El id puede rehacerse (se borran y vuelven a crear): se comparan por su clave real.
CLAVE_LOGICA = {"firmware_catalogo": ("rol", "version"), "pruebas_historial": ("tarjeta_id",),
                "costeo_componentes": ("modulo", "tarjeta", "descripcion"), "costeo_consumos": ("modulo", "pcb_id", "descripcion"),
                "inv_tqtr_consumos": ("tarjeta_id", "componente_id", "origen", "descripcion")}
_PCB = {"pcb": "pcb_inventario"}
_MOD = {"pcb_id": "{modulo}"}
REFS = {
    "activos_eventos": {"activo_id": "activos"},
    "antijammer_parejas": {"rx_id": "antijammer_pcb", "tx_id": "antijammer_pcb"},
    "antijammer_eventos": {"pcb_id": "antijammer_pcb"},
    "caiquen_parejas": {"pcb_id": "caiquen_pcb"}, "caiquen_eventos": {"pcb_id": "caiquen_pcb"},
    "sigfox_eventos": {"pcb_id": "sigfox_pcb"}, "speedlocker_eventos": {"pcb_id": "speedlocker_pcb"},
    "tpms_eventos": {"pcb_id": "tpms_pcb"},
    "costeo_pcb_tarjeta": _MOD, "costeo_consumos": _MOD,
    "pcb_inventario": {"lote_id": "lotes_mensuales"},
    "tarjetas_produccion": {"lote_id": "lotes_mensuales", "pcb_r1_id": "pcb_inventario", "pcb_r2_id": "pcb_inventario",
                            "pcb_r3_id": "pcb_inventario", "no_sirve_pcb_id": "pcb_inventario"},
    "pruebas_historial": {"tarjeta_id": "tarjetas_produccion"}, "escaneos": {"lote_id": "lotes_mensuales"},
    "validaciones_ble": {"pcb_id": "pcb_inventario", "tarjeta_id": "tarjetas_produccion"},
    "tqt_devoluciones": {"tarjeta_id": "tarjetas_produccion"}, "tqt_finalizada_manual": {"tarjeta_id": "tarjetas_produccion"},
    "tqt_prueba_confirmada": {"tarjeta_id": "tarjetas_produccion"}, "skytec_candados": {"tarjeta_id": "tarjetas_produccion"},
    "dymo_cable_r3_hechas": {"tarjeta_id": "tarjetas_produccion"},
    "inv_tqtr_bom": {"producto_id": "inv_tqtr_productos", "componente_id": "inv_tqtr_componentes"},
    "inv_tqtr_costos": {"componente_id": "inv_tqtr_componentes"},
    "inv_tqtr_pedidos": {"componente_id": "inv_tqtr_componentes", "movimiento_id": "inv_tqtr_movimientos"},
    "inv_tqtr_consumo_base": {"tarjeta_id": "tarjetas_produccion"},
    "inv_tqtr_consumos": {"tarjeta_id": "tarjetas_produccion", "lote_id": "lotes_mensuales",
                          "componente_id": "inv_tqtr_componentes", "costo_id": "inv_tqtr_costos"},
    "inv_tqtr_tarjetas_borradas": {"tarjeta_id": "tarjetas_produccion", "lote_id": "lotes_mensuales"},
    "esp32_unit_keys": _PCB, "esp32_ota_jobs": dict(_PCB, firmware="esp32_firmwares"), "r2_enrollments": _PCB,
    "r2_programming_attempts": dict(_PCB, station="stm32_stations"), "r2_programming_state": _PCB,
    "stm32_jobs": dict(_PCB, station="stm32_stations"),
    "tqt_test_runs": {"station": "stm32_stations", "requested_card": "tarjetas_produccion", "tarjeta_id": "tarjetas_produccion"},
    "tqt_test_events": {"run": "tqt_test_runs"},
    "tqt_resistencia": {"station": "stm32_stations", "tarjeta_id": "tarjetas_produccion"},
    "tqt_resistencia_ciclos": {"campana": "tqt_resistencia", "run": "tqt_test_runs"},
}
# Historial que se conserva aunque ya no exista la placa o tarjeta a la que apunta.
HISTORIAL = {(t, c) for t, r in REFS.items() for c in r if t.endswith("_eventos") or t in (
    "escaneos", "validaciones_ble", "costeo_consumos", "costeo_pcb_tarjeta", "inv_tqtr_consumos", "inv_tqtr_consumo_base",
    "inv_tqtr_tarjetas_borradas", "skytec_candados", "dymo_cable_r3_hechas", "esp32_ota_jobs", "r2_enrollments",
    "r2_programming_attempts", "r2_programming_state", "stm32_jobs")} | {("tarjetas_produccion", "no_sirve_pcb_id"),
                                                                         ("inv_tqtr_pedidos", "movimiento_id")}
# Cambian solas: no cuentan como edición de nadie.
VOLATILES = {"updated_at", "actualizado_en", "actualizado_por", "updated", "actualizado", "impresiones", "ultima_impresion", "last_seen"}
# Numeración que asigna la persona o la web: el mismo número puede ser OTRA cosa. Solo es la misma si coincide todo esto.
MISMA_SI = {"activos": ("numero", "nombre", "categoria", "marca", "modelo", "serie"),
            "tarjetas_produccion": ("lote_id", "id_tarjeta_num", "pcb_r1_id", "pcb_r2_id", "pcb_r3_id"),
            "antijammer_parejas": ("numero", "rx_id", "tx_id"), "caiquen_parejas": ("serie", "pcb_id"),
            "caiquen_212_sueltos": ("serie", "creado_en"), "tqt_devoluciones": ("tarjeta_id", "recibida_en")}
EN_CURSO = {"tqt_test_runs": ("state", ("queued", "running")), "stm32_jobs": ("state", ("queued", "running")),
            "tqt_resistencia": ("estado", ("activa", "pausada"))}
SECRETAS = {"secret", "hash", "token_hash", "image", "payload", "report", "data", "result", "source", "identity"}


# ------------------------------------------------------------------ utilidades
def abrir(ruta, solo_lectura=True):
    p = Path(ruta).resolve()
    if not p.is_file():
        raise SystemExit(f"No existe {p}")
    c = sqlite3.connect(p.as_uri() + ("?mode=ro" if solo_lectura else "?mode=rw"), uri=True, isolation_level=None, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def q(n):
    return '"' + n.replace('"', '""') + '"'


def tablas(c):
    return [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]


def columnas(c, t):
    return [r[1] for r in c.execute(f"PRAGMA table_info({q(t)})")]


def pk(c, t):
    return tuple(r[1] for r in sorted((r for r in c.execute(f"PRAGMA table_info({q(t)})") if r[5]), key=lambda r: r[5]))


def clave_de(c, t):
    return CLAVE_LOGICA.get(t) or pk(c, t)


def id_propio(c, t):
    """«id» si la tabla lo genera sola (se puede renumerar); si no, None."""
    r = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
    return "id" if r and "AUTOINCREMENT" in r[0].upper() else None


def a_json(fila):
    return json.dumps({k: {"b64": base64.b64encode(v).decode()} if isinstance(v, bytes) else v for k, v in fila.items()},
                      ensure_ascii=False)


def de_json(s):
    if s is None:
        return None
    return {k: base64.b64decode(v["b64"]) if isinstance(v, dict) else v for k, v in json.loads(s).items()}


def huella(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def copiar(origen, destino):
    destino = Path(destino)
    if destino.exists():
        raise SystemExit(f"Ya existe {destino}; no se sobrescribe.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    d = sqlite3.connect(destino)
    origen.backup(d)
    d.execute("PRAGMA journal_mode=DELETE")
    ok = d.execute("PRAGMA quick_check").fetchone()[0]
    d.close()
    if ok != "ok":
        raise SystemExit(f"La copia {destino} no pasó quick_check: {ok}")
    return huella(destino)


def tabla_ref(t, col, fila):
    r = REFS.get(t, {}).get(col)
    return f"{fila['modulo']}_pcb" if r == "{modulo}" else r


def incongruencias(c):
    """Pares que la web siempre mantiene de acuerdo; la fusión no debe crear ninguno nuevo."""
    out = set()
    for col in ("pcb_r1_id", "pcb_r2_id", "pcb_r3_id"):
        for r in c.execute(f"SELECT t.id, p.id FROM tarjetas_produccion t JOIN pcb_inventario p ON p.id=t.{col} WHERE p.estado_ciclo<>'ASIGNADA'"):
            out.add(("placa_en_tarjeta_sin_asignar", r[0], r[1]))
    for r in c.execute("SELECT id FROM pcb_inventario p WHERE estado_ciclo='ASIGNADA' AND NOT EXISTS("
                       "SELECT 1 FROM tarjetas_produccion t WHERE p.id IN (t.pcb_r1_id,t.pcb_r2_id,t.pcb_r3_id))"):
        out.add(("placa_asignada_sin_tarjeta", None, r[0]))
    if {"caiquen_212_sueltos", "caiquen_parejas"} <= set(tablas(c)):
        for r in c.execute("SELECT serie FROM caiquen_212_sueltos WHERE serie IN (SELECT serie FROM caiquen_parejas)"):
            out.add(("caiquen_212_suelto_y_en_pareja", None, r[0]))
    return out


# ------------------------------------------------------------------ preparar / exportar
def preparar(ruta, base):
    if Path(base).exists():
        raise SystemExit(f"Ya existe {base}; no se sobrescribe.")
    c = abrir(ruta, False)
    c.execute("BEGIN IMMEDIATE")
    try:
        n = 0
        for t in tablas(c):
            if not id_propio(c, t):
                continue
            seq = c.execute("SELECT seq FROM sqlite_sequence WHERE name=?", (t,)).fetchone()
            if seq is None:
                c.execute("INSERT INTO sqlite_sequence(name,seq) VALUES(?,?)", (t, DESFASE)); n += 1
            elif seq[0] < DESFASE:
                c.execute("UPDATE sqlite_sequence SET seq=? WHERE name=?", (DESFASE, t)); n += 1
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise
    h = copiar(c, base)
    c.close()
    return {"tablas_con_id_alto": n, "base": str(base), "sha256": h}


def _filas(c, t, clave):
    return {tuple(r[k] for k in clave): dict(r) for r in c.execute(f"SELECT * FROM {q(t)}")}


def exportar(base, local, paquete):
    paquete = Path(paquete)
    if paquete.exists():
        raise SystemExit(f"Ya existe {paquete}; no se sobrescribe.")
    b, l = abrir(base), abrir(local)
    l.execute("BEGIN")   # una sola instantánea aunque la web siga abierta
    desconocidas = sorted(set(tablas(l)) - set(ORDEN) - EXCLUIDAS)
    if desconocidas:
        raise SystemExit("Tablas sin regla de fusión (agrégalas a la herramienta antes de exportar): " + ", ".join(desconocidas))
    tb, tl = set(tablas(b)), set(tablas(l))
    ops, estaciones = [], {}
    for t in [t for t in ORDEN if t in tl]:
        clave = clave_de(l, t)
        if t in SOLO_ALTAS:
            vistas = {tuple(r) for r in b.execute(f"SELECT {','.join(map(q, clave))} FROM {q(t)}")} if t in tb else set()
            ops += [(t, "I", None, dict(r)) for r in l.execute(f"SELECT * FROM {q(t)}") if tuple(r[k] for k in clave) not in vistas]
            continue
        fb = _filas(b, t, clave) if t in tb else {}
        fl = _filas(l, t, clave)
        ajenas = VOLATILES | ({"id"} if t in CLAVE_LOGICA else set())
        for k, r in fl.items():
            if k not in fb:
                ops.append((t, "I", None, r))
            elif any(r[x] != fb[k].get(x, r[x]) for x in r if x not in ajenas):
                ops.append((t, "U", {x: fb[k].get(x, r[x]) for x in r}, r))
        ops += [(t, "D", r, None) for k, r in fb.items() if k not in fl]
    for t, _, _, r in ops:
        for col, rt in REFS.get(t, {}).items():
            if r and rt == "stm32_stations" and r[col] and r[col] not in estaciones:
                e = l.execute("SELECT name, owner FROM stm32_stations WHERE id=?", (r[col],)).fetchone()
                if e:
                    estaciones[r[col]] = {"name": e["name"], "owner": e["owner"]}
    ub = {r[0] for r in b.execute("SELECT email FROM usuarios")} if "usuarios" in tb else set()
    ul = {r[0] for r in l.execute("SELECT email FROM usuarios")} if "usuarios" in tl else set()
    meta = {"formato": FORMATO, "id": uuid.uuid4().hex, "creado": time.strftime("%Y-%m-%d %H:%M:%S"),
            "base_sha256": huella(base), "estaciones": estaciones,
            "columnas": {t: columnas(l, t) for t in {o[0] for o in ops}},
            "incongruencias_local": sorted(map(list, incongruencias(l)), key=str), "usuarios_nuevos_no_incluidos": sorted(ul - ub)}
    l.execute("COMMIT"); l.close(); b.close()
    paquete.parent.mkdir(parents=True, exist_ok=True)
    p = sqlite3.connect(paquete)
    p.execute("CREATE TABLE meta(clave TEXT PRIMARY KEY, valor TEXT NOT NULL)")
    p.execute("CREATE TABLE cambios(n INTEGER PRIMARY KEY, tabla TEXT NOT NULL, op TEXT NOT NULL, base TEXT, local TEXT)")
    p.execute("INSERT INTO meta VALUES('meta',?)", (json.dumps(meta, ensure_ascii=False),))
    p.executemany("INSERT INTO cambios(tabla,op,base,local) VALUES(?,?,?,?)",
                  [(t, op, a_json(x) if x else None, a_json(y) if y else None) for t, op, x, y in ops])
    p.commit(); p.close()
    res = {}
    for t, op, *_ in ops:
        res.setdefault(t, {"I": 0, "U": 0, "D": 0})[op] += 1
    return {"id": meta["id"], "cambios": len(ops), "por_tabla": res, "sha256": huella(paquete),
            "usuarios_nuevos_no_incluidos": meta["usuarios_nuevos_no_incluidos"]}


def leer_paquete(ruta):
    p = abrir(ruta)
    meta = json.loads(p.execute("SELECT valor FROM meta WHERE clave='meta'").fetchone()[0])
    if meta["formato"] != FORMATO:
        raise SystemExit("El paquete es de otra versión de la herramienta.")
    ops = [dict(n=r["n"], t=r["tabla"], op=r["op"], base=de_json(r["base"]), local=de_json(r["local"]))
           for r in p.execute("SELECT * FROM cambios ORDER BY n")]
    p.close()
    return meta, ops


# ------------------------------------------------------------------ aplicar
class Retener(Exception):
    """El cambio no entra: producción se queda como estaba y va al reporte."""

    def __init__(self, m, **extra):
        super().__init__(m); self.extra = extra


class Ocupado(Retener):
    """Choca con un valor único; puede liberarse al aplicar otro cambio de la misma tabla."""


class Fusion:
    """Una pasada completa sobre `c` (dentro de una transacción). `forzados`: operaciones que se retienen de antemano."""

    def __init__(self, c, meta, ops, forzados):
        self.c, self.meta, self.ops, self.forzados = c, meta, ops, forzados
        self.mapa, self.fuera, self.borrado_retenido = {}, {}, {}
        self.hechos, self.retenidos, self.info = {}, {}, {}      # hechos/retenidos: n -> dict
        self.usan = {}
        for o in ops:
            self.usan.setdefault(o["t"], []).append(o)
        for t in self.usan:
            idx = []
            for r in c.execute(f"PRAGMA index_list({q(t)})").fetchall():
                if r[2]:
                    cols = [x[2] for x in c.execute(f"PRAGMA index_info({q(r[1])})")]
                    sql = c.execute("SELECT sql FROM sqlite_master WHERE name=?", (r[1],)).fetchone()
                    s = (sql[0] if sql else None) or ""
                    pos = s.upper().find(" WHERE ")
                    idx.append((cols, s[pos + 7:] if pos >= 0 else None, r[3]))
            self.info[t] = {"clave": clave_de(c, t), "id": id_propio(c, t), "unicos": idx, "pk": pk(c, t)}

    def retener(self, o, motivo, **extra):
        self.retenidos[o["n"]] = dict(motivo=motivo, **extra)
        destino = {"I": self.fuera, "D": self.borrado_retenido}.get(o["op"])
        if destino is not None:
            destino.setdefault(o["t"], set()).add(self.ident(o["t"], o["local"] or o["base"]))

    def ident(self, t, f):
        k = self.info[t]["pk"]
        return f[k[0]] if len(k) == 1 else tuple(f[x] for x in k)

    def buscar(self, t, cols, vals):
        r = self.c.execute(f"SELECT * FROM {q(t)} WHERE " + " AND ".join(f"{q(x)} IS ?" for x in cols), vals).fetchone()
        return dict(r) if r else None

    def existe(self, t, i):
        return self.c.execute(f"SELECT 1 FROM {q(t)} WHERE id=?", (i,)).fetchone() is not None

    def traducir(self, t, f, cols=None):
        """Copia de la fila con los ID del destino; lanza Retener si apunta a algo que no entró."""
        f2 = dict(f)
        for col in REFS.get(t, {}):
            v = f.get(col)
            if v is None or (cols is not None and col not in cols):
                continue
            rt = tabla_ref(t, col, f)
            if v in self.fuera.get(rt, ()):
                raise Retener(f"depende de {rt} {v}, que quedó por revisar")
            v = f2[col] = self.mapa.get(rt, {}).get(v, v)
            if rt == "stm32_stations":
                self.estacion(v)
            elif (t, col) not in HISTORIAL and not self.existe(rt, v):
                raise Retener(f"{rt} {v} ya no existe en producción")
        return f2

    def estacion(self, sid):
        """El agente local no pasa a producción; solo su nombre, revocado, para que las pruebas conserven de dónde salieron."""
        if self.existe("stm32_stations", sid):
            return
        e = self.meta["estaciones"].get(sid) or {"name": "Contingencia local", "owner": ""}
        fila = {"id": sid, "name": e["name"], "owner": e["owner"], "last_seen": 0, "revoked_at": time.time(),
                "revoked_by": "contingencia", "token_hash": "contingencia:" + sid}
        cols = [x for x in fila if x in columnas(self.c, "stm32_stations")]
        self.c.execute(f"INSERT INTO stm32_stations({','.join(cols)}) VALUES({','.join('?' * len(cols))})", [fila[x] for x in cols])

    def coincidencias(self, t, f):
        """Filas del destino que chocarían por un valor único (sin contar el id automático)."""
        inf, out = self.info[t], {}
        grupos = [(cols, pred) for cols, pred, _ in inf["unicos"]]
        if not inf["id"]:
            grupos.append((list(inf["pk"]), None))
        for cols, pred in grupos:
            if any(f.get(x) is None for x in cols):
                continue
            if pred:   # índice parcial: solo choca si la fila nueva también entra en él
                sel = ",".join(f"? AS {q(k)}" for k in f)
                if not self.c.execute(f"SELECT 1 FROM (SELECT {sel}) WHERE {pred}", list(f.values())).fetchone():
                    continue
            w = " AND ".join(f"{q(x)}=?" for x in cols) + (f" AND ({pred})" if pred else "")
            for r in self.c.execute(f"SELECT * FROM {q(t)} WHERE {w}", [f[x] for x in cols]):
                out[self.ident(t, r)] = dict(r)
        return list(out.values())

    def misma(self, t, f, r):
        if t in MISMA_SI:
            return all(f[x] == r[x] for x in MISMA_SI[t]) and (
                t != "tarjetas_produccion" or any(f[x] is not None for x in ("pcb_r1_id", "pcb_r2_id", "pcb_r3_id")))
        cols = {x for cs, _, origen in self.info[t]["unicos"] if origen != "pk" for x in cs}
        return all(f[x] == r[x] for x in cols if f.get(x) is not None and r.get(x) is not None)

    def correr(self):
        borrar = [o for t in ORDEN for o in self.usan.get(t, ()) if o["op"] == "D" and self.revisar_borrado(o)]
        for o in reversed(borrar):   # hijos primero
            clave = self.info[o["t"]]["clave"]
            self.c.execute(f"DELETE FROM {q(o['t'])} WHERE " + " AND ".join(f"{q(x)} IS ?" for x in clave), [o["base"][x] for x in clave])
            self.hechos[o["n"]] = {"accion": "borrada"}
        for t in ORDEN:
            cola = sorted((o for o in self.usan.get(t, ()) if o["op"] != "D"), key=lambda o: o["op"] == "I")
            while cola:   # un cambio puede liberar el valor único que otro necesita
                otra = []
                for o in cola:
                    try:
                        (self.cambiar if o["op"] == "U" else self.insertar)(o)
                    except Ocupado as e:
                        otra.append((o, e))
                    except Retener as e:
                        self.retener(o, str(e), **e.extra)
                if len(otra) == len(cola):
                    for o, e in otra:
                        self.retener(o, str(e), **e.extra)
                    break
                cola = [o for o, _ in otra]

    def revisar_borrado(self, o):
        t, f, inf = o["t"], o["base"], self.info[o["t"]]
        if o["n"] in self.forzados:
            self.retener(o, self.forzados[o["n"]]); return False
        r = self.buscar(t, inf["clave"], [f[x] for x in inf["clave"]])
        if r is None:
            self.hechos[o["n"]] = {"accion": "ya no estaba"}; return False
        cambiadas = [x for x in f if x in r and x not in VOLATILES and x != "id" and r[x] != f[x]]
        if cambiadas:
            self.retener(o, "se borró en local, pero producción la modificó: se conserva", columnas=cambiadas, produccion=r); return False
        for col in REFS.get(t, {}):
            if f.get(col) in self.borrado_retenido.get(tabla_ref(t, col, f), ()):
                self.retener(o, "pertenece a un registro que se conserva"); return False
        for ct, refs in REFS.items() if "id" in f else ():
            for col, rt in refs.items():
                if rt != t or (ct, col) in HISTORIAL or not columnas(self.c, ct):
                    continue
                k = clave_de(self.c, ct)
                sueltan = {tuple(x["base"][y] for y in k) for x in self.usan.get(ct, ())
                           if x["op"] == "D" or (x["op"] == "U" and x["local"][col] != f["id"])}
                for h in self.c.execute(f"SELECT {','.join(map(q, k))} FROM {q(ct)} WHERE {q(col)}=?", (f["id"],)):
                    if tuple(h) not in sueltan:
                        self.retener(o, f"se borró en local, pero producción la usa en {ct}: se conserva"); return False
        return True

    def cambiar(self, o):
        t, b, l, clave = o["t"], o["base"], o["local"], self.info[o["t"]]["clave"]
        if o["n"] in self.forzados:
            raise Retener(self.forzados[o["n"]])
        r = self.buscar(t, clave, [b[x] for x in clave])
        if r is None:
            raise Retener("se editó en local, pero ya no existe en producción")
        propias = [x for x in l if x not in VOLATILES and x != "id" and l[x] != b[x]]
        for col in REFS.get(t, {}):
            if col in propias and b[col] in self.borrado_retenido.get(tabla_ref(t, col, b), ()):
                raise Retener("pertenece a un registro que se conserva")
        n = self.traducir(t, l, propias)
        prod = [x for x in b if x not in VOLATILES and x != "id" and r[x] != b[x]]
        choque = [x for x in propias if x in prod and r[x] != n[x]]
        if choque:
            raise Retener("editada en los dos lados: se conserva la de producción", columnas=choque, produccion=r)
        poner = [x for x in propias if r[x] != n[x]]
        if not poner:
            self.hechos[o["n"]] = {"accion": "ya estaba igual"}; return
        vol = [x for x in l if x in VOLATILES and l[x] is not None and l[x] != b[x] and (
            r[x] is None or (type(r[x]) is type(l[x]) and l[x] > r[x]))]
        try:
            self.c.execute(f"UPDATE {q(t)} SET {','.join(q(x) + '=?' for x in poner + vol)} WHERE " + " AND ".join(f"{q(x)} IS ?" for x in clave),
                           [n[x] for x in poner + vol] + [b[x] for x in clave])
        except sqlite3.IntegrityError as e:
            raise Ocupado(f"el dato ya lo usa otro registro de producción ({e})", columnas=poner, produccion=r)
        self.hechos[o["n"]] = {"accion": "combinada" if prod else "actualizada", "columnas": poner, "produccion_conservada": prod}

    def insertar(self, o):
        t, l, inf = o["t"], o["local"], self.info[o["t"]]
        if o["n"] in self.forzados:
            raise Retener(self.forzados[o["n"]])
        if t in EN_CURSO and l[EN_CURSO[t][0]] in EN_CURSO[t][1]:
            raise Retener("seguía en curso al exportar")
        n = self.traducir(t, l)
        iguales = self.coincidencias(t, n)
        if iguales:
            r = iguales[0]
            if len(iguales) > 1 or not self.misma(t, n, r):
                raise Ocupado("mismo número o serie que otro registro de producción", produccion=r)
            if len(inf["pk"]) == 1:
                self.mapa.setdefault(t, {})[self.ident(t, l)] = self.ident(t, r)
            dif = [x for x in n if x not in VOLATILES and x != "id" and r[x] != n[x]]
            self.hechos[o["n"]] = {"accion": "ya existía", **({"columnas": dif, "produccion": r, "revisar": True} if dif else {})}
            return
        if inf["id"] and self.existe(t, l["id"]):
            n.pop("id")
        try:
            cur = self.c.execute(f"INSERT INTO {q(t)}({','.join(map(q, n))}) VALUES({','.join('?' * len(n))})", list(n.values()))
        except sqlite3.IntegrityError as e:
            raise Retener(f"producción no la admite ({e})")
        if inf["id"] and cur.lastrowid != l["id"]:
            self.mapa.setdefault(t, {})[l["id"]] = cur.lastrowid
        self.hechos[o["n"]] = {"accion": "agregada"}

    def por_congruencia(self, antes):
        """Operaciones que deben ir juntas: si una mitad no entró, tampoco entra la otra."""
        inv = {t: {v: k for k, v in m.items()} for t, m in self.mapa.items()}
        loc = {tuple(x) for x in self.meta["incongruencias_local"]}
        nuevas, motivo = {}, "la otra mitad del cambio (placa y tarjeta, o Caiquén 212 y pareja) quedó por revisar"
        vivos = [o for o in self.ops if o["n"] not in self.retenidos and o["t"] in (
            "pcb_inventario", "tarjetas_produccion", "caiquen_212_sueltos", "caiquen_parejas")]
        for tipo, tid, x in incongruencias(self.c) - antes:
            lt, lx = inv.get("tarjetas_produccion", {}).get(tid, tid), inv.get("pcb_inventario", {}).get(x, x)
            if (tipo, lt, lx) in loc:
                continue
            for o in vivos:
                filas = [y for y in (o["base"], o["local"]) if y]
                if tipo == "caiquen_212_suelto_y_en_pareja":
                    toca = o["t"].startswith("caiquen") and any(y["serie"] == x for y in filas)
                elif o["t"] == "pcb_inventario":
                    toca = filas[0]["id"] == lx
                else:
                    toca = o["t"] == "tarjetas_produccion" and (filas[0]["id"] == lt or any(
                        lx in (y["pcb_r1_id"], y["pcb_r2_id"], y["pcb_r3_id"]) for y in filas))
                if toca:
                    nuevas[o["n"]] = motivo
        fuera = {(o["local"] or o["base"])["serie"] for o in self.usan.get("caiquen_parejas", ()) if o["n"] in self.retenidos}
        for o in vivos:   # el 212 sale de «sueltos» solo si su pareja entró (y al revés al deshacer)
            if o["t"] == "caiquen_212_sueltos" and (o["local"] or o["base"])["serie"] in fuera:
                nuevas[o["n"]] = motivo
        return nuevas


def _llaves_rotas(c):
    return {tuple(r) for r in c.execute("PRAGMA foreign_key_check")}


def aplicar(paquete, ruta, reporte, de_verdad=False, respaldo=None):
    meta, ops = leer_paquete(paquete)
    if de_verdad and not respaldo:
        raise SystemExit("--aplicar exige --respaldo <archivo nuevo>.")
    c = abrir(ruta, False)
    try:
        marca = MARCA + meta["id"]
        if c.execute("SELECT 1 FROM ajustes WHERE clave=?", (marca,)).fetchone():
            raise SystemExit("Este paquete ya se aplicó en esta base. No se hizo nada.")
        faltan = [f"{t}.{x}" for t, cols in meta["columnas"].items() for x in cols if x not in columnas(c, t)]
        if faltan:
            raise SystemExit("A la base destino le faltan columnas; despliega primero la versión de la web local y corre sus migraciones: "
                             + ", ".join(sorted(faltan)[:20]))
        res_h = copiar(c, respaldo) if de_verdad else None
        c.execute("PRAGMA foreign_keys=OFF")
        c.execute("BEGIN IMMEDIATE")
        antes, rotas = incongruencias(c), _llaves_rotas(c)
        conteo = {t: c.execute(f"SELECT COUNT(*) FROM {q(t)}").fetchone()[0] for t in ORDEN if columnas(c, t)}
        disp = [tuple(r) for r in c.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger'")]
        for nombre, _ in disp:   # los datos ya traen su efecto; se restauran al final de la misma transacción
            c.execute(f"DROP TRIGGER {q(nombre)}")
        forzados = {}
        while True:   # cada vuelta retiene al menos una operación más: termina
            c.execute("SAVEPOINT pasada")
            f = Fusion(c, meta, ops, forzados)
            f.correr()
            nuevas = f.por_congruencia(antes)
            if not nuevas:
                c.execute("RELEASE pasada")
                break
            forzados.update(nuevas)
            c.execute("ROLLBACK TO pasada"); c.execute("RELEASE pasada")
        for _, sql in disp:
            c.execute(sql)
        mal = _llaves_rotas(c) - rotas
        if mal:
            raise SystemExit(f"La fusión dejaría {len(mal)} referencias rotas; no se cambió nada: {sorted(mal, key=str)[:5]}")
        for t, n in conteo.items():
            suma = sum({"agregada": 1, "borrada": -1}.get(f.hechos.get(o["n"], {}).get("accion"), 0) for o in f.usan.get(t, ()))
            if c.execute(f"SELECT COUNT(*) FROM {q(t)}").fetchone()[0] != n + suma:
                raise SystemExit(f"El conteo de {t} no cuadra; no se cambió nada.")
        rep = informe(meta, ops, f, de_verdad)
        rep["incongruencias_nuevas"] = len(incongruencias(c) - antes)
        rep["respaldo"] = {"archivo": str(respaldo), "sha256": res_h} if de_verdad else None
        if de_verdad:
            c.execute("INSERT INTO ajustes(clave,valor,updated_at) VALUES(?,?,datetime('now'))", (marca, json.dumps(rep["resumen"])))
            c.execute("COMMIT")
        else:
            c.execute("ROLLBACK")
    finally:
        if c.in_transaction:
            c.execute("ROLLBACK")
        c.close()
    escribir_informe(rep, reporte)
    return rep


# ------------------------------------------------------------------ informe
def visible(f):
    return {k: ("(oculto)" if k in SECRETAS and v is not None else v) for k, v in f.items()} if f else None


NOMBRE = ("nombre", "id_tarjeta_num", "numero", "serie", "descripcion", "codigo", "evento", "accion")


def titulo(o):
    f = o["local"] or o["base"]
    return next((f"{k} {f[k]}" for k in NOMBRE if f.get(k) not in (None, "")), "") or str({k: f[k] for k in list(f)[:2] if k not in SECRETAS})


def informe(meta, ops, f, de_verdad):
    resumen, revisar, combinadas = {}, [], []
    for o in ops:
        h, r = f.hechos.get(o["n"]), f.retenidos.get(o["n"])
        a = "por revisar" if r else h["accion"]
        cuenta = resumen.setdefault(o["t"], {})
        cuenta[a] = cuenta.get(a, 0) + 1
        d = r or h
        if r or h.get("revisar"):
            motivo = r["motivo"] if r else "se dio de alta en los dos lados con datos distintos: se conserva la de producción"
            revisar.append({"tabla": o["t"], "que": titulo(o), "op": {"I": "alta", "U": "edición", "D": "borrado"}[o["op"]], "motivo": motivo,
                            "critico": o["t"] == "esp32_unit_keys", "columnas": d.get("columnas"),
                            "local": visible(o["local"]), "base": visible(o["base"]), "produccion": visible(d.get("produccion"))})
        elif h["accion"] == "combinada":
            combinadas.append({"tabla": o["t"], "que": titulo(o), "de_local": h["columnas"], "de_produccion": h["produccion_conservada"]})
    return {"paquete": meta["id"], "exportado": meta["creado"], "modo": "APLICADO" if de_verdad else "SIMULACIÓN (nada se guardó)",
            "resumen": resumen, "por_revisar": revisar, "combinadas": combinadas,
            "usuarios_nuevos_no_incluidos": meta["usuarios_nuevos_no_incluidos"]}


def escribir_informe(rep, carpeta):
    d = Path(carpeta); d.mkdir(parents=True, exist_ok=True)
    (d / "reporte.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    L = [f"# Fusión de contingencia: {rep['modo']}", "", f"Paquete `{rep['paquete']}`, exportado {rep['exportado']}.", "",
         "| Tabla | Resultado |", "| --- | --- |"]
    L += [f"| {t} | " + ", ".join(f"{k}: {v}" for k, v in r.items()) + " |" for t, r in rep["resumen"].items()]
    L += ["", f"## Por revisar a mano ({len(rep['por_revisar'])})", "", "Producción quedó como estaba en estos casos."]
    L += [f"- {'**CRÍTICO (clave OTA de la placa)** ' if x['critico'] else ''}{x['tabla']}, {x['op']}, {x['que']}: {x['motivo']}"
          + (f" (datos: {', '.join(x['columnas'])})" if x["columnas"] else "") for x in rep["por_revisar"]]
    L += ["", f"## Combinadas ({len(rep['combinadas'])})", "", "Cada lado cambió datos distintos del mismo registro; se conservaron ambos."]
    L += [f"- {x['tabla']}, {x['que']}: local {', '.join(x['de_local'])}; producción {', '.join(x['de_produccion'])}" for x in rep["combinadas"]]
    if rep["usuarios_nuevos_no_incluidos"]:
        L += ["", "Cuentas creadas en local que no se copiaron: " + ", ".join(rep["usuarios_nuevos_no_incluidos"])]
    (d / "reporte.md").write_text("\n".join(L) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ verificar (independiente de la fusión)
def verificar(paquete, antes, despues):
    """Compara producción antes y después: todo lo que cambió debe venir del paquete y ningún dato que producción editó se pierde."""
    meta, ops = leer_paquete(paquete)
    a, d = abrir(antes), abrir(despues)
    fallos = []
    if not d.execute("SELECT 1 FROM ajustes WHERE clave=?", (MARCA + meta["id"],)).fetchone():
        fallos.append("El paquete no consta como aplicado.")
    for t in tablas(a):
        k = clave_de(a, t) or tuple(columnas(a, t))
        fa = {i: (hash(tuple(r.values())) if t in SOLO_ALTAS else r) for i, r in _filas(a, t, k).items()}
        fd = {i: (hash(tuple(r.values())) if t in SOLO_ALTAS else r) for i, r in _filas(d, t, k).items()}
        edit = {tuple(o["base"][x] for x in k): o for o in ops if o["t"] == t and o["op"] in "UD"}
        for i, r in fa.items():
            o = edit.get(i)
            if i not in fd:
                if not o or o["op"] != "D" or any(r[x] != o["base"].get(x, r[x]) for x in r if x not in VOLATILES and x != "id"):
                    fallos.append(f"{t} {i}: desapareció sin que el paquete lo pidiera")
            elif fd[i] != r:
                if t in SOLO_ALTAS:
                    fallos.append(f"{t} {i}: se alteró"); continue
                dif = [x for x in r if fd[i][x] != r[x] and x not in VOLATILES]
                if not o or o["op"] != "U":
                    fallos.append(f"{t} {i}: cambió sin que el paquete lo pidiera ({', '.join(dif)})")
                elif [x for x in dif if r[x] != o["base"].get(x, r[x])]:
                    fallos.append(f"{t} {i}: se pisó un dato que producción había editado")
        nuevas = len(set(fd) - set(fa))
        altas = sum(1 for o in ops if o["t"] == t and o["op"] == "I")
        if t not in EXCLUIDAS and nuevas > altas:
            fallos.append(f"{t}: hay {nuevas} filas nuevas y el paquete solo trae {altas}")
    if d.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        fallos.append("integrity_check no dio ok")
    if _llaves_rotas(d) - _llaves_rotas(a):
        fallos.append("hay referencias rotas nuevas")
    a.close(); d.close()
    return fallos


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    for cmd, req in (("preparar", "db base"), ("exportar", "base local paquete"), ("aplicar", "paquete db reporte"), ("verificar", "paquete antes despues")):
        x = s.add_parser(cmd)
        for r in req.split():
            x.add_argument("--" + r, required=True)
        if cmd == "aplicar":
            x.add_argument("--aplicar", action="store_true"); x.add_argument("--respaldo")
    a = p.parse_args(argv)
    if a.cmd == "preparar":
        r = preparar(a.db, a.base)
    elif a.cmd == "exportar":
        r = exportar(a.base, a.local, a.paquete)
    elif a.cmd == "aplicar":
        rep = aplicar(a.paquete, a.db, a.reporte, a.aplicar, a.respaldo)
        r = {"modo": rep["modo"], "resumen": rep["resumen"], "por_revisar": len(rep["por_revisar"]), "combinadas": len(rep["combinadas"]),
             "incongruencias_nuevas": rep["incongruencias_nuevas"], "respaldo": rep["respaldo"], "reporte": str(Path(a.reporte) / "reporte.md")}
    else:
        fallos = verificar(a.paquete, a.antes, a.despues)
        print("VERIFICACIÓN OK" if not fallos else f"VERIFICACIÓN CON {len(fallos)} FALLOS:\n- " + "\n- ".join(fallos[:50]))
        return 1 if fallos else 0
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
