# Una R1 aparece como `0000`

Caso resuelto con la R1 0128 el 2026-12-21. Sirve para cualquier R1 que se vea como `TQT_R1_V30_0000`.

**Desde la web 1.4.147 se corrige solo** al grabar el STM32 por Bluetooth; no hay botón ni paso extra. Una R1 que ya está en FW 5.0 y sigue como `0000` se corrige de cualquiera de estas dos formas: volver a pulsar «Actualizar STM32 de NNNN por Bluetooth», o correr una prueba automática de 1 ciclo. Las dos borran los ajustes personalizados de esa R1.

## Por qué pasa

La R1 tiene la base genérica (STM32 4.9 e identidad de relleno) y le falta su identidad real. El número está en dos lugares:

| Lugar | Qué guarda | Cómo se corrige |
| --- | --- | --- |
| Flash del STM32 | ID, R2 vinculada y MAC de la R2 | Grabando el STM32 desde la web |
| EEPROM | Nombre visible, también por Bluetooth | `$SMSG=Reset_44`. Grabar el STM32 **no** la borra |

Con los firmwares anteriores no pasaba: se grababan con la identidad real y la EEPROM vacía, así que el primer nombre guardado ya era el correcto. Con la base genérica, el primero es `0000`. La R2 no tiene este problema: su firmware reescribe el nombre con el de su identidad en cada arranque.

Por eso, con una web anterior a 1.4.146, después de grabar, la placa puede tener `ID 0128` y seguir anunciándose como `0000`.

### Causa raíz: auditoría del 21 de diciembre

**No es un fallo del FW 5.0.** Es un diseño del STM32 que ya existía, y el flujo de la base genérica (web 1.4.135) lo deja a la vista.

- **STM32 4.3, 4.9 y 5.0 S38:** al arrancar, la función de carga de config solo toma el nombre de la identidad si `Config.Nombre[0]` es `0x00` o `0xFF`. Nunca compara el nombre guardado con la identidad.
  - En 4.9: `cmp r3,#7` en `0x080056E2` y la prueba del nombre en `0x08005776`.
  - En 5.0: `cmp r3,#7` en `0x08005C7A` y `cmp #253` + `bl IdentityGet` en `0x08005D18`/`0x08005D1C`.
  - La versión de config es la misma (7) en 4.9 y 5.0, así que una EEPROM escrita por la 4.9 se conserva tal cual.
- **ESP32 5.0:** solo repite el `NAME:` que le manda el STM32 (`TQT_R1_ESP_V5_0.ino:160-166`). El alta y la OTA no tocan el nombre.
- **Datos (pruebas automáticas):** `ID 0000` salió en 19 pruebas de 9 R1, todas con FW 4.9 de base genérica. En las 30 pruebas con FW 5.0 salió 0 veces, y en las 1693 con FW 4.2 a 4.4, también 0. Las R1 grabadas directo con identidad real (0083, 0085) nunca lo mostraron.
- **Arreglo definitivo, en el FW del STM32:** al arrancar, si `Config.Nombre` termina en `_0000` y la identidad trae otro nombre válido, copiar el de la identidad y guardar. Así no se borran los demás ajustes.
  - Esto lo tiene que compilar quien tenga el proyecto CubeIDE 5.0, que no está en este equipo ni en el repo.
  - Mientras tanto, la web corrige el nombre sola desde 1.4.147.
- No verificado: lectura directa de la EEPROM de una placa afectada. Es una deducción del código, confirmada porque `Reset_44` sí corrige el nombre.

## Cómo reconocerlo

- La prueba automática se detiene con «Identidad/MAC no coincide con la tarjeta seleccionada; movimiento bloqueado».
- El paso «Restablecer e identificar R1» muestra `TQT_R1_V30_0000 | ID 0000 | FW 4.9`.
- La R1 reporta como MAC de su R2 `02:00:00:00:00:00`.

**Identifica la placa por su MAC, no por el nombre.** Busca en el inventario la MAC que muestra ese paso: esa es la tarjeta que debes elegir.

## Cómo corregirlo

Deja encendida **una sola R1**. Su R2 debe estar vinculada en la web y tener MAC.

1. **Programación › TQT R1 › ESP32**: elige la tarjeta y pulsa «Dar de alta ESP32 genérico por Bluetooth». En la ventana del navegador elige `TQT_R1_V30_0000`.
   - Si la web rechaza el alta, conecta la R1 por USB y usa «Instalar por serial».
