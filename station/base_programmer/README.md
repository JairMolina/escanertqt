# Programador de bases TQT

Interfaz Windows autónoma, motores locales y construcción reproducible del catálogo desde originales. Guía de operación, versiones internas, matriz de HW, construcción y límites físicos en [docs/PROGRAMADOR_BASES.md](../../docs/PROGRAMADOR_BASES.md).

`app.py` ofrece la interfaz y el proceso esptool aislado; `core.py` valida imágenes y coordina la sesión. Se reutiliza el motor de lectura/verificación J-Link de `firmware/r1_base_generica/programar_stm32.py`. `build.ps1` genera y verifica el ejecutable. No usa credenciales, DB o conexión web en tiempo de programación.
