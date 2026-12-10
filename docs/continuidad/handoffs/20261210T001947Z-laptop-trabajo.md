# Handoff TQT-Web — 20261210T001947Z-laptop-trabajo

> Generado por cm-continuidad 1.2.0. La memoria localiza; Git y los hashes son la evidencia.

| Campo | Valor |
|---|---|
| Proyecto | TQT-Web |
| Equipo de origen | laptop-trabajo |
| Destino declarado | casa |
| Cierre (UTC) | 2026-12-10T00:19:47.643798+00:00 |
| Ubicación | git · ruta en origen `C:\Users\usuario\Mi unidad\Inventario TQT\work\tqt-hw2-20261204` |
| Remoto | https://github.com/JairMolina/escanertqt |
| Rama de trabajo | fw-multihw-estado-1.4.130 |
| Rama publicada | — (—) |
| Commit confirmado | `ver commit que contiene este archivo` |
| Trabajo parcial | no |
| Estado global | **COPIA DEL REPOSITORIO (el estado final verificado está en CM y en la copia local)** |

## Resumen
Web TQT 1.4.133, 1.4.134 y 1.4.135 desplegadas en producción. Ahora la R1 solo sale Actualizada con el STM32 y el ESP32 al día, el ESP32 de la R1 se elige por HW con indicador propio, y existe una base genérica de la R1 HW 3.0 (ESP32 5.0 + STM32 4.9) para grabar en serie y dar de alta por Bluetooth en la web.

## Trabajo realizado
- 1.4.133 (main f0730b6): Programación R1 en verde solo con STM32 y ESP32 al día; Falta ESP32 en morado y Falta STM32 en azul. La versión del ESP32 sale de la bitácora (ESP32_PROGRAMADA / ESP32_OTA_VERIFICADA), con esp32_fw y esp32_vigente en /api/pcb y /api/stm32/estado
- 1.4.134 (main 4d0c4ac): hw_compat por binario ESP32 R1 (TQT_R1_ESP_V5_0.json = 2.0,3.0,4.0; ESP32_BLE_SERIAL.json = 3.0), catálogo y vigente por HW, indicador del ESP32 en la pestaña ESP32 de la R1
- 1.4.135 (main c857969): base genérica R1 HW 3.0 en firmware/r1_base_generica (generador tools/r1_base_generica.py, programar_esp32.ps1, programar_stm32.py/.cmd, LEEME.md) y alta BLE de la R1 genérica (r2_enrollment.prepare_r1)
- Copia para el titular en Mi unidad/ESP32_BLE_SERIAL/TQT_R1_Base_Generica_HW30/
- Respaldos de la BD antes de cada despliegue: /backups/web-1.4.133-20261208-173257, web-1.4.134-20261208-182420 y web-1.4.135-20261209-111158 (quick_check ok)

## Pruebas efectuadas
- Batería completa 1.4.135 → 1231 pruebas, 1 error (test_firmware_build: arduino-cli pasa de 240 s; falla igual sin los cambios)
- Pruebas relacionadas (alta R1 genérica, OTA, ESP32 firmware, multi-HW) → 84 OK
- programar_stm32.py --comprobar y programar_esp32.ps1 -Comprobar → hashes ok, J-Link de STM32CubeIDE y esptool 5.3.1 encontrados
- En producción: r1_generic_app_hashes('30') reconoce la base (base-R1-v50) y el key_id del servidor (09aaa3c70c9ca6f4) coincide con ENROLL_KEY_ID del firmware
- En producción: 0083 (STM32 5.0 + ESP32 5.0) sale Actualizada

## Tareas incompletas
- Prueba física de la base genérica con unas 4 R1: STM32 por J-Link y ESP32 por USB con los scripts, luego en la web el alta ESP32 por BLE y el STM32 5.0 por BLE
- Revisar en el navegador el indicador del ESP32 de la R1 (1.4.134) y el botón de alta genérica (1.4.135)
- .exe «Programador en masa» (1.4.136): R1, R2 y R3 (HW 3.0 = STM32; HW 4.0 = ESP32 base + OTA BLE en la web, que aún no existe), con botón de descarga en Programación
- Opcional: Monitor · Tarjetas (fw_vigencia) todavía mira solo el STM32 de la R1

## Decisiones tomadas
- Programación R1: verde solo con los dos micros al día; parciales en morado y azul
- El ESP32 de la R1 se elige por el HW de la placa (hw_compat en el JSON del binario), no por lote
- La grabación en masa de la base genérica se hace por el shell (más rápido); el registro ocurre en el alta BLE de la web
- El .exe se arma después de la prueba física de la base genérica

## Problemas abiertos
- La base genérica de la R1 no está probada en físico
- Las R1 sin MAC registrada (31) quedan asignadas a la tarjeta que se elija en la web al darlas de alta
- Carpeta .git/worktrees/web_base bloqueada por Google Drive (inofensiva)

## Decisiones pendientes del titular
- Confirmar si el ESP32 5.0 sirve para la R1 HW 2.0 (hoy hw_compat lo incluye por lo que anunciaba la pantalla)

