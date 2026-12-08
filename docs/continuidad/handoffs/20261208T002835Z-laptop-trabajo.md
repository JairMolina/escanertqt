# Handoff TQT-Web — 20261208T002835Z-laptop-trabajo

> Generado por cm-continuidad 1.2.0. La memoria localiza; Git y los hashes son la evidencia.

| Campo | Valor |
|---|---|
| Proyecto | TQT-Web |
| Equipo de origen | laptop-trabajo |
| Destino declarado | casa |
| Cierre (UTC) | 2026-12-08T00:28:35.595464+00:00 |
| Ubicación | git · ruta en origen `C:\Users\usuario\Mi unidad\Inventario TQT\work\tqt-hw2-20261204` |
| Remoto | https://github.com/JairMolina/escanertqt |
| Rama de trabajo | r1-ota-web-1.4.122 |
| Rama publicada | — (—) |
| Commit confirmado | `ver commit que contiene este archivo` |
| Trabajo parcial | sí |
| Estado global | **COPIA DEL REPOSITORIO (el estado final verificado está en CM y en la copia local)** |

## Resumen
Web 1.4.126 desplegada en producción (R1: Programación STM32/ESP32 separadas, por cable o por Bluetooth, con etapas visibles; Pruebas TQT con AMP; Comandos con FW 5.0). En la R1 0085 (HW 3.0) se probó el regreso al origen: funciona al cerrar, pero al abrir no cortaba porque la detección usaba un cero fijo. Se implementó y probó en emulador el FW 5.0 con trama S38 (AMP:n/AMPMAX, DIR, CAUSA, MS, MSPICO, MSREF, SAL y CRC), y se subió a la web de producción como beta; falta cargarlo a la 0085.

## Trabajo realizado
- Web 1.4.126 (main 643c462): pestañas STM32 y ESP32 de la R1, cada una por cable o por Bluetooth, sin mezclarse; etapas visibles de la OTA (ota_pasos.js, r1_stm_ble.js).
- Web 1.4.126: Pruebas TQT muestra 30 sensores con AMP; Comandos usa la 5.0 como referencia, con HW 2.0/3.0/4.0.
- Despliegue en la Orange Pi: respaldo de la BD en servidor/data/respaldos/web-1.4.126-20261207-161745; 2 archivos reescritos como orangepi con 'sudo -u orangepi'; git reset --mixed 643c462; contenedor healthy; la app y el agente reportan 1.4.126.
- R1 0085 en físico: comandos por GPS 40/43 (las otras 3 son INT_n:3) y por BLE 10/10; AMP 0.7 A al abrir y 1.0-1.2 A al cerrar; regreso al origen al cerrar: corta con 4.4 A y regresa a abierto. Al abrir NO corta ni con 4.9 A, por la detección contra ADC_OFFSET fijo. PARO_C quedó en 0.
- FW 5.0 con trama S38 en STM32CUBEIDE/PCB_TQT_R1_PRINCIPA_WH-V2-3-4_FW-V5.0 (Drive), con respaldo previo en respaldo/2026-12-07_antes_diagnostico_S38:
-   - $SMSG=AMP:n (base 4.0 A, n de 0.0 a 6.0, err 24 si el valor no es válido) y AMP:?; la detección usa el cero medido al arrancar.
-   - Campos AMPMAX, DIR, CAUSA (0-6), MS, MSPICO (2 A), MSREF (aprende 10 movimientos y se congela; MSREF:0 la borra) y SAL, más CRC-16/CCITT-FALSE al final.
-   - Los datos nuevos van en un bloque de EEPROM de 8 bytes en 0x0100; buffers de 320 a 400.
-   - Documentado en LEEME_FW_5.0.md.
- HEX S38 subido a producción como beta: id 94602de29bbab61bd7947ef2, archivo r1_multihw_fw50_S38.hex; en la web su huella empieza con a28f540e (la anterior, ffa42afd).
- Análisis de la tarjeta 34 (FW 4.2, en un vehículo): err 25 y 26 no existen en ningún FW de la R1 del 3.1 al 5.0, y el paso de TQT 0 a 5 es imposible con el código 4.2 disponible. La conclusión es que esa placa probablemente tiene otro build.

