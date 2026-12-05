# R1 STM32: línea de firmware multi-HW (4.9 base por J-Link, 5.x por OTA) — v1.4.121

Fecha: 2026-12-04. Decisión del titular:
- La R1 HW 2.0, 3.0 y 4.0 usa el mismo código, porque tiene los mismos pines.
- Desde esta línea, cada firmware declara la **lista de HW** en los que sirve.
- Un HW con otros pines abre una línea mayor nueva (6.0) con su propia lista. La línea 5.x recibe mantenimiento hasta la 5.4.

## Piezas

| Pieza | Dónde | Qué hace |
|---|---|---|
| Cargador V1.1 (protocolo 2) | `firmware/stm32_r1/tqt_bootloader_v1.1.bin` (+ `.json` con SHA-256). Fuente: `STM32CUBEIDE/PCB_TQT_R1_BOOTLOADER_V1.1` | 16 KB en 0x08000000. Revisa la lista de HW **antes de borrar** (BEGIN), la identidad (IDENT) y el perfil compilado (END) |
| FW 4.9 multi-HW | `firmware/stm32_r1/r1_multihw_fw49.hex` (solo la aplicación, sin identidad). Fuente: `STM32CUBEIDE/PCB_TQT_R1_PRINCIPA_WH-V2-3-4_FW-V4.9` | Base que se graba una vez por J-Link |
| FW 5.0 multi-HW | `STM32CUBEIDE/PCB_TQT_R1_PRINCIPA_WH-V2-3-4_FW-V5.0` | Primera versión por OTA (todavía sin pasar por la web) |
| ESP32 y laptop | `ESP32_BLE_SERIAL/PCB_TQT_R1_HW-V2-3-4_FW-V5.0` | Imagen `.tqtstm` TQTSTM2 con la lista; el ESP32 la valida y manda BEGIN de 40 bytes |

## Perfil TQTFWM3 (64 bytes, dentro de la aplicación)

`marker[8]="TQTFWM3" · mcu[16] · fw[8] · hw_list[24]="2.0,3.0,4.0" · schema u16=2 · identity_size u16=76 · identity_address u32=0x0807F800`

- Aplicación en **0x08004000**; registro de arranque (32 bytes, `TQRC`) en 0x0807F000; identidad en 0x0807F800.
- La identidad guarda el HW **real** de la tarjeta. La aplicación, el cargador y la web aceptan la tarjeta solo si ese HW está en la lista.
- Las 4.x anteriores (TQTFWM2, un HW, vectores en 0x08000000) se siguen leyendo igual.

## Web

- `tqt_hex.leer_perfil` reconoce TQTFWM2 y TQTFWM3; devuelve `hw_list`, `profile` y `app_begin`. `comprobar_perfil` exige que el HW de la identidad esté en la lista.
- El catálogo guarda la 4.9 con `hw="2.0,3.0,4.0"` y la ofrece a las R1 V20, V30 y V40; a una V50 no.
- Siembra `seed-R1-multihw-fw49` en **beta**: se elige a mano y se aprueba después de la prueba física. Mientras tanto, las R1 siguen recibiendo por omisión su FW aprobado anterior.
- Vista previa / primera grabación de un FW TQTFWM3:
  - se arma **cargador V1.1 + aplicación + registro + identidad**;
  - la identidad lleva el HW real de la placa (`TQT_R1_V20_NNNN`, HW 2.0, FW 4.9).
- Al subir un HEX que ya trae el cargador, se rechaza: se sube solo el Release de CubeIDE y la web agrega el cargador.
- **Agente de la estación:** el agente empaqueta el `tqt_hex.py` de la web al descargarse. Una estación instalada con una versión anterior rechaza los trabajos 4.9 sin grabar nada («perfil no único»). Para grabar la 4.9 hay que **volver a descargar e instalar el agente** desde la web.

## Pendiente

- OTA de la R1 por Web Bluetooth (5.x por la web). Por ahora la OTA se hace con `laptop/actualizar_r1.py`.
- Prueba física:
  1. grabar la 4.9 por J-Link en una HW 2.0 y en una 3.0;
  2. hacer la OTA a 5.0 con la laptop;
  3. aprobar la beta.

## Evidencia (emulador, sin tarjeta)

- Cargador V1.1: 55 de 55.
- FW 5.0 real: 18 de 18. Incluye `TQT_IdentityValidate` del binario Release: HW 2.0, 3.0 y 4.0 aceptadas; 5.0, 3.1, 4 y «4.0,» rechazadas.
- Cadena real 4.9 → 5.0 con las herramientas de la laptop, en HW 2.0 y 3.0: 19 de 19. Incluye el rechazo de HW 5.0 antes de borrar y el de una lista alterada en END.
- Web: `tests/test_r1_multihw.py`, 11 de 11.
- ESP32 5.0 real en QEMU, unido al STM32 emulado: **35 de 35** (puente, OTA del STM32, rechazos, lista de HW, reanudación, rescate con SOS y OTA del ESP32).
- Tarjetas FINALIZADAS: no se marcan «Desactualizada» (estado «Finalizada»); las tarjetas en proceso sí. `tests/test_finalizada_sin_aviso.py`, 2 de 2.
