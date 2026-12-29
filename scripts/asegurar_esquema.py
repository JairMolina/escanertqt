"""Crea o actualiza TODAS las tablas de la web de una vez (normalmente cada módulo lo hace la primera vez que se abre).

Se corre dentro del contenedor, con la versión de la web ya desplegada, antes de scripts/fusion_contingencia.py:
  docker exec -i -w /app -e PYTHONPATH=/app <contenedor> python - < scripts/asegurar_esquema.py
Usa las mismas funciones que la web, no toca datos y puede repetirse. Ver docs/CONTINGENCIA_LOCAL_20261221.md
"""
import importlib

SERVICIOS = ("activos antijammer caiquen caiquen_parejas costeo etiquetas_libres inventario_tqtr materiales sigfox speedlocker "
             "tpms dymo_remoto r3_impresas native_ble pruebas_auto stm32_programming test_station").split()
CON_CONEXION = {"antijammer_parejas": "_asegurar", "cable_r3_auto": "_init", "usuarios": "_asegurar_tabla", "esp32_firmware": "ensure",
                "esp32_ota": "ensure", "r2_enrollment": "ensure", "r2_programming": "ensure"}


def main():
    from app.config import settings
    from app.database import db
    db.init_db()
    for m in SERVICIOS:
        mod = importlib.import_module("app.services." + m)
        next(getattr(mod, f) for f in ("init", "_asegurar", "asegurar") if hasattr(mod, f))()
    importlib.import_module("app.routers.validacion").init()
    for m, f in CON_CONEXION.items():
        with db.get_db() as c:
            getattr(importlib.import_module("app.services." + m), f)(c)
    with db.get_db() as c:
        n = c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]
    print(f"Esquema completo: {n} tablas, web {settings.APP_VERSION}")


if __name__ == "__main__":
    main()