## Siguiente paso exacto
Hacer la prueba física de la base genérica con 4 R1 según firmware/r1_base_generica/LEEME.md. Si sale bien, armar el .exe «Programador en masa» (1.4.136) con R1, R2 y R3 y el botón de descarga en Programación.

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
- Copia local: PENDIENTE C:\Users\usuario\AppData\Local\cm-continuidad\TQT-Web\handoffs\handoff-20261210T001947Z-laptop-trabajo.md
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
  "id": "20261210T001947Z-laptop-trabajo",
  "proyecto": {
    "nombre": "TQT-Web",
    "identificado_por": "manifiesto",
    "manifiesto": "docs/continuidad/proyecto.json"
  },
  "equipo_origen": "laptop-trabajo",
  "destino": "casa",
  "fecha_cierre_utc": "2026-12-10T00:19:47.643798+00:00",
  "ubicacion": {
    "tipo": "git",
    "ruta_origen": "C:\\Users\\usuario\\Mi unidad\\Inventario TQT\\work\\tqt-hw2-20261204",
    "nota": "ruta informativa; identificar por nombre de proyecto y remoto"
  },
  "git": {
    "remoto": "https://github.com/JairMolina/escanertqt",
    "remoto_normalizado": "github.com/jairmolina/escanertqt",
    "rama_trabajo": "fw-multihw-estado-1.4.130",
    "verificado_remoto": false,
    "nombre_remoto": "origin"
  },
  "cambios": {
    "modificados": [],
    "nuevos": [],
    "eliminados": [],
    "excluidos": [],
    "parcial": false
  },
  "archivos": [],
  "externos": [],
  "sesion": {
    "resumen": "Web TQT 1.4.133, 1.4.134 y 1.4.135 desplegadas en producción. Ahora la R1 solo sale Actualizada con el STM32 y el ESP32 al día, el ESP32 de la R1 se elige por HW con indicador propio, y existe una base genérica de la R1 HW 3.0 (ESP32 5.0 + STM32 4.9) para grabar en serie y dar de alta por Bluetooth en la web.",
    "realizado": [
      "1.4.133 (main f0730b6): Programación R1 en verde solo con STM32 y ESP32 al día; Falta ESP32 en morado y Falta STM32 en azul. La versión del ESP32 sale de la bitácora (ESP32_PROGRAMADA / ESP32_OTA_VERIFICADA), con esp32_fw y esp32_vigente en /api/pcb y /api/stm32/estado",
      "1.4.134 (main 4d0c4ac): hw_compat por binario ESP32 R1 (TQT_R1_ESP_V5_0.json = 2.0,3.0,4.0; ESP32_BLE_SERIAL.json = 3.0), catálogo y vigente por HW, indicador del ESP32 en la pestaña ESP32 de la R1",
      "1.4.135 (main c857969): base genérica R1 HW 3.0 en firmware/r1_base_generica (generador tools/r1_base_generica.py, programar_esp32.ps1, programar_stm32.py/.cmd, LEEME.md) y alta BLE de la R1 genérica (r2_enrollment.prepare_r1)",
      "Copia para el titular en Mi unidad/ESP32_BLE_SERIAL/TQT_R1_Base_Generica_HW30/",
      "Respaldos de la BD antes de cada despliegue: /backups/web-1.4.133-20261208-173257, web-1.4.134-20261208-182420 y web-1.4.135-20261209-111158 (quick_check ok)"
    ],
    "pruebas": [
      "Batería completa 1.4.135 → 1231 pruebas, 1 error (test_firmware_build: arduino-cli pasa de 240 s; falla igual sin los cambios)",
      "Pruebas relacionadas (alta R1 genérica, OTA, ESP32 firmware, multi-HW) → 84 OK",
      "programar_stm32.py --comprobar y programar_esp32.ps1 -Comprobar → hashes ok, J-Link de STM32CubeIDE y esptool 5.3.1 encontrados",
      "En producción: r1_generic_app_hashes('30') reconoce la base (base-R1-v50) y el key_id del servidor (09aaa3c70c9ca6f4) coincide con ENROLL_KEY_ID del firmware",
      "En producción: 0083 (STM32 5.0 + ESP32 5.0) sale Actualizada"
    ],
    "pendientes": [
      "Prueba física de la base genérica con unas 4 R1: STM32 por J-Link y ESP32 por USB con los scripts, luego en la web el alta ESP32 por BLE y el STM32 5.0 por BLE",
      "Revisar en el navegador el indicador del ESP32 de la R1 (1.4.134) y el botón de alta genérica (1.4.135)",
      ".exe «Programador en masa» (1.4.136): R1, R2 y R3 (HW 3.0 = STM32; HW 4.0 = ESP32 base + OTA BLE en la web, que aún no existe), con botón de descarga en Programación",
      "Opcional: Monitor · Tarjetas (fw_vigencia) todavía mira solo el STM32 de la R1"
    ],
    "decisiones": [
      "Programación R1: verde solo con los dos micros al día; parciales en morado y azul",
      "El ESP32 de la R1 se elige por el HW de la placa (hw_compat en el JSON del binario), no por lote",
      "La grabación en masa de la base genérica se hace por el shell (más rápido); el registro ocurre en el alta BLE de la web",
      "El .exe se arma después de la prueba física de la base genérica"
    ],
    "problemas": [
      "La base genérica de la R1 no está probada en físico",
      "Las R1 sin MAC registrada (31) quedan asignadas a la tarjeta que se elija en la web al darlas de alta",
      "Carpeta .git/worktrees/web_base bloqueada por Google Drive (inofensiva)"
    ],
    "decisiones_pendientes": [
      "Confirmar si el ESP32 5.0 sirve para la R1 HW 2.0 (hoy hw_compat lo incluye por lo que anunciaba la pantalla)"
    ],
    "siguiente": "Hacer la prueba física de la base genérica con 4 R1 según firmware/r1_base_generica/LEEME.md. Si sale bien, armar el .exe «Programador en masa» (1.4.136) con R1, R2 y R3 y el botón de descarga en Programación."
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
      "ruta": "C:\\Users\\usuario\\AppData\\Local\\cm-continuidad\\TQT-Web\\handoffs\\handoff-20261210T001947Z-laptop-trabajo.md"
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
