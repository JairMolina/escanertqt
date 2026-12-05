# Handoff TQT-Web — 20261205T002602Z-laptop-trabajo

> Generado por cm-continuidad 1.2.0. La memoria localiza; Git y los hashes son la evidencia.

| Campo | Valor |
|---|---|
| Proyecto | TQT-Web |
| Equipo de origen | laptop-trabajo |
| Destino declarado | casa |
| Cierre (UTC) | 2026-12-05T00:26:02.619103+00:00 |
| Ubicación | git · ruta en origen `C:\Users\usuario\Mi unidad\Inventario TQT\work\tqt-hw2-20261204` |
| Remoto | https://github.com/JairMolina/escanertqt |
| Rama de trabajo | r1-multihw-1.4.121 |
| Rama publicada | — (—) |
| Commit confirmado | `ver commit que contiene este archivo` |
| Trabajo parcial | no |
| Estado global | **COPIA DEL REPOSITORIO (el estado final verificado está en CM y en la copia local)** |

## Resumen
Web 1.4.121 con la línea R1 multi-HW (FW 4.9 base por J-Link + OTA 5.x con lista de HW 2.0,3.0,4.0), tarjetas FINALIZADAS sin aviso «Desactualizada» y la suite de pruebas reparada. Commit 3781374 subido a main y a r1-multihw-1.4.121; sin desplegar.

## Trabajo realizado
- Línea R1 multi-HW: cargador V1.1 (protocolo 2, E_HW), proyectos STM32 WH-V2-3-4 FW 4.9 y 5.0 generados con STM32CUBEIDE/tqt_r1_multihw.py, perfil TQTFWM3 de 64 bytes
- ESP32 R1 5.0 (ESP32_BLE_SERIAL/PCB_TQT_R1_HW-V2-3-4_FW-V5.0): imagen TQTSTM2, listOk estricto, profileMatches antes de borrar, BOOT tras rechazo en BEGIN, stm_hw en END
- Laptop: r1_ota.py, preparar_stm.py --hw, actualizar_r1.py con lista de HW
- Web: tqt_hex lee TQTFWM2/TQTFWM3; semilla beta seed-R1-multihw-fw49; primera grabación = cargador V1.1 + app + registro + identidad del HW real
- Web: tarjetas FINALIZADAS muestran «Finalizada» en vez de «Desactualizada» (R1, R2, R3; lista y detalle); en proceso sigue el aviso
- Suite web: ~50 fallas previas (base 2c7d9d0) corregidas: semilla/caché Inventario TQTR, .gitattributes de fuentes de firmware, lote fuera del mes, NUL en httpx, etiqueta v1.1.11 opcional, versiones, TQT_COMPILE_TIMEOUT_S
- Renumerado a 1.4.121 porque main ya tenía una 1.4.119 de devsky; rebase sobre 0478bbe; push a main y a r1-multihw-1.4.121

## Pruebas efectuadas
- cargador V1.1 en emulador Unicorn → 55/55
- FW 5.0 real (test_app.py) → 18/18
- cadena real 4.9→5.0 en HW 2.0 y 3.0 (test_cadena_real.py) → 19/19
- tools/test_tqt_hex.py de cada proyecto STM32 → 17/17
- ESP32 real en QEMU + STM32 emulado (test_e2e.py) → 35/35 (grupo X solo con CPU libre)
- suite web completa antes del rebase → 1172/1173; la falla es el límite de 240 s al compilar R2 en esta laptop (pasa 12/12 con TQT_COMPILE_TIMEOUT_S=1500)
- tras rebase: test_r1_multihw, test_finalizada_sin_aviso, test_qa_version_hoy, test_db, test_qa_seguridad y pruebas de estación → 99/99 OK

## Tareas incompletas
- Desplegar la 1.4.121 en producción (Orange Pi vía MiniPc, usuario devsky), solo con confirmación del titular
- Tras desplegar: las estaciones J-Link deben volver a descargar el agente para grabar la 4.9
- Prueba física: 4.9 por J-Link en HW 2.0 y 3.0 → OTA a 5.0 con laptop/actualizar_r1.py → aprobar la beta
- OTA de la R1 por Web Bluetooth
- Confirmar IO27 en HW 2.0
- Carpeta sobrante .git/worktrees/web_base bloqueada por Google Drive (inofensiva; git worktree prune cuando se libere)

## Decisiones tomadas
- Versionado R1: cada FW declara la lista de HW compatibles; un HW con pines distintos abre la línea 6.0
- FW 4.9 = base por J-Link; actualizaciones posteriores por OTA
- Tarjetas finalizadas (selladas) nunca muestran aviso de versión nueva
- Versión web 1.4.121 (la 1.4.119 de main es de otra persona)

## Problemas abiertos
- La compilación real de R2 en Arduino supera 240 s en esta laptop con caché fría (prueba test_firmware_build)

## Decisiones pendientes del titular
- Autorizar el despliegue de la 1.4.121
- Aprobar la beta R1 multi-HW FW 4.9 tras la prueba física

