"""Acceso y operaciones de base de datos SQLite nativa para Escaner TQT (esquema v2).

Modelo v2 (docs/SPEC_v2.md): inventario GLOBAL de PCB (`pcb_inventario`) y tarjetas de producción por lote
con tres ranuras (R1/R2/R3) que apuntan a ese inventario. Nombres y MAC de una tarjeta se DERIVAN de sus PCB.
Las operaciones del inventario viven en `app/database/inventario.py`.
"""
import logging
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple

from app.config import settings
from app.database.models import (
    DDL_PCB_INVENTARIO,
    FIRMWARE_CATALOGO_INICIAL,
    ESTADOS_GENERALES,
    ETAPA_KEYS,
    MESES_ES,
    SCHEMA,
    SCHEMA_LEGACY,
    VERSION_DEFAULT,
    ddl_tarjetas,
    derivar_estado_general,
    estado_pcb_desde_prueba,
    extract_mac,
    normalizar_estado_prueba,
    normalizar_etapa,
    normalize_mac,
    parse_tarjeta_code,
)

logger = logging.getLogger(__name__)

# Avisos generados por la migración (p. ej. MACs duplicadas heredadas que no se pudieron conservar)
MIGRATION_WARNINGS: List[str] = []


class ConflictoError(ValueError):
    """Regla de negocio violada por el estado actual de los datos (duplicado, ocupado...): HTTP 409."""


class NoEncontradoError(LookupError):
    """El registro pedido no existe: HTTP 404."""