## Pruebas efectuadas
- python -m unittest discover -s tests (suite web completa) -> Ran 1202, OK (skipped=10)
- tests/ota_pasos.test.cjs 3/3; comandos_core.test.cjs 9/9; test_qa_version_hoy + test_r1_ota 17/17 después del merge
- ESP32_BLE_SERIAL/PCB_TQT_R1_HW-V2-3-4_FW-V5.0/pruebas/test_diagnostico_s38.py (Unicorn; PYTHONPATH=Documents/Codex/2026-10-19/new-chat/work/r1-test-deps) -> 50 de 50 (diagnostico_s38.log)
- pruebas/test_app.py con el binario Release real -> 18 de 18
- Compilación de Debug y Release con STM32CubeIDE 2.1, sin advertencias; Release: text 35864, bss 21560
- Producción: contenedor healthy; APP_VERSION y AGENT_VERSION en 1.4.126

## Tareas incompletas
- OTA de la R1 0085 al FW S38 desde la web: Programación > TQT R1 > STM32 > Por Bluetooth, la opción cuya huella termina en '0e' (a28f540e). La MAC BLE de la 0085 es 8c:8c:29:c3:f7:02.
- Verificar por COM7 (57600, puerto GPS de la 0085):
-   - trama S38 y su CRC, y el largo real de la trama;
-   - AMP:?, AMP:2.4, un valor no válido (err 24) y regresar a AMP:0;
-   - MSREF:? y algunos movimientos con DIR, CAUSA, MS y SAL;
-   - el corte frenando a mano al abrir y al cerrar (debe ser simétrico).
-   - El script scratchpad r1ser.py ya acepta S38.
- La web y el agente aún leen S29/S30: actualizar el contrato a S38 (campos nuevos), el catálogo de errores (24 = valor fuera de rango AMP/MSREF) y comandos_r1.json (AMP:n, AMP:?, MSREF:0, MSREF:?). Además, Pruebas TQT debe mandar MSREF:0 al terminar la prueba de banco.
- Confirmar que el rastreador acepta un AT$POST de hasta ~345 caracteres.
- Pendientes anteriores: aprobar las betas 4.9/5.0; las estaciones deben volver a descargar el agente 1.4.126.

## Decisiones tomadas
- La línea se queda en 5.0 (no 5.0.1): todavía no se programa ninguna placa en serie.
- AMP:n suma a una base de 4.0 A (0.0-6.0); el campo AMPMAX muestra el límite activo.
- MSREF opción B: lo aprende la tarjeta con 10 movimientos exitosos por dirección y después se congela. MSREF:0 la borra (Reset_44 también, pero restablece todo).
- Se agregaron SAL y CRC; la trama queda en S38.
- Error 24 para valores no válidos; no se usan 25 ni 26, porque ya salen en la plataforma.

## Problemas abiertos
- La tarjeta 34 (FW 4.2, instalada en un carro) reporta err 25 con TQT 5 sin pasar por 1/3, y el perno se queda a medio camino. Sin su binario no se puede saber la causa exacta; no hay acceso físico.
- La EEPROM de la R1 es genérica en el esquemático: no se conoce el tamaño de página. Por eso los datos nuevos van en un bloque aparte de 8 bytes.

## Decisiones pendientes del titular
- Si se actualizan la web y el agente a S38 (despliegue nuevo).
- Qué AMP:n usar por defecto en campo: la 0085 llega a 4.9 A frenada a fondo.

## Siguiente paso exacto
Con la 0085 conectada (COM7 GPS, COM3 ESP32): el titular hace la OTA STM32 por Bluetooth con la opción '0e' desde la web; después correr en el scratchpad python con r1ser.R1('COM7').cmd('$SMSG=Status') y validar S38/CRC, seguir con AMP/MSREF y la prueba de frenado.

## Cambios incluidos
- Modificados: 0 · Nuevos: 0 · Eliminados: 0
- Excluidos (no publicados):
—

## Archivos y hashes
| Ruta | SHA-256 | Bytes |
|---|---|---|
| — | | |

## Líneas de trabajo del proyecto
Sin líneas declaradas en el manifiesto (solo la rama de trabajo).

## Archivos externos (Drive u otras raíces)
Ninguno declarado.

## Procesos y bases de datos
Sin procesos del proyecto detectados.
Sin contenedores Compose del proyecto.
Sin bases de datos detectadas.

## Respaldo y sincronización
- Copia local: PENDIENTE C:\Users\usuario\AppData\Local\cm-continuidad\TQT-Web\handoffs\handoff-20261208T002835Z-laptop-trabajo.md
- Git: PENDIENTE 
- CM: — 
- Externos: — 

## Fallos y avisos
- Inspección de procesos no disponible en este sistema; revisar manualmente.

