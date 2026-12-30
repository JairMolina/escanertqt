# Cambios hechos durante la contingencia

Corte: **2026-12-29 17:58**. Compara la base local con la de antes de la contingencia (respaldo de producción del 2026-12-18 03:00). Las dos se revisaron en solo lectura.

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

**Ensayo de fusión (el sexto),** en copias desechables: 58 705 cambios aplicados sobre la foto base, `verificar` OK, 0 casos por revisar y 0 incongruencias. El resultado es igual a la base local en 57 de las 58 tablas que se fusionan; en la otra (`pcb_inventario`) solo difiere la fecha de actualización de 19 placas, que no viaja sola.

**Límite del ensayo:** no incluye lo que producción haya registrado después del 18 de diciembre a las 03:00. Eso solo se sabrá al fusionar, y ahí sí pueden salir casos por revisar.

## Qué cambió

| Dato | Antes | Ahora | Diferencia |
| --- | --- | --- | --- |
| Tarjetas finalizadas | 65 | 76 | +11 |
| Tarjetas con algún dato cambiado | | | 26 |
| R3 asignadas a una tarjeta | | | 13 |
| R3 aprobadas | 62 | 82 | +20 |
| R1 que pasan de FW 4.4 a 5.0 en el inventario | | | 7 |
| Pruebas TQT | 1831 | 2118 | +287 |
| Eventos de prueba | 480 201 | 537 827 | +57 626 |
| Campañas de resistencia | 121 | 167 | +46 |
| Ciclos de campaña | 1539 | 1781 | +242 |
| Candados de Skytec registrados | 148 | 164 | +16, de 8 tarjetas |
| Renglones de consumo de materiales | 1200 | 1437 | +237 |
| Altas de ESP32 de R1 | 75 | 84 | +9 |
| Claves OTA | 78 | 86 | +8 |
| Trabajos de programación por Bluetooth | 113 | 133 | +20 (19 verificados) |
| Etiquetas de cable R3 hechas | 60 | 73 | +13 |
| Movimientos (`escaneos`) | 3047 | 3174 | +127 |

**No viaja a producción:** la cola de la DYMO (64 etiquetas), agentes, estaciones y comandos. No se crearon cuentas.

## Tarjetas

### Finalizadas en local (11)

| Tarjeta | R3 | Finalizado | Entrega | Gabinete | FW R1 en inventario | Candados R1 y R2 |
| --- | --- | --- | --- | --- | --- | --- |
| 0052 | 0055 | 2026-10-28 | — | Translock | 4.3 | ya existían |
| 0058 | 0066 | 2026-12-22 | — | Quintalock | 5.0 | creados en local |
| 0064 | 0085 | 2026-11-12 | — | Quintalock | 5.0 | ya existían |
| 0074 | 0107 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0076 | 0029 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0098 | 0057 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0103 | 0046 | 2026-12-23 | 2026-12-22 | Quintalock | **4.4** | creados en local |
| 0104 | 0090 | 2026-12-08 | — | **sin capturar** | sin cambio | ya existían |
| 0123 | 0040 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0125 | 0100 | 2026-12-23 | 2026-12-22 | Quintalock | 5.0 | creados en local |
| 0128 | 0079 | 2026-12-23 | — | Quintalock | 5.0 | creados en local |

Los 16 candados creados en local son **reales en Skytec**.

**Fechas anteriores a la contingencia (0052, 0064 y 0104).** No es un daño de la base. Cuando la app pone la fecha sola, usa la más reciente entre la primera prueba aprobada y el candado, no el día en que se asigna la R3. La de la 0052 se guardó a mano. Las tres se completaron en local entre el 23 y el 28 de diciembre, así que no salen como finalizadas en el reporte de esos días.

### Con otros cambios (15)

| Tarjeta | Cambio |
| --- | --- |
| 0029 | R3 0065 y gabinete Translock. No quedó finalizada: le faltan los candados |
| 0048 | R3 0024. No quedó finalizada: le faltan los candados |
| 0085 | Fecha de entrega: de 2026-11-27 a 2026-12-22 |
| 0029, 0048, 0049, 0052, 0056 y 0085 | Etiqueta «Aprobada» impresa |
| 0050, 0065, 0066, 0068, 0099, 0101, 0107, 0119, 0121 y 0122 | Etiqueta de tarjeta impresa el 23 de diciembre |