# ============================================================================
# Conexión y transacciones
# ============================================================================
def connect(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Conexión SQLite en autocommit (isolation_level=None) con WAL y timeout de 10s.
    Las transacciones se abren de forma explícita con get_db()/transaction()."""
    target_path = str(db_path or settings.DB_PATH)
    conn = sqlite3.connect(target_path, timeout=settings.SQLITE_TIMEOUT, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 10000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Alias para connect()."""
    return connect(db_path)


def _commit(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:
        conn.execute("COMMIT")


def _rollback(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:
        conn.execute("ROLLBACK")


@contextmanager
def get_db(db_path: Optional[Path] = None) -> Generator[sqlite3.Connection, None, None]:
    """Transacción atómica (BEGIN diferido) con commit/rollback seguro."""
    conn = connect(db_path)
    try:
        conn.execute("BEGIN")
        yield conn
        _commit(conn)
    except BaseException:
        _rollback(conn)
        raise
    finally:
        conn.close()


@contextmanager
def get_conn(db_path: Optional[Path] = None) -> Generator[sqlite3.Connection, None, None]:
    """Alias para get_db()."""
    with get_db(db_path) as conn:
        yield conn


@contextmanager
def transaction(db_path: Optional[Path] = None) -> Generator[sqlite3.Connection, None, None]:
    """BEGIN IMMEDIATE: toma el candado de escritura al inicio, de modo que dos celulares
    no puedan registrar la misma PCB/MAC en paralelo (el segundo espera y luego ve el duplicado)."""
    conn = connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        _commit(conn)
    except BaseException:
        _rollback(conn)
        raise
    finally:
        conn.close()


def nombre_lote(anio: int, mes: int) -> str:
    """Devuelve el nombre legible de un lote mensual (ej. 'Septiembre 2026')."""
    return f"{MESES_ES[mes - 1]} {anio}"


# v1.3.44: un lote puede ser de un MES, una SEMANA (ISO, empieza en lunes) o un DÍA. `anio`/`mes` siguen llenos con el
# mes de la fecha de inicio para que reportes y filtros por mes funcionen igual; `codigo_lote` sigue siendo único.
TIPOS_LOTE = ("mes", "semana", "dia")
_MES_CORTO = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def normalizar_lote(tipo: Optional[str] = None, fecha_inicio: Optional[str] = None,
                    anio: Optional[int] = None, mes: Optional[int] = None) -> Dict[str, Any]:
    """Devuelve {tipo_lote, fecha_inicio, anio, mes, codigo_lote}. Mes: '2026-09' (inicio día 1); semana: '2026-S40'
    (inicio en el lunes de esa semana ISO); día: '2026-09-15'. ValueError si los datos no alcanzan o son inválidos."""
    from datetime import date, timedelta
    tipo = (tipo or "mes").strip().lower()
    if tipo not in TIPOS_LOTE:
        raise ValueError(f"Tipo de lote inválido: {tipo}. Usa mes, semana o dia.")
    if fecha_inicio:
        try:
            f = date.fromisoformat(str(fecha_inicio)[:10])
        except ValueError:
            raise ValueError(f"Fecha de inicio inválida: {fecha_inicio}. Usa AAAA-MM-DD.") from None
    elif anio and mes:
        f = date(int(anio), int(mes), 1)
    else:
        raise ValueError("Indica la fecha de inicio (o el mes y año).")
    if tipo == "mes":
        f = f.replace(day=1)
        codigo = f"{f.year}-{f.month:02d}"
    elif tipo == "semana":
        f = f - timedelta(days=f.weekday())
        iso = f.isocalendar()
        codigo = f"{iso[0]}-S{iso[1]:02d}"
    else:
        codigo = f.isoformat()
    if not (2020 <= f.year <= 2100):
        raise ValueError("El año debe estar entre 2020 y 2100.")
    return {"tipo_lote": tipo, "fecha_inicio": f.isoformat(), "anio": f.year, "mes": f.month, "codigo_lote": codigo}


def nombre_lote_de(lote: Optional[Dict[str, Any]]) -> str:
    """Nombre visible de un lote según su tipo: 'Septiembre 2026', 'Semana 40 · 28 sep–4 oct 2026' o '15 sep 2026'."""
    from datetime import date, timedelta
    if not lote:
        return "Sin lote"
    tipo = lote.get("tipo_lote") or "mes"
    try:
        f = date.fromisoformat(str(lote.get("fecha_inicio"))[:10])
    except (TypeError, ValueError):
        f = None
    if tipo == "semana" and f:
        fin = f + timedelta(days=6)
        ini = f"{f.day} {_MES_CORTO[f.month - 1]}" + (f" {f.year}" if f.year != fin.year else "")
        return f"Semana {f.isocalendar()[1]} · {ini}–{fin.day} {_MES_CORTO[fin.month - 1]} {fin.year}"
    if tipo == "dia" and f:
        return f"{f.day} {_MES_CORTO[f.month - 1]} {f.year}"
    if lote.get("mes") and lote.get("anio"):
        return nombre_lote(int(lote["anio"]), int(lote["mes"]))
    return lote.get("codigo_lote") or "Lote"


def archivo_excel_lote(lote: Dict[str, Any]) -> str:
    """Nombre del Excel del lote. Los lotes de mes conservan el nombre histórico (Control_Produccion_TQT_Septiembre_2026.xlsx);
    los de semana/día llevan su código para que dos lotes del mismo mes nunca escriban el mismo archivo."""
    base = f"Control_Produccion_TQT_{MESES_ES[int(lote['mes']) - 1]}_{lote['anio']}"
    tipo = lote.get("tipo_lote") or "mes"
    if tipo == "semana":
        base += "_Semana" + str(lote.get("codigo_lote", "")).split("-S")[-1]
    elif tipo == "dia":
        base += "_Dia" + str(lote.get("fecha_inicio") or lote.get("codigo_lote", ""))[8:10]
    return base + ".xlsx"


# ============================================================================
# Inicialización y migraciones
# ============================================================================
_DDL_PRUEBAS_NUEVA = """
CREATE TABLE pruebas_historial_nueva (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tarjeta_id INTEGER NOT NULL UNIQUE REFERENCES tarjetas_produccion(id) ON DELETE CASCADE,
    soldadura TEXT NOT NULL DEFAULT 'PENDIENTE',
    programacion TEXT NOT NULL DEFAULT 'PENDIENTE',
    prueba_pcb TEXT NOT NULL DEFAULT 'PENDIENTE',
    integracion TEXT NOT NULL DEFAULT 'PENDIENTE',
    prueba_final TEXT NOT NULL DEFAULT 'PENDIENTE',
    estado_general TEXT NOT NULL DEFAULT 'PENDIENTE',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""


def _migrar_v1(conn: sqlite3.Connection) -> None:
    """Migración v1: vocabulario canónico de estados, defaults PENDIENTE, sin tablas de
    compatibilidad y catálogo sin duplicados. Idempotente (usa PRAGMA user_version)."""
    if conn.execute("PRAGMA user_version").fetchone()[0] >= 1:
        return

    conn.execute("BEGIN IMMEDIATE")
    try:
        # a) Tablas de compatibilidad antiguas (nunca tuvieron datos productivos)
        for tabla in ("pruebas", "tarjetas", "pcb", "meses_lote"):
            conn.execute(f"DROP TABLE IF EXISTS {tabla}")

        # b) pruebas_historial: mapear estados heredados, recalcular general y quitar defaults APROBADO
        filas = conn.execute(
            "SELECT id, tarjeta_id, soldadura, programacion, prueba_pcb, integracion, prueba_final, updated_at "
            "FROM pruebas_historial"
        ).fetchall()
        conn.execute("DROP TABLE IF EXISTS pruebas_historial_nueva")
        conn.execute(_DDL_PRUEBAS_NUEVA)
        for f in filas:
            etapas = [normalizar_estado_prueba(f[k], default="PENDIENTE") for k in ETAPA_KEYS]
            conn.execute(
                "INSERT INTO pruebas_historial_nueva (id, tarjeta_id, soldadura, programacion, prueba_pcb, "
                "integracion, prueba_final, estado_general, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (f["id"], f["tarjeta_id"], *etapas, derivar_estado_general(etapas), f["updated_at"]),
            )
        conn.execute("DROP TABLE pruebas_historial")
        conn.execute("ALTER TABLE pruebas_historial_nueva RENAME TO pruebas_historial")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_pruebas_tarjeta ON pruebas_historial(tarjeta_id)")

        # c) catalogo_pcb: estados heredados y duplicados (misma PCB repetida por importaciones)
        conn.execute("UPDATE catalogo_pcb SET estado_pcb='FALLA' WHERE estado_pcb='DEFECTUOSA'")
        conn.execute("UPDATE catalogo_pcb SET estado_pcb='PENDIENTE' WHERE estado_pcb='EN_REVISION'")
        conn.execute(
            "DELETE FROM catalogo_pcb WHERE id NOT IN ("
            "  SELECT COALESCE(MAX(CASE WHEN asignada_a_id IS NOT NULL THEN id END), MAX(id)) "
            "  FROM catalogo_pcb GROUP BY lote_id, tipo_pcb, nombre_pcb)"
        )

        conn.execute("PRAGMA user_version = 1")
        _commit(conn)
    except BaseException:
        _rollback(conn)
        raise


def _aviso_migracion(texto: str) -> None:
    MIGRATION_WARNINGS.append(texto)
    logger.warning(texto)


def _migrar_v2(conn: sqlite3.Connection) -> None:
    """Migración v2: par R1+R2 con MAC obligatoria -> inventario global de PCB + tarjetas con ranuras.
    Conserva TODOS los datos (mismos ids de tarjeta, pruebas intactas). Idempotente (user_version >= 2).
    Datos heredados que no caben (MAC repetida, PCB compartida entre lotes) no rompen el arranque:
    se quedan sin MAC / sin ranura y se avisa en MIGRATION_WARNINGS."""
    if conn.execute("PRAGMA user_version").fetchone()[0] >= 2:
        return

    conn.execute("PRAGMA foreign_keys = OFF")  # no puede cambiarse dentro de una transacción
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute(DDL_PCB_INVENTARIO)
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_pcbinv_mac ON pcb_inventario(mac) WHERE mac IS NOT NULL")
        conn.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
                     "updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
        conn.execute("DROP TABLE IF EXISTS tarjetas_nueva")
        conn.execute(ddl_tarjetas("tarjetas_nueva"))

        catalogo = {(r["lote_id"], r["tipo_pcb"], r["nombre_pcb"]): r["estado_pcb"]
                    for r in conn.execute("SELECT lote_id, tipo_pcb, nombre_pcb, estado_pcb FROM catalogo_pcb")}
        macs_usadas: set = set()
        asignadas: set = set()

        def _digitos_finales(txt: str) -> str:
            m = re.search(r"(\d{1,4})\D*$", txt or "")
            return m.group(1).zfill(4) if m else ""

        def pcb_para(tipo: str, nombre_raw: str, mac_raw: str, ciclo: str, estado: str, id_num: str, etiqueta: str) -> Optional[int]:
            t = parse_tarjeta_code(nombre_raw, tipo)
            if t and t["tipo"] == tipo:
                version, serie = t["version"], t["numero"]
            else:  # nombre no canónico (p. ej. 'PCB-R1-0011'): se conserva la serie que traía
                version, serie = VERSION_DEFAULT, _digitos_finales(nombre_raw) or _digitos_finales(id_num)
            if not serie:
                _aviso_migracion(f"Migración: PCB '{nombre_raw}' ({etiqueta}) sin número de serie; se dejó la ranura vacía.")
                return None
            nombre = f"TQT-{tipo}-V{version}-{serie}"
            fila = conn.execute("SELECT id, mac FROM pcb_inventario WHERE tipo=? AND version=? AND serie=?",
                                (tipo, version, serie)).fetchone()
            if fila:
                if fila["id"] in asignadas and ciclo == "ASIGNADA":
                    _aviso_migracion(f"Migración: {nombre} estaba en más de una tarjeta ({etiqueta}); la ranura quedó vacía.")
                    return None
                return fila["id"]
            mac = extract_mac(mac_raw) if tipo in ("R1", "R2") else None
            if mac and mac in macs_usadas:
                _aviso_migracion(f"Migración: la MAC {mac} estaba repetida ({etiqueta}, {nombre}); esa PCB quedó sin MAC.")
                mac = None
            if mac:
                macs_usadas.add(mac)
            return conn.execute(
                "INSERT INTO pcb_inventario (tipo, version, serie, nombre, mac, estado_ciclo, estado_pcb, origen, confirmada_en) "
                "VALUES (?,?,?,?,?,?,?,'MANUAL', datetime('now','localtime'))",
                (tipo, version, serie, nombre, mac, ciclo,
                 estado if estado in ("PENDIENTE", "FUNCIONAL", "FALLA") else "PENDIENTE"),
            ).lastrowid

        for t in conn.execute("SELECT * FROM tarjetas_produccion ORDER BY id").fetchall():
            prueba = conn.execute("SELECT prueba_pcb FROM pruebas_historial WHERE tarjeta_id = ?", (t["id"],)).fetchone()
            derivado = estado_pcb_desde_prueba(prueba["prueba_pcb"] if prueba else None)
            ids: List[Optional[int]] = []
            for tipo, col_n, col_m in (("R1", "nombre_r1", "mac_r1"), ("R2", "nombre_r2", "mac_r2")):
                if not t[col_n]:
                    ids.append(None)
                    continue
                est = catalogo.get((t["lote_id"], tipo, t[col_n])) or derivado
                pid = pcb_para(tipo, t[col_n], t[col_m] or "", "ASIGNADA", est, t["id_tarjeta_num"],
                               f"tarjeta {t['id_tarjeta_num']}")
                if pid:
                    asignadas.add(pid)
                ids.append(pid)
            conn.execute(
                "INSERT INTO tarjetas_nueva (id, lote_id, id_tarjeta_num, pcb_r1_id, pcb_r2_id, firmware_r1, firmware_r2, "
                "semana_produccion, fecha_proyectada, fecha_real, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (t["id"], t["lote_id"], t["id_tarjeta_num"], ids[0], ids[1], t["firmware_r1"], t["firmware_r2"],
                 t["semana_produccion"], t["fecha_proyectada"], t["fecha_real"], t["created_at"], t["updated_at"]),
            )
        for pid in asignadas:
            conn.execute("UPDATE pcb_inventario SET estado_ciclo='ASIGNADA' WHERE id=?", (pid,))

        # PCB del catálogo que no estaban en ninguna tarjeta: quedan DISPONIBLES (conservan MAC/estado)
        for r in conn.execute("SELECT lote_id, tipo_pcb, nombre_pcb, mac_address, estado_pcb FROM catalogo_pcb ORDER BY id").fetchall():
            if not parse_tarjeta_code(r["nombre_pcb"], r["tipo_pcb"]):
                continue
            pcb_para(r["tipo_pcb"], r["nombre_pcb"], r["mac_address"] or "", "DISPONIBLE", r["estado_pcb"], "", "catálogo")

        conn.execute("DROP TABLE tarjetas_produccion")
        conn.execute("ALTER TABLE tarjetas_nueva RENAME TO tarjetas_produccion")
        conn.execute("DROP TABLE IF EXISTS catalogo_pcb")
        rotas = conn.execute("PRAGMA foreign_key_check").fetchall()
        if rotas:
            raise RuntimeError(f"La migración v2 dejó {len(rotas)} referencias rotas; se revierte.")
        conn.execute("PRAGMA user_version = 2")
        _commit(conn)
    except BaseException:
        _rollback(conn)
        raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


_TARJETA_COMPLETA = ("pcb_r1_id IS NOT NULL AND pcb_r2_id IS NOT NULL AND pcb_r3_id IS NOT NULL "
                     "AND (SELECT mac FROM pcb_inventario WHERE id = pcb_r1_id) IS NOT NULL "
                     "AND (SELECT mac FROM pcb_inventario WHERE id = pcb_r2_id) IS NOT NULL")


# v1.4.8: R1 y R2 de la tarjeta programadas = MAC y firmware no vacíos (TRIM); el firmware puede venir heredado de la tarjeta
# (firmware_r1/firmware_r2), igual que lo muestra la API. Mismo criterio que T.programada / T.r1r2Programadas en common.js.
_PROG_PLACA = ("(SELECT TRIM(COALESCE(mac,'')) <> '' AND TRIM(COALESCE(NULLIF(TRIM(firmware),''), tarjetas_produccion.firmware_{r},'')) <> '' "
               "FROM pcb_inventario WHERE id = tarjetas_produccion.pcb_{r}_id)")
_R1R2_PROGRAMADAS = ("tarjetas_produccion.pcb_r1_id IS NOT NULL AND tarjetas_produccion.pcb_r2_id IS NOT NULL AND "
                     + _PROG_PLACA.format(r="r1") + " AND " + _PROG_PLACA.format(r="r2"))


def _asegurar_fechas_entrega(conn: sqlite3.Connection) -> None:
    """Fechas de llegada / finalizado y gabinete de la tarjeta (la entrega es `fecha_real`):
      * llegada    = fecha en que se confirmó la recepción de sus placas (la más antigua; hoy si no hay), por disparador;
      * finalizado = v1.4.112: el día en que la tarjeta quedó FINALIZADA (ver `conciliar_fecha_finalizado`). Antes la sellaban
        disparadores al quedar «completa» (R1+R2+R3 y MAC de R1/R2), pero FINALIZADA depende de otras tablas (Skytec, prueba TQT),
        así que los disparadores de sellado se eliminan.
    Después se pueden corregir a mano (PATCH /api/tarjetas/{id}). Idempotente; conserva los datos."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(tarjetas_produccion)")}
    if not cols:
        return
    nuevas = False
    for col in ("fecha_llegada", "fecha_finalizado", "gabinete"):
        if col not in cols:
            conn.execute(f"ALTER TABLE tarjetas_produccion ADD COLUMN {col} TEXT")
            nuevas = True
    for viejo in ("trg_tarjeta_fechas_alta", "trg_tarjeta_fechas_placas", "trg_tarjeta_fechas_mac"):   # v1.4.112: sellaban «completa»
        conn.execute(f"DROP TRIGGER IF EXISTS {viejo}")
    conn.execute("CREATE TRIGGER IF NOT EXISTS trg_tarjeta_llegada_alta AFTER INSERT ON tarjetas_produccion BEGIN "
                 "UPDATE tarjetas_produccion SET fecha_llegada = COALESCE(fecha_llegada, (SELECT date(MIN(confirmada_en)) FROM pcb_inventario "
                 "WHERE id IN (NEW.pcb_r1_id, NEW.pcb_r2_id, NEW.pcb_r3_id)), date('now','localtime')) WHERE id = NEW.id; END")
    if nuevas:   # tarjetas que ya existían: llegada = recepción más antigua de sus placas
        conn.execute("UPDATE tarjetas_produccion SET fecha_llegada = COALESCE((SELECT date(MIN(confirmada_en)) FROM pcb_inventario "
                     "WHERE id IN (pcb_r1_id, pcb_r2_id, pcb_r3_id)), date(created_at)) WHERE fecha_llegada IS NULL")


# v1.4.107: «última prueba» = la última CONCLUYENTE. Una prueba posterior interrumpida/no verificada o aún en curso (p. ej. un ciclo de
# campaña con la tarjeta equivocada en el banco) no anula una prueba aprobada; una prueba fallida sí. Misma regla en excel_dymo._exigir_aprobada.
_SQL_RUN_CONCLUYENTE = "COALESCE(r.result, '') NOT IN ('', 'no_verificado')"


def _aprobar_r3_anteriores(conn: sqlite3.Connection) -> None:
    """v1.4.96: UNA sola vez, las R3 ya entregadas (ASIGNADA y programadas) de tarjetas cuya última prueba TQT quedó
    'aprobado' o 'aprobado_con_advertencias' pasan a «Aprobada» (antes de v1.4.94 esa marca no existía y solo se podían
    imprimir las aprobadas después de la actualización). Las fallidas/no verificadas/sin prueba no se tocan. La marca en
    `ajustes` evita repetirlo: una R3 que el operador desapruebe después ya no se vuelve a aprobar sola."""
    if not {r[1] for r in conn.execute("PRAGMA table_info(pcb_inventario)")} >= {"aprobada", "aprobada_en", "aprobada_por"}:
        return
    conn.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
                 "updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    if conn.execute("SELECT 1 FROM ajustes WHERE clave = 'r3_aprobadas_anteriores_v1_4_96'").fetchone():
        return
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.execute(
        "UPDATE pcb_inventario SET aprobada = 1, aprobada_en = ?, aprobada_por = 'migración v1.4.96' "
        "WHERE tipo = 'R3' AND aprobada = 0 AND estado_ciclo = 'ASIGNADA' AND TRIM(COALESCE(firmware, '')) <> '' "
        "AND id IN (SELECT t.pcb_r3_id FROM tarjetas_produccion t WHERE t.pcb_r3_id IS NOT NULL AND "
        "COALESCE((SELECT r.result FROM tqt_test_runs r WHERE (r.requested_card = t.id OR r.tarjeta_id = t.id) AND " + _SQL_RUN_CONCLUYENTE + " "
        "ORDER BY r.created DESC LIMIT 1), '') IN ('aprobado', 'aprobado_con_advertencias'))", (ahora,))
    conn.execute("INSERT INTO ajustes (clave, valor) VALUES ('r3_aprobadas_anteriores_v1_4_96', ?)", (str(cur.rowcount),))


SIN_DATO_FW = "s/d"   # R3 programada de fábrica/antes de registrar versión: no se inventa una versión


def _aprobar_r3_ultima_concluyente(conn: sqlite3.Connection) -> None:
    """v1.4.107, una sola vez: R3 entregadas cuya última prueba CONCLUYENTE fue aprobada y que quedaron «Sin aprobar» porque una
    prueba posterior interrumpida/no verificada (ciclos de campaña) tapaba la aprobada. No toca fallidas ni sin prueba."""
    conn.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
                 "updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    if conn.execute("SELECT 1 FROM ajustes WHERE clave = 'r3_aprobadas_ultima_concluyente_v1_4_107'").fetchone():
        return
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.execute(
        "UPDATE pcb_inventario SET aprobada = 1, aprobada_en = ?, aprobada_por = 'migración v1.4.107' "
        "WHERE tipo = 'R3' AND aprobada = 0 AND estado_ciclo = 'ASIGNADA' AND TRIM(COALESCE(firmware, '')) <> '' "
        "AND id IN (SELECT t.pcb_r3_id FROM tarjetas_produccion t WHERE t.pcb_r3_id IS NOT NULL AND "
        "COALESCE((SELECT r.result FROM tqt_test_runs r WHERE (r.requested_card = t.id OR r.tarjeta_id = t.id) AND "
        + _SQL_RUN_CONCLUYENTE + " ORDER BY r.created DESC LIMIT 1), '') IN ('aprobado', 'aprobado_con_advertencias'))", (ahora,))
    conn.execute("INSERT INTO ajustes (clave, valor) VALUES ('r3_aprobadas_ultima_concluyente_v1_4_107', ?)", (str(cur.rowcount),))


# v1.4.107: pruebas de funcionamiento hechas físicamente que el sistema no guardó como aprobadas (n.º de tarjeta, fecha de
# entrega, motivo). Quedan en `tqt_prueba_confirmada` (trazable: quién/cuándo/por qué), no como una corrida inventada.
PRUEBAS_CONFIRMADAS = (
    ("0085", "2026-11-27", "Prueba de funcionamiento física confirmada por el usuario (2026-11-30); el sistema solo "
                       "guardó pruebas fallidas del 2026-11-24 y no registró la prueba aprobada posterior."),
)


# v1.4.113: tarjetas entregadas antes de Pruebas automáticas y de los estados nuevos, que el usuario confirma como FINALIZADAS.
# Son las primeras tarjetas de la plataforma: conservan su estado anterior y a su lado se muestran FINALIZADA y ENTREGADA
# (tabla `tqt_finalizada_manual`; ENTREGADA = FINALIZADA + `fecha_real`, como las demás).
FINALIZADAS_MANUALES = (
    ("Quintalock", ("0032", "0026", "0025", "0024", "0027", "0036", "0031", "0023")),
    ("Translock", ("0011", "0012", "0013", "0014", "0015", "0016", "0017", "0020", "0021", "0022", "0034", "0037")),
)
# v1.4.113: tarjetas que no sirven por una placa (n.º de tarjeta, ranura, motivo). Al desemparejar solo esa placa queda FALLA.
NO_SIRVE_INICIAL = (("0033", "R2", "TQT-R2-V30-0033", "La R2 falló: no sirve (confirmado por el usuario, 2026-12-02)."),)


def _asegurar_tablas_v1_4_113(conn: sqlite3.Connection) -> None:
    """Tabla de FINALIZADAS a mano, columnas «no sirve» de la tarjeta y (v1.4.114) devoluciones de almacén (idempotente)."""
    conn.execute("CREATE TABLE IF NOT EXISTS tqt_devoluciones (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                 "tarjeta_id INTEGER REFERENCES tarjetas_produccion(id) ON DELETE SET NULL, id_tarjeta_num TEXT NOT NULL, "
                 "motivo TEXT NOT NULL, fecha_entrega_previa TEXT, recibida_fecha TEXT NOT NULL, recibida_en TEXT NOT NULL, "
                 "recibida_ts REAL NOT NULL, recibida_por TEXT, cerrada_en TEXT, cerrada_por TEXT, cierre TEXT)")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_tqt_devoluciones_tarjeta ON tqt_devoluciones(tarjeta_id, cerrada_en)")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_tqt_devolucion_abierta ON tqt_devoluciones(tarjeta_id) WHERE cerrada_en IS NULL")
    conn.execute("CREATE TABLE IF NOT EXISTS tqt_finalizada_manual (tarjeta_id INTEGER PRIMARY KEY REFERENCES tarjetas_produccion(id) "
                 "ON DELETE CASCADE, motivo TEXT NOT NULL, marcada_por TEXT NOT NULL, marcada_en TEXT NOT NULL)")
    cols = {r[1] for r in conn.execute("PRAGMA table_info(tarjetas_produccion)")}
    if cols:
        for col in ("no_sirve_pcb_id INTEGER", "no_sirve_motivo TEXT", "no_sirve_en TEXT", "no_sirve_por TEXT"):
            if col.split()[0] not in cols:
                conn.execute(f"ALTER TABLE tarjetas_produccion ADD COLUMN {col}")


