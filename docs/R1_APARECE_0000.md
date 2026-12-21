# Una R1 aparece como `0000`

Caso resuelto con la R1 0128 el 2026-12-21. Sirve para cualquier R1 que se vea como `TQT_R1_V30_0000`.

## Por qué pasa

La R1 tiene la base genérica (STM32 4.9 e identidad de relleno) y le falta su identidad real. El número está en dos lugares:

| Lugar | Qué guarda | Cómo se corrige |
| --- | --- | --- |
| Flash del STM32 | ID, R2 vinculada y MAC de la R2 | Grabando el STM32 desde la web |
| EEPROM | Nombre visible, también por Bluetooth | `$SMSG=Reset_44`. Grabar el STM32 **no** la borra |

Por eso, después de grabar, la placa puede tener `ID 0128` y seguir anunciándose como `0000`.

## Cómo reconocerlo

- La prueba automática se detiene con «Identidad/MAC no coincide con la tarjeta seleccionada; movimiento bloqueado».
- El paso «Restablecer e identificar R1» muestra `TQT_R1_V30_0000 | ID 0000 | FW 4.9`.
- La R1 reporta como MAC de su R2 `02:00:00:00:00:00`.

**Identifica la placa por su MAC, no por el nombre.** Busca en el inventario la MAC que muestra ese paso: esa es la tarjeta que debes elegir.

## Cómo corregirlo

Deja encendida **una sola R1**. Su R2 debe estar vinculada en la web y tener MAC.

1. **Programación › TQT R1 › ESP32**: elige la tarjeta y pulsa «Dar de alta ESP32 genérico por Bluetooth». En la ventana del navegador elige `TQT_R1_V30_0000`.
   - Si la web rechaza el alta, conecta la R1 por USB y usa «Instalar por serial».
2. **STM32 › Por Bluetooth**: graba FW 5.0. No apagues la tarjeta mientras graba.
3. **Pruebas automáticas**: con el banco libre y la R2 encendida, corre una campaña nueva de **1 ciclo**. El perno se mueve. Al empezar se envía `Reset_44`, que repone el nombre correcto.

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

## Registro de casos

Agrega una fila por cada placa. La MAC permite saber si es la misma.

| Fecha | R1 | MAC | R2 | Resultado |
| --- | --- | --- | --- | --- |
| 2026-12-21 | 0128 | `8C:8C:29:C3:F7:12` | 0115 | Corregida: aprobó las 14 etapas con FW 5.0 |
| 2026-12-21 | 0076 | `8C:8C:29:C3:F6:E6` | 0076 | **Pendiente**: sigue con la base genérica |
