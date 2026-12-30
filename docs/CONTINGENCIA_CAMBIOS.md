# Cambios hechos durante la contingencia

Corte: **2026-12-30 10:45**. Compara la base local con la de antes de la contingencia (respaldo de producción del 2026-12-18 03:00). Las dos se revisaron en solo lectura.

La guía de trabajo y de fusión está en `docs/CONTINGENCIA_LOCAL_20261221.md`; el detalle hora por hora, en su Bitácora.

## Resultado

**La base está sana y sus cambios se pueden llevar a producción.** No se borró ni se dio de alta ninguna placa o tarjeta: siguen siendo 448 placas y 101 tarjetas.

| Comprobación | Antes | Ahora |
| --- | --- | --- |
| `integrity_check` | ok | ok |
| Referencias rotas | 0 | 0 |
| Placas asignadas sin tarjeta, o al revés | 0 | 0 |
| MAC o nombres repetidos; placas en dos tarjetas | 0 | 0 |
| Pruebas, campañas o grabaciones STM32 por cable en curso | 0 | 0 |

La foto base no ha cambiado: su huella coincide con `SHA256.txt`.

**Ensayo de fusión (el séptimo),** en copias desechables y con la web 1.4.150: 59 654 cambios aplicados sobre la foto base, `verificar` OK, 0 casos por revisar y 0 incongruencias. El resultado es igual a la base local en todas las tablas que se fusionan (sin contar fechas de actualización y contadores de impresión), también después de que la app concilia fechas y materiales.

**Límite del ensayo:** no incluye lo que producción haya registrado después del 18 de diciembre a las 03:00. Eso solo se sabrá al fusionar, y ahí sí pueden salir casos por revisar.

## Qué cambió

| Dato | Antes | Ahora | Diferencia |
| --- | --- | --- | --- |
| Tarjetas finalizadas | 65 | 81 | +16 |
| Tarjetas con algún dato cambiado | | | 27 |
| R3 asignadas a una tarjeta | | | 15 |
| R3 aprobadas | 62 | 82 | +20 |
| R1 que pasan a FW 5.0 en el inventario | | | 8 |
| Pruebas TQT | 1831 | 2121 | +290 |
| Eventos de prueba | 480 201 | 538 659 | +58 458 |
| Campañas de resistencia | 121 | 167 | +46 |
| Ciclos de campaña | 1539 | 1781 | +242 |
| Candados de Skytec registrados | 148 | 168 | +20, de 10 tarjetas |
| Renglones de consumo de materiales | 1200 | 1521 | +321 |
| Altas de ESP32 de R1 | 75 | 84 | +9 |
| Claves OTA | 78 | 86 | +8 |
| Trabajos de programación por Bluetooth | 113 | 133 | +20 (19 verificados) |
| Etiquetas de cable R3 hechas | 60 | 75 | +15 |
| Movimientos (`escaneos`) | 3047 | 3194 | +147 |
| Devoluciones cerradas | | | 1 (tarjeta 0019) |

**No viaja a producción:** la cola de la DYMO (66 etiquetas), agentes, estaciones y comandos. No se crearon cuentas.

## Tarjetas

### Finalizadas en local (16)

| Tarjeta | R3 | Finalizado | Entrega | Gabinete | FW R1 en inventario | Candados R1 y R2 |
| --- | --- | --- | --- | --- | --- | --- |
| 0019 | 0022 (ya la tenía) | 2026-12-30 | 2026-12-30 | Translock | 4.2 | ya existían |
| 0029 | 0065 | 2026-12-30 | 2026-12-30 | Translock | 4.4 | creados en local |
| 0048 | 0024 | 2026-12-30 | 2026-12-30 | Translock | 4.3 | creados en local |
| 0049 | 0097 | 2026-10-27 | 2026-12-30 | Translock | 4.3 | ya existían |
| 0052 | 0055 | 2026-10-28 | 2026-12-30 | Translock | 4.3 | ya existían |
| 0056 | 0076 | 2026-10-27 | — | Translock | 4.4 | ya existían |
| 0058 | 0066 | 2026-12-22 | — | Quintalock | 5.0 | creados en local |
| 0064 | 0085 | 2026-11-12 | — | Quintalock | 5.0 | ya existían |
| 0074 | 0107 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0076 | 0029 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0098 | 0057 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0103 | 0046 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0104 | 0090 | 2026-12-08 | 2026-12-30 | Translock | 4.4 | ya existían |
| 0123 | 0040 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0125 | 0100 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0128 | 0079 | 2026-12-23 | — | Quintalock | 5.0 | creados en local |

Los 20 candados registrados en local ya existen **de verdad en Skytec**: la fusión solo lleva la marca. No volver a crearlos.

**0019:** estaba devuelta por almacén desde el 7 de diciembre. Aprobó el 30 de diciembre a las 09:52, eso cerró la devolución y se entregó otra vez. En producción todavía aparece como devuelta; la fusión la actualiza.

**0103:** su FW 5.0 se corrigió a mano el 30 de diciembre, porque es lo que respondió la placa al aprobar. La grabación por Bluetooth sigue sin confirmar (`prepared`).

**Fechas anteriores a la contingencia (0049, 0052, 0056, 0064 y 0104).** No es un daño de la base. Cuando la app pone la fecha sola, usa la más reciente entre la primera prueba aprobada y el candado, no el día en que se asigna la R3. La de la 0052 se guardó a mano. Todas se completaron en local entre el 23 y el 30 de diciembre, así que no salen como finalizadas en el reporte de esos días.

### Con otros cambios