def _migrar_v1_4_113(conn: sqlite3.Connection) -> None:
    """Una sola vez cada una (marcas en `ajustes`): FINALIZADAS_MANUALES (solo si número y gabinete coinciden) y NO_SIRVE_INICIAL."""
    if not {r[1] for r in conn.execute("PRAGMA table_info(tarjetas_produccion)")}:
        return
    conn.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
                 "updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not conn.execute("SELECT 1 FROM ajustes WHERE clave = 'finalizadas_manuales_v1_4_113'").fetchone():
        hechas = 0
        for gab, nums in FINALIZADAS_MANUALES:
            for num in nums:
                for (tid,) in conn.execute("SELECT id FROM tarjetas_produccion WHERE id_tarjeta_num = ? AND gabinete = ?", (num, gab)).fetchall():
                    hechas += conn.execute("INSERT OR IGNORE INTO tqt_finalizada_manual VALUES (?, ?, 'migración v1.4.113', ?)",
                                           (tid, "Entregada antes de Pruebas automáticas; FINALIZADA confirmada por el usuario (2026-12-02).",
                                            ahora)).rowcount
        conn.execute("INSERT INTO ajustes (clave, valor) VALUES ('finalizadas_manuales_v1_4_113', ?)", (str(hechas),))
    if not conn.execute("SELECT 1 FROM ajustes WHERE clave = 'no_sirve_v1_4_113'").fetchone():
        hechas = 0
        for num, ranura, placa, motivo in NO_SIRVE_INICIAL:   # número de tarjeta + nombre exacto de la placa en esa ranura
            col = {"R1": "pcb_r1_id", "R2": "pcb_r2_id", "R3": "pcb_r3_id"}[ranura]
            hechas += conn.execute(f"UPDATE tarjetas_produccion SET no_sirve_pcb_id = {col}, no_sirve_motivo = ?, no_sirve_en = ?, "
                                   f"no_sirve_por = 'migración v1.4.113' WHERE id_tarjeta_num = ? AND no_sirve_pcb_id IS NULL "
                                   f"AND {col} = (SELECT id FROM pcb_inventario WHERE nombre = ?)", (motivo, ahora, num, placa)).rowcount
        conn.execute("INSERT INTO ajustes (clave, valor) VALUES ('no_sirve_v1_4_113', ?)", (str(hechas),))