## Manifiesto
```json
{
  "formato": "cm-continuidad/1",
  "version": "1.2.0",
  "id": "20261208T002835Z-laptop-trabajo",
  "proyecto": {
    "nombre": "TQT-Web",
    "identificado_por": "manifiesto",
    "manifiesto": "docs/continuidad/proyecto.json"
  },
  "equipo_origen": "laptop-trabajo",
  "destino": "casa",
  "fecha_cierre_utc": "2026-12-08T00:28:35.595464+00:00",
  "ubicacion": {
    "tipo": "git",
    "ruta_origen": "C:\\Users\\usuario\\Mi unidad\\Inventario TQT\\work\\tqt-hw2-20261204",
    "nota": "ruta informativa; identificar por nombre de proyecto y remoto"
  },
  "git": {
    "remoto": "https://github.com/JairMolina/escanertqt",
    "remoto_normalizado": "github.com/jairmolina/escanertqt",
    "rama_trabajo": "r1-ota-web-1.4.122",
    "verificado_remoto": false,
    "nombre_remoto": "origin"
  },
  "cambios": {
    "modificados": [],
    "nuevos": [],
    "eliminados": [],
    "excluidos": [],
    "parcial": true
  },
  "archivos": [],
  "externos": [],
  "sesion": {
    "resumen": "Web 1.4.126 desplegada en producción (R1: Programación STM32/ESP32 separadas, por cable o por Bluetooth, con etapas visibles; Pruebas TQT con AMP; Comandos con FW 5.0). En la R1 0085 (HW 3.0) se probó el regreso al origen: funciona al cerrar, pero al abrir no cortaba porque la detección usaba un cero fijo. Se implementó y probó en emulador el FW 5.0 con trama S38 (AMP:n/AMPMAX, DIR, CAUSA, MS, MSPICO, MSREF, SAL y CRC), y se subió a la web de producción como beta; falta cargarlo a la 0085.",
    "realizado": [
      "Web 1.4.126 (main 643c462): pestañas STM32 y ESP32 de la R1, cada una por cable o por Bluetooth, sin mezclarse; etapas visibles de la OTA (ota_pasos.js, r1_stm_ble.js).",
      "Web 1.4.126: Pruebas TQT muestra 30 sensores con AMP; Comandos usa la 5.0 como referencia, con HW 2.0/3.0/4.0.",
      "Despliegue en la Orange Pi: respaldo de la BD en servidor/data/respaldos/web-1.4.126-20261207-161745; 2 archivos reescritos como orangepi con 'sudo -u orangepi'; git reset --mixed 643c462; contenedor healthy; la app y el agente reportan 1.4.126.",
      "R1 0085 en físico: comandos por GPS 40/43 (las otras 3 son INT_n:3) y por BLE 10/10; AMP 0.7 A al abrir y 1.0-1.2 A al cerrar; regreso al origen al cerrar: corta con 4.4 A y regresa a abierto. Al abrir NO corta ni con 4.9 A, por la detección contra ADC_OFFSET fijo. PARO_C quedó en 0.",
      "FW 5.0 con trama S38 en STM32CUBEIDE/PCB_TQT_R1_PRINCIPA_WH-V2-3-4_FW-V5.0 (Drive), con respaldo previo en respaldo/2026-12-07_antes_diagnostico_S38:",
      "  - $SMSG=AMP:n (base 4.0 A, n de 0.0 a 6.0, err 24 si el valor no es válido) y AMP:?; la detección usa el cero medido al arrancar.",
      "  - Campos AMPMAX, DIR, CAUSA (0-6), MS, MSPICO (2 A), MSREF (aprende 10 movimientos y se congela; MSREF:0 la borra) y SAL, más CRC-16/CCITT-FALSE al final.",
      "  - Los datos nuevos van en un bloque de EEPROM de 8 bytes en 0x0100; buffers de 320 a 400.",
      "  - Documentado en LEEME_FW_5.0.md.",
      "HEX S38 subido a producción como beta: id 94602de29bbab61bd7947ef2, archivo r1_multihw_fw50_S38.hex; en la web su huella empieza con a28f540e (la anterior, ffa42afd).",
      "Análisis de la tarjeta 34 (FW 4.2, en un vehículo): err 25 y 26 no existen en ningún FW de la R1 del 3.1 al 5.0, y el paso de TQT 0 a 5 es imposible con el código 4.2 disponible. La conclusión es que esa placa probablemente tiene otro build."
    ],
    "pruebas": [
      "python -m unittest discover -s tests (suite web completa) -> Ran 1202, OK (skipped=10)",
      "tests/ota_pasos.test.cjs 3/3; comandos_core.test.cjs 9/9; test_qa_version_hoy + test_r1_ota 17/17 después del merge",
      "ESP32_BLE_SERIAL/PCB_TQT_R1_HW-V2-3-4_FW-V5.0/pruebas/test_diagnostico_s38.py (Unicorn; PYTHONPATH=Documents/Codex/2026-10-19/new-chat/work/r1-test-deps) -> 50 de 50 (diagnostico_s38.log)",
      "pruebas/test_app.py con el binario Release real -> 18 de 18",
      "Compilación de Debug y Release con STM32CubeIDE 2.1, sin advertencias; Release: text 35864, bss 21560",
      "Producción: contenedor healthy; APP_VERSION y AGENT_VERSION en 1.4.126"
    ],
    "pendientes": [
      "OTA de la R1 0085 al FW S38 desde la web: Programación > TQT R1 > STM32 > Por Bluetooth, la opción cuya huella termina en '0e' (a28f540e). La MAC BLE de la 0085 es 8c:8c:29:c3:f7:02.",
      "Verificar por COM7 (57600, puerto GPS de la 0085):",
      "  - trama S38 y su CRC, y el largo real de la trama;",
      "  - AMP:?, AMP:2.4, un valor no válido (err 24) y regresar a AMP:0;",
      "  - MSREF:? y algunos movimientos con DIR, CAUSA, MS y SAL;",
      "  - el corte frenando a mano al abrir y al cerrar (debe ser simétrico).",
      "  - El script scratchpad r1ser.py ya acepta S38.",
      "La web y el agente aún leen S29/S30: actualizar el contrato a S38 (campos nuevos), el catálogo de errores (24 = valor fuera de rango AMP/MSREF) y comandos_r1.json (AMP:n, AMP:?, MSREF:0, MSREF:?). Además, Pruebas TQT debe mandar MSREF:0 al terminar la prueba de banco.",
      "Confirmar que el rastreador acepta un AT$POST de hasta ~345 caracteres.",
      "Pendientes anteriores: aprobar las betas 4.9/5.0; las estaciones deben volver a descargar el agente 1.4.126."
    ],
    "decisiones": [
      "La línea se queda en 5.0 (no 5.0.1): todavía no se programa ninguna placa en serie.",
      "AMP:n suma a una base de 4.0 A (0.0-6.0); el campo AMPMAX muestra el límite activo.",
      "MSREF opción B: lo aprende la tarjeta con 10 movimientos exitosos por dirección y después se congela. MSREF:0 la borra (Reset_44 también, pero restablece todo).",
      "Se agregaron SAL y CRC; la trama queda en S38.",
      "Error 24 para valores no válidos; no se usan 25 ni 26, porque ya salen en la plataforma."
    ],
    "problemas": [
      "La tarjeta 34 (FW 4.2, instalada en un carro) reporta err 25 con TQT 5 sin pasar por 1/3, y el perno se queda a medio camino. Sin su binario no se puede saber la causa exacta; no hay acceso físico.",
      "La EEPROM de la R1 es genérica en el esquemático: no se conoce el tamaño de página. Por eso los datos nuevos van en un bloque aparte de 8 bytes."
    ],
    "decisiones_pendientes": [
      "Si se actualizan la web y el agente a S38 (despliegue nuevo).",
      "Qué AMP:n usar por defecto en campo: la 0085 llega a 4.9 A frenada a fondo."
    ],
    "siguiente": "Con la 0085 conectada (COM7 GPS, COM3 ESP32): el titular hace la OTA STM32 por Bluetooth con la opción '0e' desde la web; después correr en el scratchpad python con r1ser.R1('COM7').cmd('$SMSG=Status') y validar S38/CRC, seguir con AMP/MSREF y la prueba de frenado."
  },
  "entorno": {
    "procesos": [],
    "contenedores": [],
    "bases_datos": {
      "detectadas": [],
      "respaldo": null
    }
  },
  "respaldo": {
    "local": {
      "estado": "PENDIENTE",
      "ruta": "C:\\Users\\usuario\\AppData\\Local\\cm-continuidad\\TQT-Web\\handoffs\\handoff-20261208T002835Z-laptop-trabajo.md"
    },
    "git": {
      "estado": "PENDIENTE"
    }
  },
  "fallos": [],
  "avisos": [
    "Inspección de procesos no disponible en este sistema; revisar manualmente."
  ],
  "estado_global": "COPIA DEL REPOSITORIO (el estado final verificado está en CM y en la copia local)",
  "lineas": []
}
```