| Tarjeta | Cambio |
| --- | --- |
| 0085 | Fecha de entrega: de 2026-11-27 a 2026-12-22 |
| 0029, 0048, 0049, 0052, 0056 y 0085 | Etiqueta «Aprobada» impresa |
| 0050, 0065, 0066, 0068, 0099, 0101, 0107, 0119, 0121 y 0122 | Etiqueta de tarjeta impresa el 23 de diciembre |

### R3 aprobadas en local (20)

El 23 de diciembre, de 17:31 a 17:37: 0033, 0035, 0042, 0047, 0052, 0056, 0058, 0063, 0064, 0067, 0068, 0069, 0076, 0080, 0094, 0095, 0097, 0103, 0106 y 0112.

## Pruebas

290 en total: 90 aprobadas, 21 aprobadas con advertencias, 93 fallidas y 86 no verificadas. De las 46 campañas, 5 terminaron, 9 fallaron y 32 se detuvieron.

| Tarjeta | Días | Aprobadas | Con advertencias | Fallidas | No verificadas | Última |
| --- | --- | --- | --- | --- | --- | --- |
| 0128 | 21-dic | 1 | 0 | 15 | 2 | aprobada |
| 0076 | 21-dic | 1 | 0 | 0 | 9 | aprobada |
| 0058 | 21 y 22-dic | 5 | 0 | 2 | 5 | no verificada |
| 0064 | 21-dic | 1 | 0 | 0 | 2 | aprobada |
| 0098 | 21-dic | 1 | 0 | 3 | 3 | aprobada |
| 0103 | 21-dic | 1 | 0 | 1 | 1 | aprobada |
| 0085 | 21-dic | 1 | 0 | 0 | 0 | aprobada |
| 0074 | 21-dic | 1 | 0 | 0 | 3 | aprobada |
| 0125 | 21-dic | 1 | 0 | 0 | 1 | aprobada |
| 0123 | 21-dic | 3 | 0 | 2 | 4 | aprobada |
| 0052 | 23 al 28-dic | 26 | 0 | 5 | 6 | aprobada |
| 0029 | 23 al 28-dic | 14 | 0 | 1 | 7 | no verificada |
| 0056 | 24 al 30-dic | 7 | 21 | 26 | 20 | aprobada con advertencias |
| 0019 | 30-dic | 1 | 0 | 0 | 1 | aprobada |
| 0049 | 24 al 28-dic | 18 | 0 | 36 | 21 | **no verificada** |
| 0048 | 28-dic | 8 | 0 | 2 | 1 | aprobada |

138 pruebas fallidas o no verificadas no quedaron enlazadas a la tarjeta porque la placa no llegó a identificarse; aquí se cuentan en la tarjeta que se pidió probar. También pasaba antes de la contingencia.

Varias campañas del 28 de diciembre dicen «FW 5.0» en su nombre, pero las R1 0029, 0048, 0049, 0052 y 0056 respondieron 4.3 o 4.4, igual que en el inventario. Ese texto lo escribe la persona y no prueba qué firmware trae la placa.

## Por revisar

Ninguno impide la fusión. Se corrigen en la web, no con SQL.

1. **Entrega sin capturar:** 0056, 0058, 0064 y 0128 están finalizadas sin fecha de entrega. Capturarla si ya se entregaron.
2. **Fechas de finalizado:** confirmar las de 0049, 0052, 0056, 0064 y 0104, anteriores al día en que se completaron.
3. **R3 0107 (tarjeta 0074) y R3 0040 (tarjeta 0123):** se asignaron sin estar marcadas como aprobadas. La app no lo exige; marcarlas si están bien.
4. **Etiquetas R3 ya impresas:** la tabla `dymo_r3_impresas` sigue vacía. Las impresas en local antes de la 1.4.149, incluidas 13 del 29 de diciembre, solo constan en la cola de la DYMO, que no viaja: en producción pueden salir como pendientes. No reimprimirlas sin comprobar.

Resueltos el 30 de diciembre: gabinete de la 0104, firmware de la 0103, candados de la 0029 y la 0048, devolución de la 0019, y R3 y gabinete de la 0049 y la 0056.

## Versiones instaladas en local

La foto base se preparó con la 1.4.144. Detalle en `CHANGELOG.md`.

| Versión | Fecha | Cambio |
| --- | --- | --- |
| 1.4.145 | 21-dic | Las pruebas automáticas reconocen la trama `S38` del FW 5.0 |
| 1.4.146 y 1.4.147 | 21-dic | La R1 ya no queda como `0000` al programarla por Bluetooth; la corrección es automática |
| 1.4.148 | 22-dic | Una grabación Bluetooth pendiente ya no bloquea las demás placas |
| 1.4.149 | 29-dic | El lote de R3 muestra las aprobadas y las ya impresas. Agrega la tabla `dymo_r3_impresas`, todavía vacía |
| 1.4.150 | 30-dic | Las tarjetas devueltas dicen qué les falta y se fechan con la prueba nueva; botón Reporte Externo legible. Sin tablas nuevas |

`main` llega hasta la 1.4.149: **falta llevar ahí la 1.4.150** antes de fusionar. Producción debe recibir la 1.4.150 o posterior antes de aplicar el paquete.

## Respaldo de este corte

`respaldos/tqt_20261230_1045.db`, `integrity_check` ok.
SHA-256: `94f2fa2a00cffe243b77a17f42773015fe4c25a4f5076ad5e6c1bb21431af827`

Está en esta misma PC y no se sube a GitHub. Conviene guardar otra copia fuera de ella, junto con la carpeta `respaldos/contingencia-20261221/`.