2. **STM32 › Por Bluetooth**: graba FW 5.0. No apagues la tarjeta hasta que termine la etapa «Nombre Bluetooth»: ahí la web lee el nombre que anuncia la placa y, si es `0000`, lo corrige con `RST4` (equivale a `Reset_44`).
3. **Pruebas automáticas**: con el banco libre y la R2 encendida, corre una campaña nueva de **1 ciclo**. El perno se mueve. También envía `Reset_44` al empezar, así que corrige el nombre si algo falló antes. Si grabaste el STM32 por J-Link, este paso es obligatorio: por cable la web no puede leer el nombre.

Resultado esperado en el primer paso: `TQT_R1_V30_<número> | ID <número> | FW 5.0 | MAC <la del inventario>`.

`Reset_44` también borra los ajustes personalizados de la R1 (tiempo, protección, mapeo). No lo envíes antes del paso 2: volvería a poner `0000`.

## Si algo no sale

| Qué ves | Qué significa | Qué hacer |
| --- | --- | --- |
| «S29 sin MAC» en la primera prueba | El ESP32 se reinicia al recibir el nombre nuevo y no alcanza a dar su MAC | Repite la prueba una vez. Si se repite, corta la alimentación 10 s; si continúa, revisa la comunicación entre STM32 y ESP32 |
| «Sigue pendiente S29 posterior a $SMSG=Status» | Agente anterior a 1.4.145: no reconoce la trama `S38` del FW 5.0 | Actualiza web y agente a 1.4.145 o posterior |
| La prueba ya muestra el número, pero el Bluetooth dice `0000` | Ese equipo recuerda el nombre anterior, o es otra placa | Compara la MAC. Si es la misma, reinicia el Bluetooth o Chrome; en el celular, «Olvidar dispositivo» |
| Una campaña vieja muestra `0000` | Es historial | Inicia una campaña nueva |
| El alta falla en un servidor nuevo o restaurado | Falta la clave de alta | Restaura `r2_enrollment_signing.pem` del respaldo, junto a la base. Nunca al repositorio |

## Después de actualizar la web

Recarga la página de Programación con Ctrl+F5. Una pestaña abierta desde antes sigue usando el código anterior, sin la corrección.

## Registro de casos

Agrega una fila por cada placa. La MAC permite saber si es la misma.

| Fecha | R1 | MAC | R2 | Resultado |
| --- | --- | --- | --- | --- |
| 2026-12-21 | 0128 | `8C:8C:29:C3:F7:12` | 0115 | Corregida: aprobó las 14 etapas con FW 5.0 |
| 2026-12-21 | 0076 | `8C:8C:29:C3:F6:E6` | 0076 | Corregida: prueba automática aprobada con FW 5.0 a las 12:00 |
| 2026-12-21 | 0058 | `8C:8C:29:C3:F7:1A` | 0058 | Corregida: FW 5.0 y cinco pruebas automáticas aprobadas (12:24 a 12:35) |
| — | 0050 | `8C:8C:29:C3:D8:12` | 0050 | **Por revisar**: en FW 5.0 desde el 15 de diciembre, sin prueba posterior. Puede traer la base genérica, como la 0064: comprobar primero |
| 2026-12-21 | 0064 | `8C:8C:29:C3:D6:72` | 0064 | Corregida: traía la base genérica 4.9 aunque el inventario decía 5.0. FW 5.0 y prueba aprobada a las 12:48 |
| 2026-12-21 | 0098 | `8C:8C:29:C3:D6:B6` | 0098 | Corregida: FW 5.0 y prueba aprobada a las 13:17, tras tres errores de motor 4 |
| 2026-12-21 | 0103 | `8C:8C:29:C3:D7:12` | 0103 | Prueba aprobada con FW 5.0 a las 13:35. La OTA del STM32 quedó sin confirmar (`prepared`) y ya venció: el inventario sigue en 4.4. La tarjeta se finalizó así el 23 de diciembre: hay que volver a grabarla por Bluetooth |
| 2026-12-21 | 0074 | `8C:8C:29:C3:F7:2E` | — | Corregida: alta 14:12, OTA STM32 5.0 verificada 14:35, prueba aprobada a las 14:36 |
| 2026-12-21 | 0125 | — | 0109 | Corregida: `0000` a las 17:33; alta y OTA 5.0 a las 17:41 |
| 2026-12-21 | 0123 | — | 0108 | Corregida: `ID 0000` con 4.9 a las 17:58; alta y OTA 5.0 a las 18:04; aprobó a las 18:08, 18:15 y 18:18, con fallos a las 18:05 y 18:17 |