### R3 aprobadas en local (20)

El 23 de diciembre, de 17:31 a 17:37: 0033, 0035, 0042, 0047, 0052, 0056, 0058, 0063, 0064, 0067, 0068, 0069, 0076, 0080, 0094, 0095, 0097, 0103, 0106 y 0112.

## Pruebas

287 en total: 89 aprobadas, 20 aprobadas con advertencias, 93 fallidas y 85 no verificadas. De las 46 campañas, 5 terminaron, 9 fallaron y 32 se detuvieron.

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
| 0056 | 24 al 28-dic | 7 | 20 | 26 | 20 | **fallida** |
| 0049 | 24 al 28-dic | 18 | 0 | 36 | 21 | **no verificada** |
| 0048 | 28-dic | 8 | 0 | 2 | 1 | aprobada |

138 pruebas fallidas o no verificadas no quedaron enlazadas a la tarjeta porque la placa no llegó a identificarse; aquí se cuentan en la tarjeta que se pidió probar. También pasaba antes de la contingencia.

Varias campañas del 28 de diciembre dicen «FW 5.0» en su nombre, pero las R1 0029, 0048, 0049, 0052 y 0056 respondieron 4.3 o 4.4, igual que en el inventario. Ese texto lo escribe la persona y no prueba qué firmware trae la placa.

## Por revisar

Ninguno impide la fusión. Se corrigen en la web, no con SQL.

1. **0104:** está finalizada sin gabinete. Por eso se le descontaron 17 materiales y no 22: faltan la caja, el actuador, el silicón, el catalizador y las abrazaderas. Al capturar el gabinete, revisar que se agreguen.
2. **0103:** el inventario dice FW 4.4, pero la placa respondió 5.0. Su grabación quedó sin confirmar; volver a grabarla por Bluetooth.
3. **0029 y 0048:** crear sus candados en Skytec para que se finalicen. En la 0029 se capturó 2026-12-28 como fecha de finalizado y la app la quitó por esa razón.
4. **0056:** su última prueba concluyente falló (28 de diciembre, 13:01). La app no la finalizará, aunque se le asigne R3, hasta que apruebe otra vez.
5. **0049:** tiene 36 fallas y 18 aprobadas. Como su última prueba concluyente fue aprobada y ya tiene candados, quedará finalizada en cuanto se le asigne R3. Conviene repetir la prueba antes.
6. **R3 0107 (tarjeta 0074) y R3 0040 (tarjeta 0123):** se asignaron sin estar marcadas como aprobadas. La app no lo exige para finalizar; marcarlas si están bien.
7. **0052, 0064 y 0104:** confirmar si se quiere conservar su fecha de finalizado.
8. **0052, 0058, 0064, 0104 y 0128:** no tienen fecha de entrega. Capturarla si ya se entregaron.
9. **13 etiquetas R3 impresas el 29 de diciembre antes de la 1.4.149:** en producción saldrán como pendientes de imprimir.

## Versiones instaladas en local

La foto base se preparó con la 1.4.144. Detalle en `CHANGELOG.md`.

| Versión | Fecha | Cambio |
| --- | --- | --- |
| 1.4.145 | 21-dic | Las pruebas automáticas reconocen la trama `S38` del FW 5.0 |
| 1.4.146 y 1.4.147 | 21-dic | La R1 ya no queda como `0000` al programarla por Bluetooth; la corrección es automática |
| 1.4.148 | 22-dic | Una grabación Bluetooth pendiente ya no bloquea las demás placas |
| 1.4.149 | 29-dic | El lote de R3 muestra las aprobadas y las ya impresas. Agrega la tabla `dymo_r3_impresas`, todavía vacía |

Todas están en `main`. Producción debe recibir la 1.4.149 antes de la fusión.

## Respaldo de este corte

`respaldos/tqt_20261229_1758.db`, `integrity_check` ok.
SHA-256: `0e2e634a8ca9662ba60a92663785b671cd2fff38457929a9b92b03155a2e4756`

Está en esta misma PC y no se sube a GitHub. Conviene guardar otra copia fuera de ella, junto con la carpeta `respaldos/contingencia-20261221/`.