def _registrar_pruebas_confirmadas(conn: sqlite3.Connection) -> None:
    """v1.4.107, una sola vez: registra PRUEBAS_CONFIRMADAS (cuentan como prueba TQT aprobada para FINALIZADA y la
    leyenda «Aprobada») y aprueba la R3 programada de esas tarjetas. Solo tarjetas con ese número y esa fecha de entrega."""
    conn.execute("CREATE TABLE IF NOT EXISTS tqt_prueba_confirmada (tarjeta_id INTEGER PRIMARY KEY REFERENCES tarjetas_produccion(id) ON DELETE CASCADE, "
                 "motivo TEXT NOT NULL, confirmada_por TEXT NOT NULL, confirmada_en TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
                 "updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    if conn.execute("SELECT 1 FROM ajustes WHERE clave = 'pruebas_confirmadas_v1_4_107'").fetchone():
        return
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    hechas = 0
    for num, fecha, motivo in PRUEBAS_CONFIRMADAS:
        for (tid, r3) in conn.execute("SELECT id, pcb_r3_id FROM tarjetas_produccion WHERE id_tarjeta_num = ? AND fecha_real = ?",
                                      (num, fecha)).fetchall():
            conn.execute("INSERT OR IGNORE INTO tqt_prueba_confirmada VALUES (?, ?, 'migración v1.4.107', ?)", (tid, motivo, ahora))
            if r3 and {r[1] for r in conn.execute("PRAGMA table_info(pcb_inventario)")} >= {"aprobada", "aprobada_en", "aprobada_por"}:
                conn.execute("UPDATE pcb_inventario SET aprobada = 1, aprobada_en = ?, aprobada_por = 'migración v1.4.107' "
                             "WHERE id = ? AND tipo = 'R3' AND aprobada = 0 AND TRIM(COALESCE(firmware, '')) <> ''", (ahora, r3))
            hechas += 1
    conn.execute("INSERT INTO ajustes (clave, valor) VALUES ('pruebas_confirmadas_v1_4_107', ?)", (str(hechas),))


def _programar_r3_entregadas(conn: sqlite3.Connection) -> None:
    """v1.4.99: UNA sola vez, las R3 ASIGNADAS sin firmware de tarjetas YA ENTREGADAS (fecha_real) se marcan «programadas»
    (firmware interno «s/d»: versión no registrada; la R3 solo muestra Programada/Aprobada). Eran tarjetas entregadas antes de
    registrar el firmware de la R3 y quedaban «Sin programar» y fuera de FINALIZADA. Además, las que tienen última prueba TQT
    aprobada o con advertencias pasan a «Aprobada» (misma regla que la migración v1.4.96). Las R3 en stock (DISPONIBLE) o de
    tarjetas aún no entregadas no se tocan. `ajustes` evita repetirlo."""
    if not {r[1] for r in conn.execute("PRAGMA table_info(pcb_inventario)")} >= {"aprobada", "aprobada_en", "aprobada_por", "firmware"}:
        return
    conn.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
                 "updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    if conn.execute("SELECT 1 FROM ajustes WHERE clave = 'r3_programadas_entregadas_v1_4_99'").fetchone():
        return
    ids = [r[0] for r in conn.execute(
        "SELECT p.id FROM pcb_inventario p JOIN tarjetas_produccion t ON t.pcb_r3_id = p.id "
        "WHERE p.tipo = 'R3' AND p.estado_ciclo = 'ASIGNADA' AND TRIM(COALESCE(p.firmware, '')) = '' "
        "AND TRIM(COALESCE(t.fecha_real, '')) <> ''")]
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    aprobadas = 0
    for pid in ids:
        conn.execute("UPDATE pcb_inventario SET firmware = ?, updated_at = ? WHERE id = ?", (SIN_DATO_FW, ahora, pid))
        cur = conn.execute(
            "UPDATE pcb_inventario SET aprobada = 1, aprobada_en = ?, aprobada_por = 'migración v1.4.99' WHERE id = ? AND aprobada = 0 "
            "AND id IN (SELECT t.pcb_r3_id FROM tarjetas_produccion t WHERE COALESCE((SELECT r.result FROM tqt_test_runs r "
            "WHERE (r.requested_card = t.id OR r.tarjeta_id = t.id) AND " + _SQL_RUN_CONCLUYENTE + " ORDER BY r.created DESC LIMIT 1), '') "
            "IN ('aprobado', 'aprobado_con_advertencias'))", (ahora, pid))
        aprobadas += cur.rowcount
    conn.execute("INSERT INTO ajustes (clave, valor) VALUES ('r3_programadas_entregadas_v1_4_99', ?)", (f"{len(ids)}/{aprobadas}",))


def _asegurar_columnas(conn: sqlite3.Connection) -> None:
    """Bases anteriores: agrega pcb_inventario.firmware y siembra el catálogo de firmware con el de la plantilla Excel
    (idempotente, conserva datos). El firmware pasa de la tarjeta a cada PCB; el valor antiguo de la tarjeta se sigue
    mostrando mientras la PCB no tenga uno propio."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(pcb_inventario)")}
    if cols and "firmware" not in cols:
        conn.execute("ALTER TABLE pcb_inventario ADD COLUMN firmware TEXT")
    if cols and "sesion" not in cols:
        conn.execute("ALTER TABLE pcb_inventario ADD COLUMN sesion TEXT")
    if cols and "lote_id" not in cols:   # v1.4.24: lote en el que se recibió la placa (NULL = recibida antes de v1.4.24)
        conn.execute("ALTER TABLE pcb_inventario ADD COLUMN lote_id INTEGER REFERENCES lotes_mensuales(id) ON DELETE SET NULL")
    if cols:   # v1.4.82: placas sueltas recibidas sin lote (antes de v1.4.24) pasan al lote de su mes; sin esto no salian al elegir ese lote
        conn.execute("UPDATE pcb_inventario SET lote_id = (SELECT l.id FROM lotes_mensuales l WHERE l.codigo_lote = strftime('%Y-%m', pcb_inventario.recibida_en)) "
                     "WHERE lote_id IS NULL AND recibida_en IS NOT NULL AND EXISTS (SELECT 1 FROM lotes_mensuales l WHERE l.codigo_lote = strftime('%Y-%m', pcb_inventario.recibida_en))")
    for nombre_col, ddl_col in (("aprobada", "INTEGER NOT NULL DEFAULT 0"), ("aprobada_en", "TEXT"), ("aprobada_por", "TEXT")):
        if cols and nombre_col not in cols:   # v1.4.94: R3 «Aprobada» (aditivo, idempotente)
            conn.execute(f"ALTER TABLE pcb_inventario ADD COLUMN {nombre_col} {ddl_col}")
    if cols:   # la aprobación de una R3 se anula sola si cambia su firmware, pasa a FALLA/BAJA o sale de la tarjeta
        conn.execute("DROP TRIGGER IF EXISTS trg_pcb_anula_aprobada")
        conn.execute("CREATE TRIGGER trg_pcb_anula_aprobada AFTER UPDATE OF firmware, estado_ciclo ON pcb_inventario "
                     "WHEN old.aprobada = 1 AND new.aprobada = 1 AND (COALESCE(new.firmware,'') <> COALESCE(old.firmware,'') "
                     "OR TRIM(COALESCE(new.firmware,'')) = '' OR new.estado_ciclo IN ('FALLA','BAJA') "
                     "OR (old.estado_ciclo = 'ASIGNADA' AND new.estado_ciclo <> 'ASIGNADA')) "
                     "BEGIN UPDATE pcb_inventario SET aprobada = 0, aprobada_en = NULL, aprobada_por = NULL WHERE id = new.id; END")
    # la subconsulta «última prueba TQT» de las tarjetas necesita la tabla aunque nadie haya usado Pruebas TQT (mismo DDL que test_station.init)
    conn.execute("CREATE TABLE IF NOT EXISTS tqt_test_runs(id TEXT PRIMARY KEY, station TEXT NOT NULL REFERENCES stm32_stations(id), "
                 "requested_card INTEGER REFERENCES tarjetas_produccion(id) ON DELETE SET NULL, "
                 "tarjeta_id INTEGER REFERENCES tarjetas_produccion(id) ON DELETE SET NULL, "
                 "operator TEXT NOT NULL, state TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL, "
                 "inventory TEXT NOT NULL, report TEXT, result TEXT, cancel INTEGER NOT NULL DEFAULT 0)")
    _aprobar_r3_anteriores(conn)
    _aprobar_r3_ultima_concluyente(conn)
    _registrar_pruebas_confirmadas(conn)
    _programar_r3_entregadas(conn)
    _asegurar_fechas_entrega(conn)
    _asegurar_tablas_v1_4_113(conn)
    _migrar_v1_4_113(conn)
    _fechar_finalizadas_v1_4_111(conn)
    conciliar_fecha_finalizado(conn)
    lcols ={r[1] for r in conn.execute("PRAGMA table_info(lotes_mensuales)")}
    if lcols and "tipo_lote" not in lcols:   # v1.3.44: lotes de mes, semana o día; los existentes quedan como 'mes'
        conn.execute("ALTER TABLE lotes_mensuales ADD COLUMN tipo_lote TEXT NOT NULL DEFAULT 'mes'")
    if lcols and "fecha_inicio" not in lcols:
        conn.execute("ALTER TABLE lotes_mensuales ADD COLUMN fecha_inicio TEXT")
    if lcols:
        conn.execute("UPDATE lotes_mensuales SET fecha_inicio = printf('%04d-%02d-01', anio, mes) WHERE fecha_inicio IS NULL")
    tcols = {r[1] for r in conn.execute("PRAGMA table_info(tarjetas_produccion)")}
    if tcols and "etiqueta_firma" not in tcols:   # firma (estado + pareja) de la etiqueta DYMO impresa; vacía = nunca impresa
        conn.execute("ALTER TABLE tarjetas_produccion ADD COLUMN etiqueta_firma TEXT")
    fw_sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='firmware_catalogo'").fetchone()
    if fw_sql and "'R3'" not in (fw_sql[0] or ""):   # bases anteriores: el catálogo solo aceptaba R1/R2; la R3 también lleva firmware
        conn.execute("ALTER TABLE firmware_catalogo RENAME TO firmware_catalogo_old")
        conn.execute("CREATE TABLE firmware_catalogo (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                     "rol TEXT NOT NULL CHECK (rol IN ('R1','R2','R3')), version TEXT NOT NULL, "
                     "orden INTEGER NOT NULL DEFAULT 0, UNIQUE (rol, version))")
        conn.execute("INSERT INTO firmware_catalogo (id, rol, version, orden) SELECT id, rol, version, orden FROM firmware_catalogo_old")
        conn.execute("DROP TABLE firmware_catalogo_old")
    if conn.execute("SELECT name FROM sqlite_master WHERE name='firmware_catalogo'").fetchone()            and conn.execute("SELECT COUNT(*) FROM firmware_catalogo").fetchone()[0] == 0:
        for rol, versiones in FIRMWARE_CATALOGO_INICIAL.items():
            for i, v in enumerate(versiones, 1):
                conn.execute("INSERT OR IGNORE INTO firmware_catalogo (rol, version, orden) VALUES (?,?,?)", (rol, v, i))


def asegurar_macs_mayusculas(conn: sqlite3.Connection) -> Dict[str, int]:
    """MAC siempre en MAYÚSCULAS (AA:BB:CC:DD:EE:FF). Idempotente: solo toca filas con minúsculas.
    En pcb_inventario (MAC única) no cambia la fila si otra ya tiene esa misma MAC en mayúsculas: la deja como está,
    avisa en MIGRATION_WARNINGS y sigue. Devuelve cuántas filas cambió por tabla.columna."""
    cambiadas: Dict[str, int] = {}
    existentes = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def _cols(tabla: str) -> set:
        return {r[1] for r in conn.execute(f"PRAGMA table_info({tabla})")} if tabla in existentes else set()

    if "mac" in _cols("pcb_inventario"):
        n = 0
        for f in conn.execute("SELECT id, nombre, mac FROM pcb_inventario WHERE mac IS NOT NULL AND mac <> UPPER(mac)").fetchall():
            dup = conn.execute("SELECT nombre FROM pcb_inventario WHERE mac = UPPER(?) AND id <> ?", (f["mac"], f["id"])).fetchone()
            if dup:
                _aviso_migracion(f"MAC en mayúsculas: {f['nombre']} ({f['mac']}) coincide con {dup['nombre']}; no se cambió.")
                continue
            conn.execute("UPDATE pcb_inventario SET mac = UPPER(mac) WHERE id = ?", (f["id"],))
            n += 1
        cambiadas["pcb_inventario.mac"] = n
    for tabla, col in (("skytec_candados", "mac"), ("r2_programming_state", "mac"), ("catalogo_pcb", "mac_address"),
                       ("tarjetas_produccion", "mac_r1"), ("tarjetas_produccion", "mac_r2")):
        if col in _cols(tabla):
            cur = conn.execute(f"UPDATE {tabla} SET {col} = UPPER({col}) WHERE {col} IS NOT NULL AND {col} <> UPPER({col})")
            cambiadas[f"{tabla}.{col}"] = cur.rowcount
    return cambiadas


# v1.4.114: referencias a la tarjeta que impedían desemparejar una tarjeta con pruebas TQT o campañas («FOREIGN KEY constraint
# failed»). Se reconstruyen esas tablas para que al borrar la tarjeta la referencia quede en NULL (el historial se conserva).
_FK_TARJETA_SET_NULL = {
    "tqt_test_runs": (r"requested_card\s+INTEGER\s+NOT\s+NULL\s+REFERENCES\s+tarjetas_produccion\(id\)",
                      r"tarjeta_id\s+INTEGER\s+REFERENCES\s+tarjetas_produccion\(id\)"),
    "tqt_resistencia": (r"tarjeta_id\s+INTEGER\s+NOT\s+NULL\s+REFERENCES\s+tarjetas_produccion\(id\)",),
    "tqt_prueba_confirmada": (r"tarjeta_id\s+INTEGER\s+PRIMARY\s+KEY\s+REFERENCES\s+tarjetas_produccion\(id\)",),
}


def _fk_tarjeta_sin_bloqueo(conn: sqlite3.Connection) -> List[str]:
    """Reconstruye (una vez, idempotente) las tablas de _FK_TARJETA_SET_NULL cuya FK a tarjetas_produccion aún es NO ACTION:
    columna sin NOT NULL y `ON DELETE SET NULL` (CASCADE en tqt_prueba_confirmada, que es por tarjeta). Mismo procedimiento
    de 12 pasos de SQLite: FK desactivadas, tabla nueva, copia, borrado, renombrado e índices/disparadores. Fuera de transacción."""
    import re
    hechas = []
    for tabla, patrones in _FK_TARJETA_SET_NULL.items():
        fila = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (tabla,)).fetchone()
        if not fila:
            continue
        fks = [f for f in conn.execute(f"PRAGMA foreign_key_list('{tabla}')") if f[2] == "tarjetas_produccion"]
        if fks and all(f[6] in ("SET NULL", "CASCADE") for f in fks):
            continue
        sql = original = fila[0]
        for pat in patrones:
            def _sin_bloqueo(m, tabla=tabla):
                txt = re.sub(r"\s+NOT\s+NULL", "", m.group(0))
                return txt + (" ON DELETE CASCADE" if tabla == "tqt_prueba_confirmada" else " ON DELETE SET NULL")
            sql = re.sub(pat + r"(?!\s+ON\s+DELETE)", _sin_bloqueo, sql, count=1)
        if sql == original:   # el DDL real no casa con los patrones: no reconstruir (evita repetirlo en cada arranque)
            continue
        nueva = f"_fknueva_{tabla}"
        sql_nueva = re.sub(r"^CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?[\"\[`]?" + tabla + r"[\"\]`]?", f"CREATE TABLE {nueva}", sql, count=1)
        extras = [r[0] for r in conn.execute("SELECT sql FROM sqlite_master WHERE tbl_name=? AND type IN ('index','trigger') AND sql IS NOT NULL", (tabla,))]
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(f"DROP TABLE IF EXISTS {nueva}")
            conn.execute(sql_nueva)
            conn.execute(f"INSERT INTO {nueva} SELECT * FROM {tabla}")
            conn.execute(f"DROP TABLE {tabla}")
            conn.execute(f"ALTER TABLE {nueva} RENAME TO {tabla}")
            for x in extras:
                conn.execute(x)
            _commit(conn)
            hechas.append(tabla)
        except BaseException:
            _rollback(conn)
            raise
        finally:
            conn.execute("PRAGMA foreign_keys = ON")
    return hechas


def init_db(db_path: Optional[Path] = None) -> None:
    """Inicializa esquema, migra bases existentes (v0/v1 -> v2) y crea el lote del mes actual si no hay ninguno."""
    target_path = Path(db_path or settings.DB_PATH)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    conn = connect(target_path)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        tablas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")} - {"sqlite_sequence"}
        if not tablas:  # base nueva: directo al esquema v2
            conn.executescript(SCHEMA)
            conn.execute("PRAGMA user_version = 2")
        else:
            if version < 2:
                conn.executescript(SCHEMA_LEGACY)  # completa tablas faltantes de una BD heredada antes de migrar
                _migrar_v1(conn)
                _migrar_v2(conn)
            conn.executescript(SCHEMA)
        _asegurar_columnas(conn)
        asegurar_macs_mayusculas(conn)
        _fk_tarjeta_sin_bloqueo(conn)   # v1.4.114
    finally:
        conn.close()

    with get_db(target_path) as conn:
        if not conn.execute("SELECT id FROM lotes_mensuales LIMIT 1").fetchone():
            now = datetime.now()
            conn.execute(
                "INSERT INTO lotes_mensuales (codigo_lote, mes, anio, activo, tipo_lote, fecha_inicio) VALUES (?, ?, ?, 1, 'mes', ?)",
                (f"{now.year}-{now.month:02d}", now.month, now.year, f"{now.year}-{now.month:02d}-01"),
            )


# ============================================================================
# Operaciones de Lotes Mensuales
# ============================================================================
def _con_conn(conn: Optional[sqlite3.Connection], db_path: Optional[Path], fn, escribe: bool = False):
    """Ejecuta fn(conn) reutilizando la conexión dada o abriendo una (transacción si escribe)."""
    if conn is not None:
        return fn(conn)
    with (transaction(db_path) if escribe else get_db(db_path)) as c:
        return fn(c)


# v1.4.24: cada usuario trabaja en SU lote. El middleware de sesión fija USUARIO_LOTE (correo) por petición; el lote
# elegido se guarda en `ajustes` ('lote_usuario:<correo>'). Sin usuario (tareas internas, pruebas) o sin elección propia
# se usa el lote global (lotes_mensuales.activo), que ya no cambia cuando un usuario elige otro lote.
USUARIO_LOTE: ContextVar[Optional[str]] = ContextVar("usuario_lote", default=None)
# Request-local view, independent of the user's receiving/creation default.
# None: legacy/internal caller; 0: explicitly all lots; positive: selected lot.
LOTE_VISTA: ContextVar[Optional[int]] = ContextVar("lote_vista", default=None)


def filtro_lote(c: sqlite3.Connection, explicito: Optional[int] = None, activo: bool = False) -> Optional[int]:
    vista = LOTE_VISTA.get()
    if explicito:
        if vista and vista != explicito:
            raise ValueError("El lote solicitado no coincide con el seleccionado. Cambia de lote primero.")
        if vista is not None and not c.execute("SELECT 1 FROM lotes_mensuales WHERE id=?", (explicito,)).fetchone():
            raise NoEncontradoError(f"Lote con ID {explicito} no encontrado.")
        return explicito
    if vista is not None:
        return vista or None
    lote = get_active_lote(c) if activo else None
    return (lote["id"] if lote else -1) if activo else None


def clausula_lote(c: sqlite3.Connection, columna: str, explicito: Optional[int] = None,
                  activo: bool = False) -> Tuple[str, list]:
    lid = filtro_lote(c, explicito, activo)
    if lid is not None and columna.startswith("COALESCE(t.lote_id,p.lote_id)"):
        # v1.4.87: una placa suelta recibida antes de existir los lotes (lote NULL) se ve en cualquier lote; al asignarse
        # a una tarjeta toma el lote de la tarjeta
        return (f" AND ({columna} = ? OR {columna} IS NULL)", [lid])
    return (f" AND {columna} = ?", [lid]) if lid is not None else ("", [])


def _lote_de_usuario(c: sqlite3.Connection) -> Optional[Dict[str, Any]]:
    u = USUARIO_LOTE.get()
    if not u:
        return None
    row = c.execute("SELECT l.* FROM ajustes a JOIN lotes_mensuales l ON l.id = CAST(a.valor AS INTEGER) WHERE a.clave = ?",
                    ("lote_usuario:" + u,)).fetchone()
    return {**dict(row), "activo": 1} if row else None


def _fijar_lote_usuario(c: sqlite3.Connection, lote_id: int) -> None:
    c.execute("INSERT INTO ajustes (clave, valor, updated_at) VALUES (?, ?, datetime('now','localtime')) "
              "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor, updated_at = excluded.updated_at",
              ("lote_usuario:" + USUARIO_LOTE.get(), str(lote_id)))
    if not c.execute("SELECT 1 FROM lotes_mensuales WHERE activo = 1").fetchone():   # primer lote: también es el global
        c.execute("UPDATE lotes_mensuales SET activo = (id = ?)", (lote_id,))


def get_active_lote(conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Lote del usuario de la petición (v1.4.24) o, si no eligió uno, el lote global activo."""
    def _q(c):
        propio = _lote_de_usuario(c)
        if propio:
            return propio
        row = c.execute("SELECT * FROM lotes_mensuales WHERE activo = 1 ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else None
    return _con_conn(conn, db_path, _q)


def get_lote_by_id(lote_id: int, conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Busca un lote por ID."""
    def _q(c):
        row = c.execute("SELECT * FROM lotes_mensuales WHERE id = ?", (lote_id,)).fetchone()
        return dict(row) if row else None
    return _con_conn(conn, db_path, _q)


def get_lote_by_codigo(codigo: str, conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Busca un lote por su código único (ej. '2026-09')."""
    def _q(c):
        row = c.execute("SELECT * FROM lotes_mensuales WHERE codigo_lote = ?", (codigo,)).fetchone()
        return dict(row) if row else None
    return _con_conn(conn, db_path, _q)


def list_lotes(conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Lista todos los lotes, del más reciente al más antiguo por fecha de inicio (cada uno con su `nombre` visible)."""
    def _q(c):
        filas = [dict(r) for r in c.execute("SELECT l.*, (SELECT COUNT(*) FROM tarjetas_produccion t WHERE t.lote_id = l.id) AS tarjetas, "
                                            "(SELECT COUNT(*) FROM pcb_inventario p WHERE p.lote_id = l.id) AS placas FROM lotes_mensuales l "
                                            "ORDER BY COALESCE(l.fecha_inicio, printf('%04d-%02d-01', l.anio, l.mes)) DESC, l.id DESC").fetchall()]
        actual = _lote_de_usuario(c) if USUARIO_LOTE.get() else None
        for f in filas:
            f["nombre"] = nombre_lote_de(f)
            if actual:   # v1.4.24: «Activo» es el lote de este usuario
                f["activo"] = int(f["id"] == actual["id"])
        return filas
    return _con_conn(conn, db_path, _q)


def create_lote(
    codigo_lote: str,
    mes: int,
    anio: int,
    ruta_excel: Optional[str] = None,
    activo: bool = True,
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path] = None,
    tipo_lote: str = "mes",
    fecha_inicio: Optional[str] = None,
) -> Dict[str, Any]:
    """Crea un nuevo lote (mes, semana o día). Si activo=True: con usuario (v1.4.24) pasa a ser SU lote; sin usuario, el global."""
    usuario = USUARIO_LOTE.get()

    def _exec(c):
        if activo and not usuario:
            c.execute("UPDATE lotes_mensuales SET activo = 0")
        lote_id = c.execute(
            "INSERT INTO lotes_mensuales (codigo_lote, mes, anio, ruta_excel, activo, tipo_lote, fecha_inicio) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (codigo_lote, mes, anio, ruta_excel, 1 if activo and not usuario else 0, tipo_lote or "mes", fecha_inicio or f"{anio}-{mes:02d}-01"),
        ).lastrowid
        if activo and usuario:
            _fijar_lote_usuario(c, lote_id)
            return {**dict(c.execute("SELECT * FROM lotes_mensuales WHERE id = ?", (lote_id,)).fetchone()), "activo": 1}
        return dict(c.execute("SELECT * FROM lotes_mensuales WHERE id = ?", (lote_id,)).fetchone())
    return _con_conn(conn, db_path, _exec, escribe=True)


def crear_lote(conn: sqlite3.Connection, anio: int, mes: int, activar: bool = True) -> int:
    """Crea o retorna el lote MENSUAL por año y mes (compatibilidad; ignora lotes de semana/día de ese mes)."""
    row = conn.execute("SELECT id FROM lotes_mensuales WHERE codigo_lote = ?", (f"{anio}-{mes:02d}",)).fetchone()
    if row:
        lote_id = row["id"]
    else:
        lote_id = conn.execute(
            "INSERT INTO lotes_mensuales (codigo_lote, mes, anio, activo, tipo_lote, fecha_inicio) VALUES (?, ?, ?, ?, 'mes', ?)",
            (f"{anio}-{mes:02d}", mes, anio, 1 if activar else 0, f"{anio}-{mes:02d}-01"),
        ).lastrowid
    if activar:
        conn.execute("UPDATE lotes_mensuales SET activo = (id = ?)", (lote_id,))
    return lote_id


def set_active_lote(lote_id: int, conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Con usuario (v1.4.24): solo cambia SU lote. Sin usuario: activa el lote global y desactiva los demás."""
    def _exec(c):
        if not c.execute("SELECT id FROM lotes_mensuales WHERE id = ?", (lote_id,)).fetchone():
            return None
        if USUARIO_LOTE.get():
            _fijar_lote_usuario(c, lote_id)
            return {**dict(c.execute("SELECT * FROM lotes_mensuales WHERE id = ?", (lote_id,)).fetchone()), "activo": 1}
        c.execute("UPDATE lotes_mensuales SET activo = (id = ?)", (lote_id,))
        return dict(c.execute("SELECT * FROM lotes_mensuales WHERE id = ?", (lote_id,)).fetchone())
    return _con_conn(conn, db_path, _exec, escribe=True)


def set_ruta_excel(lote_id: int, ruta: str, conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> None:
    """Asocia el archivo Excel mensual a un lote."""
    _con_conn(conn, db_path, lambda c: c.execute("UPDATE lotes_mensuales SET ruta_excel = ? WHERE id = ?", (ruta, lote_id)), escribe=True)


def log_evento(
    evento: str,
    lote_id: Optional[int] = None,
    valor: Optional[str] = None,
    detalle: Optional[str] = None,
    operador: Optional[str] = None,
    paso: Optional[int] = None,
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path] = None,
) -> None:
    """Registra un evento en la bitácora `escaneos` (altas, ediciones, fallas, MAC, pruebas...)."""
    def _ins(c):
        # Un lote inexistente (p. ej. cliente con lote borrado) no debe romper la bitácora por la FK
        lote_ok = lote_id if lote_id and c.execute("SELECT 1 FROM lotes_mensuales WHERE id = ?", (lote_id,)).fetchone() else None
        c.execute(
            "INSERT INTO escaneos (lote_id, evento, paso, valor, detalle, operador) VALUES (?,?,?,?,?,?)",
            (lote_ok, evento, paso, (valor or "")[:200], (detalle or "")[:500], operador),
        )
    _con_conn(conn, db_path, _ins, escribe=True)


def resolver_lote_id(c: sqlite3.Connection, lote_id: Optional[int]) -> int:
    """`lote_id` explícito (validado) o el lote activo."""
    if not lote_id and LOTE_VISTA.get() == 0:
        raise ValueError("Selecciona un lote concreto antes de crear o recibir tarjetas.")
    lote_id = lote_id or LOTE_VISTA.get()
    if LOTE_VISTA.get() and lote_id != LOTE_VISTA.get():
        raise ValueError("El lote destino no coincide con el seleccionado. Cambia de lote primero.")
    if lote_id:
        if not c.execute("SELECT 1 FROM lotes_mensuales WHERE id = ?", (lote_id,)).fetchone():
            raise NoEncontradoError(f"Lote con ID {lote_id} no encontrado.")
        return lote_id
    active = get_active_lote(c)
    if not active:
        raise ValueError("No hay un lote mensual activo configurado en el sistema.")
    return active["id"]


def get_lote_operativo(lote_id: Optional[int] = None) -> Dict[str, Any]:
    """A single concrete lot for receiving, pairing and monthly Excel operations."""
    with get_db() as c:
        return get_lote_by_id(resolver_lote_id(c, lote_id), c)


_resolver_lote_id = resolver_lote_id  # nombre histórico


# ============================================================================
# Consultas de Tarjetas
# ============================================================================
_ALIAS_ESTADO_GENERAL = {
    "FUNCIONAL": "LIBERADO", "APROBADO": "LIBERADO", "OK": "LIBERADO",
    "DEFECTUOSA": "DETENIDO", "DEFECTUOSO": "DETENIDO", "FALLA": "DETENIDO",
    "EN_REVISION": "RETRABAJO", "EN REVISION": "RETRABAJO",
}


def normalizar_estado_general(valor: Optional[str]) -> Optional[str]:
    """Acepta el vocabulario canónico y alias heredados (FUNCIONAL, DEFECTUOSA...) para filtros."""
    if not valor:
        return None
    limpio = "".join(c for c in unicodedata.normalize("NFD", valor.strip().upper()) if unicodedata.category(c) != "Mn")
    limpio = _ALIAS_ESTADO_GENERAL.get(limpio, limpio)
    return limpio if limpio in ESTADOS_GENERALES else limpio


def _cols_pcb(alias: str, ranura: str) -> str:
    """Columnas del inventario que se exponen por ranura (nombre, mac, estado, y datos para armar el objeto)."""
    r = ranura.lower()
    return (f"{alias}.nombre AS nombre_{r}, {alias}.mac AS mac_{r}, {alias}.estado_pcb AS estado_pcb_{r}, "
            f"{alias}.version AS _{r}_version, {alias}.serie AS _{r}_serie, {alias}.estado_ciclo AS _{r}_ciclo, "
            f"{alias}.aprobada AS _{r}_aprobada, {alias}.aprobada_en AS _{r}_aprobada_en")


# v1.4.94: última prueba TQT de la tarjeta (misma regla que excel_dymo._exigir_aprobada: requested_card o tarjeta_id)
_SQL_TQT_APROBADA = ("(EXISTS (SELECT 1 FROM tqt_prueba_confirmada pc WHERE pc.tarjeta_id = t.id) OR "   # v1.4.107: prueba física confirmada a mano
                     "COALESCE((SELECT r.result FROM tqt_test_runs r WHERE (r.requested_card = t.id OR r.tarjeta_id = t.id) AND " + _SQL_RUN_CONCLUYENTE + " "
                     "ORDER BY r.created DESC LIMIT 1), '') IN ('aprobado', 'aprobado_con_advertencias'))")   # la prueba que pasa con avisos también cuenta
_SKYTEC_OK = ("(SELECT COUNT(*) FROM skytec_candados sk WHERE sk.tarjeta_id = t.id "
              "AND ((sk.slot = 'R1' AND sk.mac = upper(p1.mac)) OR (sk.slot = 'R2' AND sk.mac = upper(p2.mac)))) >= 2")
# FINALIZADA = R1+R2+R3 presentes y programadas (R1/R2 con MAC y firmware, R3 con firmware) + Skytec + prueba TQT aprobada (la aprobación de la R3 es un estado aparte)
_SQL_FIN_MANUAL = "EXISTS (SELECT 1 FROM tqt_finalizada_manual fm WHERE fm.tarjeta_id = t.id)"   # v1.4.113
# v1.4.113: «no sirve» solo cuenta mientras la placa culpable siga montada en la tarjeta
_SQL_NO_SIRVE = ("(t.no_sirve_pcb_id IS NOT NULL AND t.no_sirve_pcb_id IN "
                 "(COALESCE(t.pcb_r1_id, -1), COALESCE(t.pcb_r2_id, -1), COALESCE(t.pcb_r3_id, -1)))")
# v1.4.114: devolución de almacén abierta (se cierra sola con una prueba TQT aprobada posterior; ver conciliar_devoluciones)
_SQL_DEVUELTA = "EXISTS (SELECT 1 FROM tqt_devoluciones dv WHERE dv.tarjeta_id = t.id AND dv.cerrada_en IS NULL)"
# v1.4.113: también FINALIZADA a mano (`tqt_finalizada_manual`); una tarjeta que «no sirve» nunca lo está
_SQL_FINALIZADA = (
    f"(NOT {_SQL_NO_SIRVE} AND NOT {_SQL_DEVUELTA} AND ({_SQL_FIN_MANUAL} OR "
    "(p1.id IS NOT NULL AND p2.id IS NOT NULL AND p3.id IS NOT NULL "
    "AND TRIM(COALESCE(p1.firmware, t.firmware_r1, '')) <> '' AND TRIM(COALESCE(p1.mac, '')) <> '' "
    "AND TRIM(COALESCE(p2.firmware, t.firmware_r2, '')) <> '' AND TRIM(COALESCE(p2.mac, '')) <> '' "
    f"AND TRIM(COALESCE(p3.firmware, '')) <> '' AND {_SKYTEC_OK} AND {_SQL_TQT_APROBADA})))")


# ----------------------------------------------------------------------------- v1.4.112: fecha_finalizado = día en que quedó FINALIZADA
# FINALIZADA depende de pcb_inventario, skytec_candados, tqt_test_runs y tqt_prueba_confirmada: un disparador no lo ve todo, así que se
# concilia en Python al arrancar, en cada lectura/evento del Inventario TQTR y al cerrar una prueba TQT o registrar Skytec.
# Fecha = la evidencia más reciente de las condiciones de FINALIZADA: primera prueba TQT aprobada (o, si solo hay prueba confirmada a
# mano, la menor entre la confirmación y la entrega `fecha_real`) y alta de sus candados en Skytec; sin evidencia, hoy. Nunca futura.
_SQL_FECHA_PRUEBA = ("COALESCE((SELECT date(MIN(r.updated), 'unixepoch', 'localtime') FROM tqt_test_runs r "
                     "WHERE (r.requested_card = t.id OR r.tarjeta_id = t.id) AND r.result IN ('aprobado', 'aprobado_con_advertencias')), "
                     "(SELECT MIN(date(pc.confirmada_en), COALESCE(date(t.fecha_real), date(pc.confirmada_en))) "
                     "FROM tqt_prueba_confirmada pc WHERE pc.tarjeta_id = t.id), '')")
_SQL_FECHA_SKYTEC = "COALESCE((SELECT date(MAX(sk.creado_en)) FROM skytec_candados sk WHERE sk.tarjeta_id = t.id), '')"
# v1.4.150: tras una devolución vale la primera prueba aprobada POSTERIOR a la recepción, no la de antes de entregarla
_SQL_FECHA_DEVOLUCION = ("COALESCE((SELECT date(MIN(r.updated), 'unixepoch', 'localtime') FROM tqt_test_runs r "
                         "WHERE (r.requested_card = t.id OR r.tarjeta_id = t.id) AND r.result IN ('aprobado', 'aprobado_con_advertencias') "
                         "AND r.created > (SELECT MAX(dv.recibida_ts) FROM tqt_devoluciones dv WHERE dv.tarjeta_id = t.id "
                         "AND COALESCE(dv.cierre, '') NOT LIKE 'cancelada%')), '')")
_FROM_FINALIZADA = ("FROM tarjetas_produccion t LEFT JOIN pcb_inventario p1 ON p1.id = t.pcb_r1_id "
                    "LEFT JOIN pcb_inventario p2 ON p2.id = t.pcb_r2_id LEFT JOIN pcb_inventario p3 ON p3.id = t.pcb_r3_id")
_TABLAS_FINALIZADA = ("tarjetas_produccion", "pcb_inventario", "skytec_candados", "tqt_test_runs", "tqt_prueba_confirmada",
                      "tqt_finalizada_manual", "tqt_devoluciones")


def _hay_tablas_finalizada(conn: sqlite3.Connection) -> bool:
    hay = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return (all(t in hay for t in _TABLAS_FINALIZADA)
            and "no_sirve_pcb_id" in {r[1] for r in conn.execute("PRAGMA table_info(tarjetas_produccion)")})


def ids_finalizadas(conn: sqlite3.Connection) -> set:
    """Ids de las tarjetas FINALIZADAS (misma regla que `finalizada` de la API). Vacío si faltan tablas."""
    if not _hay_tablas_finalizada(conn):
        return set()
    return {r[0] for r in conn.execute(f"SELECT t.id {_FROM_FINALIZADA} WHERE {_SQL_FINALIZADA}")}


def ids_devueltas(conn: sqlite3.Connection) -> set:
    """v1.4.114: ids de tarjetas con una devolución de almacén abierta (en revisión). Vacío si falta la tabla."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='tqt_devoluciones'").fetchone():
        return set()
    return {r[0] for r in conn.execute("SELECT DISTINCT tarjeta_id FROM tqt_devoluciones WHERE cerrada_en IS NULL AND tarjeta_id IS NOT NULL")}


def conciliar_devoluciones(conn: sqlite3.Connection) -> int:
    """v1.4.114: cierra las devoluciones abiertas cuya tarjeta ya tiene una prueba TQT aprobada (o con advertencias) POSTERIOR a la
    recepción: la tarjeta se revisó y se volvió a probar, así que puede quedar FINALIZADA otra vez. Devuelve cuántas cerró."""
    hay = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"tqt_devoluciones", "tqt_test_runs"} <= hay:
        return 0
    ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return conn.execute(
        "UPDATE tqt_devoluciones SET cerrada_en = ?, cerrada_por = 'sistema', cierre = 'Prueba TQT aprobada después de la revisión' "
        "WHERE cerrada_en IS NULL AND tarjeta_id IS NOT NULL AND EXISTS (SELECT 1 FROM tqt_test_runs r "
        "WHERE (r.requested_card = tqt_devoluciones.tarjeta_id OR r.tarjeta_id = tqt_devoluciones.tarjeta_id) "
        "AND r.result IN ('aprobado', 'aprobado_con_advertencias') AND r.created > tqt_devoluciones.recibida_ts)", (ahora,)).rowcount


def conciliar_fecha_finalizado(conn: sqlite3.Connection, recalcular: bool = False) -> Dict[str, int]:
    """Sella `fecha_finalizado` en las tarjetas FINALIZADAS que no la tienen y la limpia en las que ya no lo están (idempotente).
    `recalcular=True` (migración v1.4.112) vuelve a fechar también las FINALIZADAS que ya tenían fecha (era la de «completa»),
    tomando la más reciente entre esa fecha y la evidencia. Devuelve {'selladas', 'limpiadas'}."""
    if not _hay_tablas_finalizada(conn) or "fecha_finalizado" not in {r[1] for r in conn.execute("PRAGMA table_info(tarjetas_produccion)")}:
        return {"selladas": 0, "limpiadas": 0}
    conciliar_devoluciones(conn)   # v1.4.114: antes de calcular FINALIZADAS
    fin = sorted(ids_finalizadas(conn))
    previa = "COALESCE(t.fecha_finalizado, '')" if recalcular else "''"
    fecha = (f"MIN(date('now','localtime'), COALESCE(NULLIF(MAX({_SQL_FECHA_PRUEBA}, {_SQL_FECHA_SKYTEC}, {_SQL_FECHA_DEVOLUCION}, {previa}), ''), "
             "date('now','localtime')))")
    selladas = 0
    # v1.4.113: las FINALIZADAS a mano conservan su fecha (no se recalcula con Skytec/pruebas posteriores a la entrega);
    # si no tienen, toman la entrega (`fecha_real`) o, sin ella, el día en que se marcaron.
    manuales = {r[0] for r in conn.execute("SELECT tarjeta_id FROM tqt_finalizada_manual")}
    for tid in fin:
        if tid in manuales:
            cur = conn.execute(f"UPDATE tarjetas_produccion SET fecha_finalizado = (SELECT COALESCE(NULLIF({_SQL_FECHA_DEVOLUCION}, ''), NULLIF(date(t.fecha_real), ''), date(fm.marcada_en)) "
                               "FROM tarjetas_produccion t JOIN tqt_finalizada_manual fm ON fm.tarjeta_id = t.id WHERE t.id = ?) "
                               "WHERE id = ? AND fecha_finalizado IS NULL", (tid, tid))
            selladas += cur.rowcount
            continue
        f = conn.execute(f"SELECT {fecha} AS f, t.fecha_finalizado AS antes FROM tarjetas_produccion t WHERE t.id = ?", (tid,)).fetchone()
        if f[1] is None or (recalcular and f[0] != f[1]):
            conn.execute("UPDATE tarjetas_produccion SET fecha_finalizado = ? WHERE id = ?", (f[0], tid))
            selladas += 1
    marcas = ",".join("?" * len(fin))
    cur = conn.execute("UPDATE tarjetas_produccion SET fecha_finalizado = NULL WHERE fecha_finalizado IS NOT NULL"
                       + (f" AND id NOT IN ({marcas})" if fin else ""), fin)
    return {"selladas": selladas, "limpiadas": cur.rowcount}


def _fechar_finalizadas_v1_4_111(conn: sqlite3.Connection) -> None:
    """Una sola vez: `fecha_finalizado` pasa de «completa» a «FINALIZADA». Se refechan las FINALIZADAS (evidencia más reciente, ver
    arriba) y se limpia la fecha de las que no lo están. La marca en `ajustes` guarda «selladas/limpiadas»."""
    if not _hay_tablas_finalizada(conn):
        return
    conn.execute("CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL, "
                 "updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    if conn.execute("SELECT 1 FROM ajustes WHERE clave = 'fecha_finalizado_finalizada_v1_4_111'").fetchone():
        return
    r = conciliar_fecha_finalizado(conn, recalcular=True)
    conn.execute("INSERT INTO ajustes (clave, valor) VALUES ('fecha_finalizado_finalizada_v1_4_111', ?)", (f"{r['selladas']}/{r['limpiadas']}",))


# v1.3.65: antes de esta fecha bastaba PPON+POFF para «Validada»; desde v1.3.65 la tarjeta se valida explícitamente
_CORTE_VALIDA = "2026-10-12"

_SELECT_TARJETA = f"""
    SELECT
        t.id, t.lote_id, t.id_tarjeta_num,
        (SELECT codigo_lote FROM lotes_mensuales WHERE id=t.lote_id) AS lote_codigo,
        t.pcb_r1_id, t.pcb_r2_id, t.pcb_r3_id,
        COALESCE(p1.firmware, t.firmware_r1) AS firmware_r1, COALESCE(p2.firmware, t.firmware_r2) AS firmware_r2,
        p3.firmware AS firmware_r3,
        (SELECT GROUP_CONCAT(DISTINCT CASE WHEN v.comando IN ('PPON', 'POFF') AND v.creado_en < '{_CORTE_VALIDA}' THEN v.comando || '_ANT' ELSE v.comando END)
           FROM validaciones_ble v WHERE v.resultado = 'ok' AND v.comando IN ('PPON', 'POFF', 'VALIDACION_AUTO', 'VALIDACION_MANUAL', 'TARJETA_VALIDADA')
           AND (v.tarjeta_id = t.id OR v.pcb_id IN (t.pcb_r1_id, t.pcb_r2_id, t.pcb_r3_id))) AS _validacion,
        t.semana_produccion, t.fecha_proyectada, t.fecha_real, t.fecha_llegada, t.fecha_finalizado, t.gabinete, t.etiqueta_firma,
        t.created_at, t.updated_at,
        (SELECT COUNT(*) FROM skytec_candados sk WHERE sk.tarjeta_id = t.id
           AND ((sk.slot = 'R1' AND sk.mac = upper(p1.mac)) OR (sk.slot = 'R2' AND sk.mac = upper(p2.mac)))) AS _skytec,
        {_cols_pcb('p1', 'R1')},
        {_cols_pcb('p2', 'R2')},
        {_cols_pcb('p3', 'R3')},
        ({_SQL_TQT_APROBADA}) AS _tqt_aprobada,
        ({_SQL_FIN_MANUAL}) AS _fin_manual,
        t.no_sirve_pcb_id, t.no_sirve_motivo, t.no_sirve_en, t.no_sirve_por,
        dv.id AS _dev_id, dv.motivo AS _dev_motivo, dv.recibida_fecha AS _dev_fecha, dv.recibida_por AS _dev_por,
        dv.fecha_entrega_previa AS _dev_previa,
        (SELECT COUNT(*) FROM tqt_devoluciones d2 WHERE d2.tarjeta_id = t.id AND COALESCE(d2.cierre, '') NOT LIKE 'cancelada%') AS _dev_total,
        COALESCE(pr.soldadura, 'PENDIENTE') AS soldadura,
        COALESCE(pr.programacion, 'PENDIENTE') AS programacion,
        COALESCE(pr.prueba_pcb, 'PENDIENTE') AS prueba_pcb,
        COALESCE(pr.integracion, 'PENDIENTE') AS integracion,
        COALESCE(pr.prueba_final, 'PENDIENTE') AS prueba_final,
        COALESCE(pr.estado_general, 'PENDIENTE') AS estado_general
    FROM tarjetas_produccion t
    LEFT JOIN pcb_inventario p1 ON p1.id = t.pcb_r1_id
    LEFT JOIN pcb_inventario p2 ON p2.id = t.pcb_r2_id
    LEFT JOIN pcb_inventario p3 ON p3.id = t.pcb_r3_id
    LEFT JOIN pruebas_historial pr ON t.id = pr.tarjeta_id
    LEFT JOIN tqt_devoluciones dv ON dv.tarjeta_id = t.id AND dv.cerrada_en IS NULL
"""


def _fila_a_tarjeta(row: sqlite3.Row) -> Dict[str, Any]:
    """Fila SQL -> tarjeta enriquecida: objetos r1/r2/r3, `completa` (R1 y R2 presentes) y `sin_mac`."""
    d = dict(row)
    d["skytec"] = (d.pop("_skytec", 0) or 0) >= 2   # v1.4.60: R1 y R2 con su candado en Skytec (MAC vigente)
    for r in ("r1", "r2", "r3"):
        pid = d.get(f"pcb_{r}_id")
        version, serie, ciclo = d.pop(f"_{r}_version"), d.pop(f"_{r}_serie"), d.pop(f"_{r}_ciclo")
        apr, apr_en = bool(d.pop(f"_{r}_aprobada", 0)) and r == "r3", d.pop(f"_{r}_aprobada_en", None)
        d[r] = None if not pid else {
            "aprobada": apr, "aprobada_en": apr_en if apr else None,
            "id": pid, "tipo": r.upper(), "version": version, "serie": serie, "nombre": d.get(f"nombre_{r}"),
            "mac": d.get(f"mac_{r}"), "estado_ciclo": ciclo, "estado_pcb": d.get(f"estado_pcb_{r}"),
            "firmware": d.get(f"firmware_{r}"),
            "tarjeta_id": d["id"], "id_tarjeta_num": d["id_tarjeta_num"],
            "lote_id": d["lote_id"], "lote_codigo": d.get("lote_codigo"),
        }
    d["completa"] = bool(d["r1"] and d["r2"])
    ok = {x for x in (d.pop("_validacion", None) or "").split(",") if x}
    d["validacion"] = sorted({x[:4] for x in ok} & {"PPON", "POFF"})
    # v1.3.65: «Validada» = TARJETA_VALIDADA (confirmada en Pruebas y validación › Placas validadas);
    # la validación auto/manual es por placa. Compatibilidad: PPON+POFF anteriores a _CORTE_VALIDA siguen contando.
    if "TARJETA_VALIDADA" in ok:
        d["validada_modo"] = "manual" if "VALIDACION_MANUAL" in ok else "auto" if "VALIDACION_AUTO" in ok else "lote"
    else:
        d["validada_modo"] = "pruebas" if {"PPON_ANT", "POFF_ANT"} <= ok else None
    d["validada"] = d["validada_modo"] is not None
    d["sin_mac"] = [r.upper() for r in ("r1", "r2") if d[r] and not d[r]["mac"]]
    d["aprobada"] = bool(d.pop("_tqt_aprobada", 0))   # última prueba TQT = 'aprobado'
    lleno = lambda v: bool(str(v or "").strip())
    d["finalizada_manual"] = bool(d.pop("_fin_manual", 0))   # v1.4.113: FINALIZADA confirmada a mano (primeras tarjetas de la plataforma)
    ns_id = d.pop("no_sirve_pcb_id", None)
    ns_motivo, ns_en, ns_por = d.pop("no_sirve_motivo", None), d.pop("no_sirve_en", None), d.pop("no_sirve_por", None)
    d["no_sirve"] = None   # v1.4.113: la tarjeta no sirve por una de sus placas
    placa = next((r for r in ("r1", "r2", "r3") if ns_id and d[r] and d[r]["id"] == ns_id), None)
    if placa:   # la marca solo vale mientras la placa culpable siga en la tarjeta
        d["no_sirve"] = {"pcb_id": ns_id, "placa": placa.upper() if placa else None, "nombre": d[placa]["nombre"] if placa else None,
                         "motivo": ns_motivo, "en": ns_en, "por": ns_por}
    dev_id = d.pop("_dev_id", None)   # v1.4.114: devolución de almacén abierta (en revisión)
    dev = {k: d.pop(f"_dev_{k}", None) for k in ("motivo", "fecha", "por", "previa")}
    d["devoluciones"] = d.pop("_dev_total", 0) or 0
    d["devolucion"] = dict(dev, id=dev_id) if dev_id else None
    d["finalizada"] = not d["no_sirve"] and not d["devolucion"] and (d["finalizada_manual"] or bool(
        all(d[r] for r in ("r1", "r2", "r3"))
        and all(lleno(d[f"firmware_{r}"]) for r in ("r1", "r2", "r3")) and all(lleno(d[f"mac_{r}"]) for r in ("r1", "r2"))
        and d["skytec"] and d["aprobada"]))
    # v1.4.112: ENTREGADA = FINALIZADA + entregada a almacén (fecha_real). Una fecha_real sin FINALIZADA no cuenta.
    d["entregada"] = d["finalizada"] and lleno(d.get("fecha_real"))
    # v1.4.98: qué le falta para quedar FINALIZADA, por placa (misma regla que `finalizada`; vacío si ya lo está).
    # La R3 no lleva MAC ni versión visible: solo «programada» (firmware interno no vacío) y «aprobada».
    falt: List[Dict[str, str]] = []
    if not d["finalizada"]:
        # v1.4.150: antes estos dos bloqueos no se decían y la lista vacía se leía como «FINALIZADA»
        if d["no_sirve"]:
            falt.append({"placa": d["no_sirve"]["placa"], "motivo": "no_sirve"})
        if d["devolucion"]:
            falt.append({"placa": "TARJETA", "motivo": "devuelta"})
        for r in ("r1", "r2", "r3"):
            if not d[r]:
                falt.append({"placa": r.upper(), "motivo": "falta"})
                continue
            if r != "r3" and not lleno(d[f"mac_{r}"]):
                falt.append({"placa": r.upper(), "motivo": "sin_mac"})
            if not lleno(d[f"firmware_{r}"]):
                falt.append({"placa": r.upper(), "motivo": "sin_programar"})
        if not d["skytec"]:
            falt.append({"placa": "R1 y R2", "motivo": "sin_skytec"})
        if not d["aprobada"] and not d["devolucion"]:   # «devuelta» ya pide la prueba nueva
            falt.append({"placa": "TARJETA", "motivo": "sin_prueba_tqt"})
    d["faltantes"] = falt
    if d["r3"]:
        d["r3"]["programada"] = lleno(d["firmware_r3"])
    return d


def list_tarjetas(
    lote_id: Optional[int] = None,
    limit: int = 50,
    offset: int = 0,
    search: Optional[str] = None,
    estado: Optional[str] = None,
    estado_general: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path] = None,
) -> Tuple[List[Dict[str, Any]], int]:
    """Lista tarjetas con sus 5 etapas + estado_general, ranuras R1/R2/R3, búsqueda, filtro y paginación.
    `estado` es el parámetro heredado; `estado_general` el canónico (ambos aceptan alias antiguos)."""
    def _query(c):
        effective_lote_id = filtro_lote(c, lote_id, activo=True)
        params: List[Any] = [] if effective_lote_id is None else [effective_lote_id]
        where = ["1=1"] if effective_lote_id is None else ["t.lote_id = ?"]
        if search:
            # % y _ del usuario son literales (ESCAPE), no comodines
            lit = search.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
            like = f"%{lit}%"
            where.append("(t.id_tarjeta_num LIKE ? ESCAPE '!' OR p1.nombre LIKE ? ESCAPE '!' OR p1.mac LIKE ? ESCAPE '!' "
                         "OR p2.nombre LIKE ? ESCAPE '!' OR p2.mac LIKE ? ESCAPE '!' OR p3.nombre LIKE ? ESCAPE '!')")
            params.extend([like] * 6)
        filtro = normalizar_estado_general(estado_general or estado)
        if filtro:
            if filtro == "FINALIZADA":   # v1.4.94: estado derivado (R3 aprobada + prueba TQT aprobada + Skytec + 3 placas programadas)
                where.append(_SQL_FINALIZADA)
            elif filtro in ("ENTREGADA", "ENTREGADO"):   # v1.4.112: FINALIZADA + entregada a almacén
                where.append(f"{_SQL_FINALIZADA} AND TRIM(COALESCE(t.fecha_real, '')) <> ''")
            elif filtro == "PENDIENTE":
                where.append("COALESCE(pr.estado_general, 'PENDIENTE') = 'PENDIENTE'")
            else:
                where.append("pr.estado_general = ?")
                params.append(filtro)
        where_sql = " AND ".join(where)

        joins = ("LEFT JOIN pcb_inventario p1 ON p1.id = t.pcb_r1_id LEFT JOIN pcb_inventario p2 ON p2.id = t.pcb_r2_id "
                 "LEFT JOIN pcb_inventario p3 ON p3.id = t.pcb_r3_id LEFT JOIN pruebas_historial pr ON t.id = pr.tarjeta_id")
        total = c.execute(f"SELECT COUNT(*) AS total FROM tarjetas_produccion t {joins} WHERE {where_sql}", params).fetchone()["total"]
        rows = c.execute(
            f"{_SELECT_TARJETA} WHERE {where_sql} ORDER BY t.id DESC LIMIT ? OFFSET ?", params + [limit, offset]
        ).fetchall()
        return [_fila_a_tarjeta(r) for r in rows], total
    return _con_conn(conn, db_path, _query)


def get_tarjeta_by_id(tarjeta_id: int, conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Obtiene una tarjeta con su historial de pruebas por su ID primario."""
    def _q(c):
        w, a = clausula_lote(c, "t.lote_id")
        row = c.execute(f"{_SELECT_TARJETA} WHERE t.id = ?{w}", [tarjeta_id, *a]).fetchone()
        return _fila_a_tarjeta(row) if row else None
    return _con_conn(conn, db_path, _q)


def get_tarjeta_por_numero(lote_id: int, id_tarjeta_num: str, conn: Optional[sqlite3.Connection] = None,
                           db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Tarjeta de un lote por su número ('0011')."""
    def _q(c):
        row = c.execute(f"{_SELECT_TARJETA} WHERE t.lote_id = ? AND t.id_tarjeta_num = ?", (lote_id, id_tarjeta_num)).fetchone()
        return _fila_a_tarjeta(row) if row else None
    return _con_conn(conn, db_path, _q)


def find_tarjeta_by_mac(mac: str, conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Tarjeta (de cualquier lote) cuya PCB R1 o R2 tiene esa MAC. None si la MAC no existe o su PCB está suelta."""
    limpia = extract_mac(mac) or normalize_mac(mac)

    def _q(c):
        w, a = clausula_lote(c, "t.lote_id")
        row = c.execute(
            f"{_SELECT_TARJETA} WHERE (t.pcb_r1_id = (SELECT id FROM pcb_inventario WHERE mac = ?) "
            f"OR t.pcb_r2_id = (SELECT id FROM pcb_inventario WHERE mac = ?)){w} LIMIT 1", [limpia, limpia, *a]).fetchone()
        if not row:
            return None
        d = _fila_a_tarjeta(row)
        d["codigo_lote"] = c.execute("SELECT codigo_lote FROM lotes_mensuales WHERE id = ?", (d["lote_id"],)).fetchone()[0]
        d["match_tipo"] = "R1" if d["mac_r1"] == limpia else "R2"
        return d
    return _con_conn(conn, db_path, _q)


# ============================================================================
# Pruebas de calidad
# ============================================================================
def sincronizar_estado_pcb(c: sqlite3.Connection, tarjeta_id: int) -> None:
    """El estado de las PCB de la tarjeta se deriva de su etapa 'Prueba PCB' (FUNCIONAL / FALLA / PENDIENTE)."""
    fila = c.execute("SELECT prueba_pcb FROM pruebas_historial WHERE tarjeta_id = ?", (tarjeta_id,)).fetchone()
    estado = estado_pcb_desde_prueba(fila["prueba_pcb"] if fila else None)
    c.execute(
        "UPDATE pcb_inventario SET estado_pcb = ?, updated_at = datetime('now','localtime') WHERE id IN ("
        " SELECT pcb_r1_id FROM tarjetas_produccion WHERE id = ? UNION SELECT pcb_r2_id FROM tarjetas_produccion WHERE id = ?"
        " UNION SELECT pcb_r3_id FROM tarjetas_produccion WHERE id = ?)",
        (estado, tarjeta_id, tarjeta_id, tarjeta_id),
    )


def recalcular_general(c: sqlite3.Connection, tarjeta_id: int) -> str:
    """Deriva y guarda estado_general. Una tarjeta incompleta (sin R1 o sin R2) nunca puede quedar LIBERADA."""
    fila = c.execute(
        "SELECT pr.soldadura, pr.programacion, pr.prueba_pcb, pr.integracion, pr.prueba_final, "
        "t.pcb_r1_id, t.pcb_r2_id FROM tarjetas_produccion t "
        "LEFT JOIN pruebas_historial pr ON pr.tarjeta_id = t.id WHERE t.id = ?", (tarjeta_id,)).fetchone()
    general = derivar_estado_general([fila[k] for k in ETAPA_KEYS])
    if general == "LIBERADO" and not (fila["pcb_r1_id"] and fila["pcb_r2_id"]):
        general = "EN PROCESO"
    c.execute("UPDATE pruebas_historial SET estado_general = ? WHERE tarjeta_id = ?", (general, tarjeta_id))
    return general


def _aplicar_prueba(c: sqlite3.Connection, tarjeta: sqlite3.Row, etapa: str, estado: str, operador: Optional[str]) -> None:
    """Actualiza una etapa, recalcula estado_general y estado de las PCB. Sin commit."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("INSERT OR IGNORE INTO pruebas_historial (tarjeta_id, updated_at) VALUES (?, ?)", (tarjeta["id"], now_str))
    anterior = c.execute(f"SELECT {etapa} FROM pruebas_historial WHERE tarjeta_id = ?", (tarjeta["id"],)).fetchone()[0]
    c.execute(f"UPDATE pruebas_historial SET {etapa} = ?, updated_at = ? WHERE tarjeta_id = ?", (estado, now_str, tarjeta["id"]))  # etapa viene de la lista blanca ETAPA_KEYS
    general = recalcular_general(c, tarjeta["id"])
    sincronizar_estado_pcb(c, tarjeta["id"])
    log_evento("PRUEBA", tarjeta["lote_id"], tarjeta["id_tarjeta_num"], f"{etapa}: {anterior} -> {estado} (general: {general})",
               operador, conn=c)


def get_pruebas(tarjeta_id: int, conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Devuelve las 5 etapas y el estado general de una tarjeta."""
    t = get_tarjeta_by_id(tarjeta_id, conn, db_path)
    if not t:
        return None
    return {"tarjeta_id": t["id"], "id_tarjeta_num": t["id_tarjeta_num"],
            **{k: t[k] for k in ETAPA_KEYS}, "estado_general": t["estado_general"]}


def set_prueba(
    tarjeta_id: int, etapa: str, estado: str, operador: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Registra el estado de UNA etapa. Devuelve la tarjeta actualizada o None si no existe.
    Lanza ValueError si la etapa o el estado son inválidos."""
    etapa_k = normalizar_etapa(etapa)
    estado_n = normalizar_estado_prueba(estado)

    def _exec(c):
        w, a = clausula_lote(c, "lote_id")
        t = c.execute("SELECT id, lote_id, id_tarjeta_num FROM tarjetas_produccion WHERE id = ?" + w, [tarjeta_id, *a]).fetchone()
        if not t:
            return None
        _aplicar_prueba(c, t, etapa_k, estado_n, operador)
        return get_tarjeta_by_id(tarjeta_id, c)
    return _con_conn(conn, db_path, _exec, escribe=True)


# ============================================================================
# Estadísticas para Monitor
# ============================================================================
def get_stats(lote_id: Optional[int] = None, conn: Optional[sqlite3.Connection] = None, db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Estadísticas del lote (activo por defecto). funcionales=LIBERADO, defectuosas=DETENIDO,
    en_revision=RETRABAJO, pendientes=PENDIENTE, en_proceso=EN PROCESO. `inventario` = PCB DISPONIBLES por tipo."""
    def _query(c):
        lid = filtro_lote(c, lote_id, activo=True)
        w, a = (" AND COALESCE(t.lote_id,p.lote_id)=?", [lid]) if lid is not None else ("", [])
        disponibles = {"R1": 0, "R2": 0, "R3": 0}
        for r in c.execute("SELECT p.tipo, COUNT(*) n FROM pcb_inventario p LEFT JOIN tarjetas_produccion t "
                           "ON p.id IN (t.pcb_r1_id,t.pcb_r2_id,t.pcb_r3_id) WHERE p.estado_ciclo = 'DISPONIBLE'" + w + " GROUP BY p.tipo", a):
            disponibles[r["tipo"]] = r["n"]
        target = {"id": None, "codigo_lote": "Todos los lotes"} if lid is None else get_lote_by_id(lid, c)
        if not target:
            return {"lote_id": None, "codigo_lote": "Sin Lote", "total_tarjetas": 0, "funcionales": 0, "defectuosas": 0,
                    "en_revision": 0, "pendientes": 0, "en_proceso": 0, "porcentaje_aprobacion": 0.0,
                    "total_r1_escaneados": 0, "total_r2_escaneados": 0, "total_r3_escaneados": 0,
                    "incompletas": 0, "inventario": disponibles}
        row = c.execute(
            """
            SELECT
                COUNT(t.id) AS total,
                SUM(CASE WHEN p.estado_general = 'LIBERADO' THEN 1 ELSE 0 END) AS liberadas,
                SUM(CASE WHEN p.estado_general = 'DETENIDO' THEN 1 ELSE 0 END) AS detenidas,
                SUM(CASE WHEN p.estado_general = 'RETRABAJO' THEN 1 ELSE 0 END) AS retrabajo,
                SUM(CASE WHEN p.estado_general = 'EN PROCESO' THEN 1 ELSE 0 END) AS en_proceso,
                SUM(CASE WHEN p.estado_general IS NULL OR p.estado_general = 'PENDIENTE' THEN 1 ELSE 0 END) AS pendientes,
                SUM(CASE WHEN t.pcb_r1_id IS NOT NULL THEN 1 ELSE 0 END) AS r1,
                SUM(CASE WHEN t.pcb_r2_id IS NOT NULL THEN 1 ELSE 0 END) AS r2,
                SUM(CASE WHEN t.pcb_r3_id IS NOT NULL THEN 1 ELSE 0 END) AS r3,
                SUM(CASE WHEN t.pcb_r1_id IS NULL OR t.pcb_r2_id IS NULL THEN 1 ELSE 0 END) AS incompletas
            FROM tarjetas_produccion t LEFT JOIN pruebas_historial p ON t.id = p.tarjeta_id
            WHERE (? IS NULL OR t.lote_id = ?)
            """,
            (lid, lid),
        ).fetchone()
        total = row["total"] or 0
        liberadas = row["liberadas"] or 0
        return {
            "lote_id": target["id"], "codigo_lote": target["codigo_lote"], "total_tarjetas": total,
            "funcionales": liberadas, "defectuosas": row["detenidas"] or 0, "en_revision": row["retrabajo"] or 0,
            "pendientes": row["pendientes"] or 0, "en_proceso": row["en_proceso"] or 0,
            "porcentaje_aprobacion": round(liberadas / total * 100.0, 2) if total else 0.0,
            "total_r1_escaneados": row["r1"] or 0, "total_r2_escaneados": row["r2"] or 0,
            "total_r3_escaneados": row["r3"] or 0, "incompletas": row["incompletas"] or 0, "inventario": disponibles,
        }
    return _con_conn(conn, db_path, _query)
