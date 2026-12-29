"""v1.4.149: qué etiquetas R3 ya se imprimieron (ventana «Imprimir lote de R3 en DYMO» de /dymo).

Dos fuentes que se unen al leer, sin migrar datos: `dymo_r3_impresas` (lo que avisa el navegador) y los trabajos «impresa»
de la DYMO compartida (`dymo_trabajos`, aunque el navegador se cierre antes de avisar). Manda la fecha más reciente.
Regla de `veces`: el MÁXIMO de las dos fuentes (no la suma), para no contar doble una impresión remota confirmada.
"""
import json
import time
from typing import Any, Dict, List, Optional

from app.database import db
from app.services import dymo_remoto


def init() -> None:
    dymo_remoto.init()
    with db.get_db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS dymo_r3_impresas (nombre TEXT PRIMARY KEY, impresa_en TEXT NOT NULL, "
                  "impresa_por TEXT, aprobada INTEGER NOT NULL DEFAULT 0, veces INTEGER NOT NULL DEFAULT 1)")


def _marcas(c) -> Dict[str, Dict[str, Any]]:
    """{nombre: marca} con las dos fuentes unidas. En la cola cada envío (grupo) cuenta una vez, sin importar las copias."""
    cola: Dict[str, Dict[str, Any]] = {}
    for r in c.execute("SELECT tipo, params, operador, MAX(actualizado) AS t FROM dymo_trabajos "
                       "WHERE estado = 'impresa' AND tipo IN ('r3', 'r3_aprobada') GROUP BY COALESCE(grupo, id) ORDER BY t"):
        try:
            nombres = set(json.loads(r["params"]).get("nombres") or [])
        except (ValueError, TypeError, AttributeError):
            continue
        en = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["t"]))
        for n in (x for x in nombres if "-R3-" in str(x)):   # la misma tira sirve para R1/R2 sueltas: no cuentan
            cola[n] = {"impresa_en": en, "impresa_por": r["operador"], "impresa_aprobada": r["tipo"] == "r3_aprobada",
                       "veces": cola.get(n, {}).get("veces", 0) + 1}
    out = dict(cola)
    for r in c.execute("SELECT nombre, impresa_en, impresa_por, aprobada, veces FROM dymo_r3_impresas"):
        propia = {"impresa_en": r["impresa_en"], "impresa_por": r["impresa_por"], "impresa_aprobada": bool(r["aprobada"]), "veces": r["veces"]}
        q = cola.get(r["nombre"])
        if q:
            reciente = propia if propia["impresa_en"] >= q["impresa_en"] else q
            propia = dict(reciente, veces=max(propia["veces"], q["veces"]))
        out[r["nombre"]] = propia
    return {n: dict(impresa=True, **m) for n, m in out.items()}


def listar() -> Dict[str, Any]:
    """Marcas de toda R3 impresa, esté aprobada o no."""
    init()
    with db.get_db() as c:
        marcas = _marcas(c)
    return {"marcas": marcas, "n": len(marcas)}


def marcar(nombres: List[str], aprobada: bool, operador: Optional[str]) -> Dict[str, Any]:
    """Registra la impresión de las R3 que existen en pcb_inventario; las demás se ignoran."""
    nombres = list(dict.fromkeys(nombres))
    init()
    with db.transaction() as c:
        huecos = ",".join("?" * len(nombres))   # solo signos «?»: los nombres van como parámetros
        existen = [r["nombre"] for r in c.execute(
            f"SELECT nombre FROM pcb_inventario WHERE tipo = 'R3' AND nombre IN ({huecos})", nombres)]
        c.executemany(
            "INSERT INTO dymo_r3_impresas (nombre, impresa_en, impresa_por, aprobada) VALUES (?, datetime('now','localtime'), ?, ?) "
            "ON CONFLICT(nombre) DO UPDATE SET impresa_en = excluded.impresa_en, impresa_por = excluded.impresa_por, "
            "aprobada = excluded.aprobada, veces = veces + 1", [(n, operador, int(aprobada)) for n in existen])
        marcas = _marcas(c)
    hechas = {n: marcas[n] for n in existen}
    return {"ok": True, "n": len(hechas), "marcas": hechas}
