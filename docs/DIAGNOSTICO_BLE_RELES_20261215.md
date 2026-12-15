# Diagnóstico de relevadores R1/R2 — 2026-12-15

## Resultado observado

Se probaron físicamente las dos tarjetas reportadas por el titular, sin motor y con alimentación de 12 V. Se mantuvo el firmware instalado: R1 STM32 5.0 / ESP32 5.0 y R2 4.2, HW 3.0. El código de referencia de la web es `e119406` (1.4.137). **Ambas activaron sus relevadores al recibir un PPON por BLE desde la laptop**, según confirmó el titular después de cada envío. No se reprogramó hardware ni se cambió la web, EEPROM, eFuses o configuración.

Los registros aportados y sus imágenes no se copiaron al repositorio ni se transfirieron a servicios externos. Se omiten nombres de unidad y direcciones MAC; la conexión real se restringió a las dos MAC que aportó el titular.

## Evidencia y procedimiento

1. Revisión de las fuentes STM32 4.9/5.0 y los esquemas EAGLE de HW 3.0: sensores de motor activos en bajo; resistencias de subida a 3.3 V en las entradas de la R1. Con `SEN_MOT=0`, un sensor de destino activo hace que se omita el movimiento. Esto no explica por sí solo el problema BLE de la R2, cuyo pulso de relevadores no consulta esos sensores.
2. Registro serial de R1: se enviaron `$SMSG=PPON` y `$SMSG=POFF`, con `err=1`, `PB=0` y `DIR=0`. El puerto serial espera `$SMSG=ON\r\n` y `$SMSG=OFF\r\n`; BLE espera `PPON` y `POFF`. El titular confirmó funcionamiento tras usar la sintaxis serial correcta.
3. Lecturas BLE desde la laptop, sin escrituras iniciales: ambas anuncian el servicio de comandos y muestran OTA `idle`, offset/total 0 y sin error. La característica de comandos muestra propiedades `write` y `read`; no anuncia `write-without-response`. Inicialmente la R1 devolvió valor vacío y la R2 `READY`.
4. Escritura no actuante `?`, con respuesta GATT y lectura posterior: coincidencia exacta en ambas. Se revisó que ese carácter es rechazado por los manejadores y no activa salidas.
5. Con cada tarjeta apoyada, alimentada y sin motor (confirmado por el titular antes del envío), se avisó y se envió **un único PPON a la R2**; después **un único PPON a la R1**. Ambos con respuesta GATT. Lectura posterior `PPON`, OTA siguió `idle`; el titular confirmó físicamente la activación de los relevadores de cada tarjeta. No se enviaron POFF en estas pruebas.

## Parámetros reproducibles

- Servicio de comandos: `4fafc201-1fb5-459e-8fcc-c5c9c331914b`.
- Característica de comandos: `beb5483e-36e1-4688-b7f5-ea07361b26a8`.
- Carga PPON: ASCII de cuatro bytes `50 50 4F 4E`, sin terminadores.
- Envío probado: Bleak `write_gatt_char(characteristic, b'PPON', response=True)`.
- Característica de estado OTA (lectura): `d45a0005-6a76-4e41-9f38-a7043f0ec069`. Pertenece al servicio OTA `d45a0001-6a76-4e41-9f38-a7043f0ec069` y es distinta de la de comandos.

## Causa confirmada en LightBlue

Después de que el titular autorizó la conexión USB de su teléfono, se operó únicamente LightBlue mediante una proyección local de pantalla. **La pantalla original tenía seleccionada `d45a0004-6a76-4e41-9f38-a7043f0ec069`, datos OTA**, dentro del servicio `d45a0001-6a76-4e41-9f38-a7043f0ec069`; allí estaban los envíos anteriores `PPON` y `POFF`. No era la característica de relevadores. En `tqt_ota.cpp`, el manejador de datos descarta esos paquetes de cuatro bytes fuera de una transferencia autorizada. Esto explica el silencio sin pulsos y con OTA idle.

Se seleccionó el servicio `4fafc201-1fb5-459e-8fcc-c5c9c331914b` y la característica `beb5483e-36e1-4688-b7f5-ea07361b26a8`, que mostraba que no había escrituras recientes en LightBlue. Se eligió texto `UTF-8 String` y se preparó `PPON` (cuatro bytes ASCII). Después del aviso previo se pulsó **Write desde el propio teléfono**, sin usar Bleak para ese envío. LightBlue registró la escritura y el titular confirmó que la R2 activó los relevadores aproximadamente tres segundos. Se dejó la app en la característica correcta. No se reprogramó ni modificó la configuración de las tarjetas.

En una observación posterior del historial ya correcto apareció `PPOF`, que no es un comando admitido; se indicó al titular que el cierre se escribe **POFF** (dos F). No se borraron entradas del historial ni se enviaron pulsos adicionales.

## Límites

El pulso desde LightBlue se verificó físicamente en la R2; la R1 se había verificado desde la laptop. No se ejecutó POFF desde el teléfono durante estas pruebas. No se verificó movimiento real de motor ni recorrido de sensores porque no había motor. La imagen inicial de estado OTA, solicitada durante el diagnóstico, no mostraba por sí sola dónde se escribían los comandos; la causa se confirmó al acceder a la pantalla de escritura del teléfono.

Capacidades utilizadas: ECC HW/FW para trazabilidad y revisión de fuentes/esquemas, y Computer Use para comprobar y operar LightBlue en el teléfono autorizado. Verificación real: descubrimiento y lecturas BLE, escritura no actuante, dos pulsos desde laptop y un pulso desde teléfono coordinados con confirmación física del titular. No se repitieron suites de software al no cambiar código. Sin cambios ni despliegues en la web.
