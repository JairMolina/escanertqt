# Tarjetas HW 2.0 devueltas: firmware actual en HW 2.0 (v1.4.118)

Fecha: 2026-12-04. La web identifica el HW de cada placa por `pcb.version`, que sale del QR (`TQT-R2-V20-0001` → `20`), y solo ofrece el firmware de ese HW. Antes de la 1.4.118 no había ningún firmware de HW 2.0 en los catálogos, así que las tarjetas 2.0 devueltas no se podían programar.

## Diferencias HW 2.0 frente a 3.0 (esquemáticos EAGLE comparados)

| Placa | Igual | Diferente | Cambio de FW |
|---|---|---|---|
| R1 (STM32 + ESP32) | Todos los pines del STM32 y del ESP32. R_1 = PA4, R_2 = PA5, ESP_ENABLE = PA8; relevadores activos en alto. | 2.0: un relevador doble G8NW-2H (K3) con optoacopladores PC817 y BJT; 3.0: K1/K4 con MOSFET. La 2.0 no tiene D10/SOS. El sensor ACS712 es IC3 en la 2.0 e IC2 en la 3.0. | Ninguno: solo cambia el HW de la identidad (`TQT_HW_COMPATIBLE`/`TQT_LOCAL_HW` = "2.0"). |
| R2 (ESP32) | IO14 R_01, IO12 R_02 e IO26 R_C, activos en alto. | El LED_BLE está en IO35, que es solo entrada: el LED de la 2.0 no puede encender. IO32/IO33 son entradas ADC_01/ADC_02 con pull-up. IO27 (R_S) acciona el relevador K1 (R1_S/R2_S hacia IN_1/IN_2). | Variante `TQT_R2_HW20_*`: no maneja ningún pin como LED, pone IO27 en alto junto con R_C en cada pulso (como el FW original de la 2.0) y lleva el perfil HW "2.0" (nombre `TQT-R2-V20-…`, base genérica `TQT_R2_V20_XXXX`). |
| R3 (STM32) | Todos los pines. | El relevador de la 2.0 lleva COM a COM_01 (contacto seco); en la 3.0 va a 12V. | Ninguno: mismo HEX que en 3.0 (la R3 no tiene identidad interna). |

## Qué agrega la web

- **ESP32 R2**, en `esp32_firmwares` (siembra automática en `ensure`):
  - `base-R2-hw20-v40-generic`: `TQT_R2_HW20_BASE_V4_0_GENERIC.merged.bin`. Es la base genérica 4.0 con alta por BLE.
  - `base-R2-hw20-v42`: `TQT_R2_HW20_V4_2.merged.bin`. Es la R2 4.2 de HW 2.0, que se instala por OTA.
- **Base genérica según el HW:** `esp32_firmware.generic_base(c, hw)`, y `GET /api/esp32/ota/capability/{id}` devuelve `generic_base_id` y `hw`. La página de Programación usa ese id en lugar de `base-R2-v40-generic`, que estaba fijo en el código. Si no hay base para el HW de la placa, avisa y no instala nada.
- **STM32**, en `stm32_firmwares`, sembrados en **beta**: no se ofrecen por defecto. El operador los elige y los aprueba con evidencia después de la prueba física.
  - `seed-R1-hw20-fw44`: `firmware/stm32_r1/r1_hw20_fw44.hex`, generado con `STM32CUBEIDE/tqt_variante_hw.py`. Comparado con la 4.4 de HW 3.0 solo cambian los bytes del HW.
  - `seed-R3-hw20-fw11`: `firmware/stm32_r3/r3_fw11.hex`, el mismo HEX de la R3 1.1.
- **Comandos R1:** HW 2.0 aparece como hardware conocido, con los mismos comandos que el 3.0.

## Cómo se regeneran

```powershell
cd firmware\esp32_r2
python variante_hw20.py TQT_R2_V4_2
python variante_hw20.py TQT_R2_BASE_V4_0_GENERIC
.\TQT_R2_HW20_V4_2\compilar.ps1
.\TQT_R2_HW20_BASE_V4_0_GENERIC\compilar.ps1
# copiar build\*.ino.merged.bin a firmware\esp32_r2\<proyecto>.merged.bin
```

Para la R1 STM32: `python tqt_variante_hw.py <carpeta ...WH-V3.0_FW-V4.4> 2.0`, desde `Mi unidad\STM32CUBEIDE`.

## Prueba física pendiente (por cada tarjeta 2.0)

1. **R2:**
   1. Instalar la base genérica por USB. La web la elige sola para una R2 `V20`.
   2. Dar de alta por Bluetooth (`TQT_R2_V20_XXXX`).
   3. Actualizar a la 4.2 por OTA.
   4. Comprobar PPON/POFF: R_01/R_02 con R_C, y K1 (IO27) cerrando IN_1/IN_2.
2. **R1:**
   1. Grabar con J-Link el `seed-R1-hw20-fw44`, elegido a mano porque está en beta.
   2. Comprobar la identidad `TQT_R1_V20_xxxx`, los relevadores K3 y el ACS712.
   3. Si todo sale bien, aprobarlo en el catálogo.
3. **R3:** grabar `seed-R3-hw20-fw11` y comprobar el relevador (contacto seco COM_01). Aprobar si sale bien.