## Siguiente paso exacto
Si el titular lo autoriza, desplegar la 1.4.121 (main 3781374) en la Orange Pi y avisar a las estaciones J-Link que descarguen de nuevo el agente; luego la prueba física 4.9→5.0 según docs/R1_MULTIHW.md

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
- Copia local: PENDIENTE C:\Users\usuario\AppData\Local\cm-continuidad\TQT-Web\handoffs\handoff-20261205T002602Z-laptop-trabajo.md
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
  "id": "20261205T002602Z-laptop-trabajo",
  "proyecto": {
    "nombre": "TQT-Web",
    "identificado_por": "argumento",
    "manifiesto": "docs/continuidad/proyecto.json"
  },
  "equipo_origen": "laptop-trabajo",
  "destino": "casa",
  "fecha_cierre_utc": "2026-12-05T00:26:02.619103+00:00",
  "ubicacion": {
    "tipo": "git",
    "ruta_origen": "C:\\Users\\usuario\\Mi unidad\\Inventario TQT\\work\\tqt-hw2-20261204",
    "nota": "ruta informativa; identificar por nombre de proyecto y remoto"
  },
  "git": {
    "remoto": "https://github.com/JairMolina/escanertqt",
    "remoto_normalizado": "github.com/jairmolina/escanertqt",
    "rama_trabajo": "r1-multihw-1.4.121",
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
    "resumen": "Web 1.4.121 con la línea R1 multi-HW (FW 4.9 base por J-Link + OTA 5.x con lista de HW 2.0,3.0,4.0), tarjetas FINALIZADAS sin aviso «Desactualizada» y la suite de pruebas reparada. Commit 3781374 subido a main y a r1-multihw-1.4.121; sin desplegar.",
    "realizado": [
      "Línea R1 multi-HW: cargador V1.1 (protocolo 2, E_HW), proyectos STM32 WH-V2-3-4 FW 4.9 y 5.0 generados con STM32CUBEIDE/tqt_r1_multihw.py, perfil TQTFWM3 de 64 bytes",
      "ESP32 R1 5.0 (ESP32_BLE_SERIAL/PCB_TQT_R1_HW-V2-3-4_FW-V5.0): imagen TQTSTM2, listOk estricto, profileMatches antes de borrar, BOOT tras rechazo en BEGIN, stm_hw en END",
      "Laptop: r1_ota.py, preparar_stm.py --hw, actualizar_r1.py con lista de HW",
      "Web: tqt_hex lee TQTFWM2/TQTFWM3; semilla beta seed-R1-multihw-fw49; primera grabación = cargador V1.1 + app + registro + identidad del HW real",
      "Web: tarjetas FINALIZADAS muestran «Finalizada» en vez de «Desactualizada» (R1, R2, R3; lista y detalle); en proceso sigue el aviso",
      "Suite web: ~50 fallas previas (base 2c7d9d0) corregidas: semilla/caché Inventario TQTR, .gitattributes de fuentes de firmware, lote fuera del mes, NUL en httpx, etiqueta v1.1.11 opcional, versiones, TQT_COMPILE_TIMEOUT_S",
      "Renumerado a 1.4.121 porque main ya tenía una 1.4.119 de devsky; rebase sobre 0478bbe; push a main y a r1-multihw-1.4.121"
    ],
    "pruebas": [
      "cargador V1.1 en emulador Unicorn → 55/55",
      "FW 5.0 real (test_app.py) → 18/18",
      "cadena real 4.9→5.0 en HW 2.0 y 3.0 (test_cadena_real.py) → 19/19",
      "tools/test_tqt_hex.py de cada proyecto STM32 → 17/17",
      "ESP32 real en QEMU + STM32 emulado (test_e2e.py) → 35/35 (grupo X solo con CPU libre)",
      "suite web completa antes del rebase → 1172/1173; la falla es el límite de 240 s al compilar R2 en esta laptop (pasa 12/12 con TQT_COMPILE_TIMEOUT_S=1500)",
      "tras rebase: test_r1_multihw, test_finalizada_sin_aviso, test_qa_version_hoy, test_db, test_qa_seguridad y pruebas de estación → 99/99 OK"
    ],
    "pendientes": [
      "Desplegar la 1.4.121 en producción (Orange Pi vía MiniPc, usuario devsky), solo con confirmación del titular",
      "Tras desplegar: las estaciones J-Link deben volver a descargar el agente para grabar la 4.9",
      "Prueba física: 4.9 por J-Link en HW 2.0 y 3.0 → OTA a 5.0 con laptop/actualizar_r1.py → aprobar la beta",
      "OTA de la R1 por Web Bluetooth",
      "Confirmar IO27 en HW 2.0",
      "Carpeta sobrante .git/worktrees/web_base bloqueada por Google Drive (inofensiva; git worktree prune cuando se libere)"
    ],
    "decisiones": [
      "Versionado R1: cada FW declara la lista de HW compatibles; un HW con pines distintos abre la línea 6.0",
      "FW 4.9 = base por J-Link; actualizaciones posteriores por OTA",
      "Tarjetas finalizadas (selladas) nunca muestran aviso de versión nueva",
      "Versión web 1.4.121 (la 1.4.119 de main es de otra persona)"
    ],
    "problemas": [
      "La compilación real de R2 en Arduino supera 240 s en esta laptop con caché fría (prueba test_firmware_build)"
    ],
    "decisiones_pendientes": [
      "Autorizar el despliegue de la 1.4.121",
      "Aprobar la beta R1 multi-HW FW 4.9 tras la prueba física"
    ],
    "siguiente": "Si el titular lo autoriza, desplegar la 1.4.121 (main 3781374) en la Orange Pi y avisar a las estaciones J-Link que descarguen de nuevo el agente; luego la prueba física 4.9→5.0 según docs/R1_MULTIHW.md"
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
      "ruta": "C:\\Users\\usuario\\AppData\\Local\\cm-continuidad\\TQT-Web\\handoffs\\handoff-20261205T002602Z-laptop-trabajo.md"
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
