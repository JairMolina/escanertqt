# R1 STM32: línea de firmware multi-HW (4.9 base por J-Link, 5.x por OTA) — v1.4.121 / v1.4.123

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

## OTA de la R1 por la web (v1.4.123)

Flujo para una R1 nueva o devuelta (HW 2.0, 3.0 o 4.0), todo desde **Programación › R1**:

1. **STM32 base 4.9 por J-Link** desde la estación (`seed-R1-multihw-fw49`, aprobada el 2026-12-08): cargador V1.1 + aplicación + registro + identidad con el HW real.
2. **ESP32 5.0 por serial** (Web Serial / esptool-js) con la plantilla `base-R1-v50` (`firmware/esp32_r1/TQT_R1_ESP_V5_0.merged.bin`).
   - La web la personaliza: nombre `TQT-R1-V{hw}-NNNN`, HW de la placa y **clave OTA propia**, que se guarda en `esp32_unit_keys`.
   - La plantilla del catálogo lleva el nombre `TQT-R1-V40-0000` y la clave en ceros; así nunca sirve para una OTA.
3. **STM32 5.0 por Bluetooth** (Web Bluetooth): «Actualizar STM32 por Bluetooth», firmware 5.0 S38 (`r1_multihw_fw50_S38.hex`, subida desde la web y aprobada el 2026-12-08). La semilla `seed-R1-multihw-fw50` (S30) se retiró en la v1.4.128.
   - La web arma la imagen `.tqtstm` (TQTSTM2): aplicación del catálogo + identidad de la placa.
   - El manifiesto de 106 bytes se firma con HMAC `TQT-STM-v1`; los datos van cifrados con AES-CTR.
   - El ESP32 recibe la imagen, la graba en el STM32 por su cargador y verifica.
   - Rutas: `POST /api/esp32/ota/stm/prepare/{pcb}` y `POST /api/esp32/ota/stm/result/{job}`.
   - El resultado solo se guarda si INFO, en una sesión nueva, responde `stm_fw` = versión elegida y `stm_pending=false`; entonces `pcb.firmware` pasa a 5.0.
4. Las siguientes versiones del ESP32 (5.x) también van por Bluetooth: «Actualizar ESP32 por Bluetooth». En la R1 la OTA del ESP32 solo guarda la MAC; `pcb.firmware` sigue siendo la versión del STM32.
5. Pruebas: sección **Validación** (trama S30, con AMP) o por el puerto GPS, como en la HW 2.0.

Rechazos antes de transferir: ESP32 sin clave de la web, ESP32 4.x, clave/nombre/HW/MAC que no coinciden, imagen del STM32 pendiente en el ESP32, firmware sin cargador (4.4), nonce reutilizado.
Una falla queda en el historial como `OTA_R1_FALLIDA` (STM32 o ESP32).

## Pantalla de Programación › TQT R1 (v1.4.126)

- Dos pestañas que no se mezclan:
  - **STM32 · cable o Bluetooth**: «Por cable (J-Link)» para la base 4.9 o cualquier grabación completa; «Por Bluetooth» para la línea 5.x.
  - **ESP32 · cable o Bluetooth**: «ESP32 por cable (USB)» con la plantilla `base-R1-v50`, que asigna la clave; «ESP32 por Bluetooth» para las 5.x siguientes.
- Las actualizaciones por Bluetooth muestran sus etapas: conectar, preparar, enviar, programar o actualizar, comprobar y guardado.
- Probado en físico el 2026-12-07 en la R1 **0085** (HW 3.0): J-Link 4.9 → ESP32 5.0 por cable → STM32 5.0 por Bluetooth, todo desde la web.
  - Por el puerto GPS: comandos 40 de 43; las 3 restantes son `INT_n:3`, que es una lectura puntual y no un ajuste.
  - Por Bluetooth: 10 de 10.
  - AMP: 0.0 en reposo; 0.7 A como máximo al abrir y 1.0–1.1 A al cerrar.

## FW 5.0 final (v1.4.123)

- **Sobrecorriente:** si `PARO_C:1` y el motor se traba, ya no se queda a medio camino: se detiene, avisa (`err 15`, «error al abrir/cerrar») y **regresa al estado de origen** (si abría, vuelve a cerrado; si cerraba, vuelve a abierto). Si el regreso también falla, queda en ERROR con el mensaje de regreso fallido.
- **AMP:** campo nuevo de la trama de estado, que pasa de **S29 a S30**. Va después de `MOV`, en amperes con un decimal.
  - En reposo marca 0.0.
  - En las tramas de fin de movimiento (abierto, cerrado, error) marca la corriente máxima de ese movimiento.
  - La trama de «abriendo» o «cerrando» sale antes de que arranque el motor, así que no sirve para medir.
- La web y el agente de la estación aceptan S29 y S30. **Las plataformas externas que lean la trama por posición deben tomar en cuenta el campo nuevo.**

## FW 5.0 con trama S38 (v1.4.127)

La línea sigue siendo 5.0: todavía no se programa ninguna placa en serie.

- **Límite de corriente configurable:** `$SMSG=AMP:n` suma n amperes (0.0 a 6.0) a una base de 4.0 A; `AMP:?` responde `AMP:x.y AMPMAX:x.y`. Un valor no válido responde `err 24` y conserva el límite.
- **Detección simétrica:** el corte compara contra el cero de corriente medido al arrancar, no contra un cero fijo. Antes, al abrir no cortaba.
- **Trama S38** = S30 + `AMPMAX`, `DIR`, `CAUSA`, `MS`, `MSPICO`, `MSREF`, `SAL` después de `AMP`, y `CRC` al final.
  - `CAUSA`: 0 llegó, 1 tiempo límite, 2 sobrecorriente, 3 ya estaba, 4 regresó al origen, 5 falló el regreso, 6 no arrancó.
  - `MSREF`: la tarjeta aprende el tiempo de cada dirección con 10 movimientos exitosos y lo congela. `MSREF:0` lo borra; `MSREF:?` responde `MSREF:ab,ci,n_ab,n_ci`.
  - `CRC`: CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) en hexadecimal, desde la `S` hasta el separador anterior a `CRC`. Se calcula al enviar, porque `Mensaje` cambia en cada reintento.
- Web, servidor y agente aceptan S29, S30 y S38; **una S38 con CRC incorrecto se descarta**. Pruebas TQT muestra los 38 campos y, al terminar, manda `MSREF:0` para que la tarjeta aprenda la referencia en el vehículo.
- Comandos agrega `AMP:n`, `AMP:?`, `MSREF:0` y `MSREF:?` (FW 5.0); el catálogo de errores agrega el 24.
- La trama con el prefijo `AT$POST` mide unos 330 caracteres (peor caso 345). Falta confirmar que el rastreador la acepta completa.

### Prueba física en la 0085 (HW 3.0), 2026-12-08, por COM7

- OTA STM32 por Bluetooth desde la web con el HEX S38; todas las tramas con 38 campos y CRC correcto.
- `AMP:2.4` → `AMPMAX:6.4`; `AMP:6.1`, `AMP:abc`, `AMP:2.45` y `MSREF:5` → err 24.
- 11 ciclos: abrir unos 1.52 s a 0.7–0.8 A y cerrar unos 1.67 s a 1.0–1.2 A, `SAL=4`, `CAUSA=0`. `MSREF` quedó en 1532/1673 a los 10 movimientos y no cambió en el 11.
- Frenado a mano con `PARO_C:1`: al abrir corta con 4.9 A (err 3) y al cerrar con 5.1 A (err 4); en los dos `CAUSA` pasa de 2 a 4 y el perno regresa a su origen. Los movimientos cortados no cuentan para `MSREF`.
- Quedó con `PARO_C:0`, `AMP:0` y `MSREF:0`.

## Pendiente

- Confirmar que el rastreador acepta el `AT$POST` de unos 345 caracteres.
- Prueba física de la OTA desde la web en la 0070 (HW 2.0).
- Primera grabación por J-Link directo con la 5.0 en una placa física.

## Aprobación y retiro (2026-12-08, v1.4.128)

- **4.9** y **5.0 S38** aprobadas desde Programación con la evidencia de las pruebas físicas en la 0070 y la 0085. La 5.0 S38 es la predeterminada para HW 2.0, 3.0 y 4.0.
- Valor de fábrica `PARO_C:0`: sin paro por sobrecorriente; el motor empuja hasta el sensor o hasta el tiempo límite (4 s + `TIEMPO:n`). La protección se activa por tarjeta con `PARO_C:1`. `MS`, `MSPICO` y `MSREF` solo informan.
- Grabar la 5.0 por J-Link deja la misma flash que grabar la 4.9 y actualizar a 5.0 por OTA: cargador V1.1, aplicación 5.0, el mismo registro de arranque de 32 bytes y la identidad con FW 5.0.
- La semilla 5.0 S30 (`seed-R1-multihw-fw50`) se borra al arrancar si sigue en beta (evento `STM32_FIRMWARE_RETIRADO`) y ya no se siembra. Su HEX quedó solo como dato de prueba en `tests/fixtures/r1_multihw_fw50_s30.hex`.

## Evidencia (emulador, sin tarjeta)

- Cargador V1.1: 55 de 55.
- FW 5.0 real: 18 de 18. Incluye `TQT_IdentityValidate` del binario Release: HW 2.0, 3.0 y 4.0 aceptadas; 5.0, 3.1, 4 y «4.0,» rechazadas.
- Cadena real 4.9 → 5.0 con las herramientas de la laptop, en HW 2.0 y 3.0: 19 de 19. Incluye el rechazo de HW 5.0 antes de borrar y el de una lista alterada en END.
- Web: `tests/test_r1_multihw.py`, 11 de 11.
- ESP32 5.0 real en QEMU, unido al STM32 emulado: **35 de 35** (puente, OTA del STM32, rechazos, lista de HW, reanudación, rescate con SOS y OTA del ESP32).
- Tarjetas FINALIZADAS: no se marcan «Desactualizada» (estado «Finalizada»); las tarjetas en proceso sí. `tests/test_finalizada_sin_aviso.py`, 2 de 2.
- OTA web de la R1 y trama S30: `tests/test_r1_ota.py`. El FW 5.0 final (regreso al origen y AMP) se probó en el emulador con el banco `pruebas/test_regreso_amp.py`: 20 de 20.
