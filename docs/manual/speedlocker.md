<!-- Generado por scripts/generar_manual_md.py desde app/static/documentacion/guias/speedlocker.json. No editar a mano. -->

# SpeedLocker

*Limitador de velocidad* · Ruta: `/speedlocker` · Lectura: 4 min

Banco de las placas SpeedLocker: se registran por su QR (SL-0024), se anota su firmware y se sigue su estado, lote e historial. También imprime sus etiquetas DYMO. Usa la misma consola que TPMS.

**Quién puede hacer qué**

- **Administrador**: Todo: recibir, programar, editar, cambios en masa, eliminar, renombrar lotes, costos y materiales.
- **General**: Lo mismo que el administrador dentro de SpeedLocker, si su cuenta tiene asignado el módulo.
- **Consultor**: Solo consulta y descarga de Excel; no registra, programa, edita ni borra.

## ¿Qué es?

SpeedLocker es el módulo de las placas del limitador de velocidad. Su consola es la misma que la de TPMS: Dashboard, Recibir, Programar, Salida, Consultar, Inventario, Lotes, Movimientos, Materiales, Costos y Excel, con barra inferior y «Más» en el celular y el «Botón de escaneo» para usar el celular como lector. El uso de cada pestaña está explicado en la guía de TPMS; aquí solo va lo propio de SpeedLocker.

Las placas SpeedLocker tienen tablas propias (no se mezclan con TPMS, AntiJammer ni Escáner TQT). Sin sesión, /speedlocker te lleva a su pantalla de acceso, /speedlocker/acceso.

![Pantalla de acceso de SpeedLocker con el velocímetro limitado a 100 km/h y el formulario de inicio de sesión](../../app/static/documentacion/capturas/speedlocker/acceso.jpg)

1. Correo
2. Entrar

## La consola

En computadora abre en el Dashboard: placas por estado, actividad de 14 días y últimos movimientos. Las placas se nombran SL-V2-0001, SL-V2-0002…

![Dashboard de SpeedLocker con 8 placas, 5 programadas, la gráfica de actividad y los últimos movimientos](../../app/static/documentacion/capturas/speedlocker/dashboard.jpg)

1. Pestañas (iguales a TPMS)
2. Placas por estado
3. Botón de escaneo

## Recibir placas SpeedLocker

Igual que en TPMS: lote opcional, cámara, lector USB o código escrito.

### Paso 1. Lee el QR

El QR de la placa es SL- seguido de la serie, por ejemplo SL-0024. No trae versión: se registra como hardware V2, así que SL-0009 queda como SL-V2-0009.

![Recibir de SpeedLocker: el código SL-0009 quedó registrado como SL-V2-0009](../../app/static/documentacion/capturas/speedlocker/recibir.jpg)

1. SL-0009 → SL-V2-0009 · registrada
2. Lote
3. Escribir código

### Paso 2. QR de otros módulos

Antes de enviarlo, SpeedLocker revisa si el código es de otro módulo (Caiquén, Skudo Sigfox, Skudo AntiJammer, TPMS o una tarjeta de Escáner TQT) y lo rechaza diciendo dónde va.

![Recibir de SpeedLocker mostrando que SJ_0052 es una placa Skudo AntiJammer](../../app/static/documentacion/capturas/speedlocker/recibir-rechazo.jpg)

1. Rechazo: va en AntiJammer

## Buscar solo con la serie

En Recibir, Programar y Consultar puedes escribir solo la serie.

### Paso 1. La serie se toma como V2

Si escribes solo números, SpeedLocker busca SL-V2-. En la captura, «24» se buscó como SL-V2-0024; como no está registrada, ofrece «Ir a Recibir».

![Consultar de SpeedLocker: la serie 24 se busca como SL-V2-0024 y aparece que no está registrada](../../app/static/documentacion/capturas/speedlocker/consultar.jpg)

1. Solo la serie
2. Se busca como SL-V2-0024

> **Nota:** El texto de ayuda de Recibir dice «se toma como SpeedLocker V2»: es la versión de las placas actuales.

### Paso 2. Ficha de una placa

Con una placa registrada, Consultar muestra hardware V2, firmware, serie, lote, fechas, operador, el código leído y el historial.

![Ficha de SL-V2-0001 programada con SL_FW_DEMO_2.0.1 y su historial](../../app/static/documentacion/capturas/speedlocker/consultar-ok.jpg)

1. Ficha
2. Historial

## Inventario y el resto de pestañas

Inventario, Lotes, Movimientos y Excel funcionan igual que en TPMS (filtros, edición, cambios en masa todo o nada, renombrar lotes, bitácora y exportación). Programar anota el firmware y pasa la placa de RECIBIDA a PROGRAMADA.

Costos y Materiales: en SpeedLocker cada placa es una tarjeta «SpeedLocker». Mientras el inventario de materiales no se active, la pestaña Materiales muestra «Inventario preparado, sin activar». Ver la guía Costos y Materiales.

![Inventario de SpeedLocker con nueve placas SL-V2, cinco programadas con SL_FW_DEMO_2.0.1](../../app/static/documentacion/capturas/speedlocker/inventario.jpg)

1. Buscar y filtros
2. Placas SL-V2-…

## Salida: finalizar y entregar a almacén

### Paso 1. Marca la placa como finalizada

Cuando la placa ya está programada y soldada, abre «Salida», elige «Finalizar» y escanea su QR o el de su etiqueta, o escribe la serie. Cada placa que leas queda finalizada sin pedir confirmación.

### Paso 2. Entrégala a almacén

Al llevarla a almacén, elige «Entregar a almacén» y escanéala otra vez. Solo se entregan placas finalizadas; si falta un paso, la aplicación lo dice.

### Paso 3. Varias a la vez

En Inventario filtra por estado o lote, selecciona las placas y usa «Cambiar estado». Si una no cumple el orden, no cambia ninguna.

### Paso 4. Corrige un error

En Inventario pulsa «Editar» y elige el estado anterior. Se borran las fechas de los pasos posteriores y el cambio queda en Movimientos.

## Etiquetas DYMO

### Paso 1. Elige los números

Abre «Etiquetas DYMO». Escribe un número o un código (24, 0024 o SL-0024), agrega un rango con «Desde» y «Hasta» o elige un lote completo. Caben hasta 100 etiquetas por tanda y la placa no tiene que estar registrada.

### Paso 2. Revisa la vista previa

Cada etiqueta lleva «SpeedLocker», su número y un QR que abre la ficha de la placa con el firmware que trae. Quita las que no quieras o usa «Vaciar lista».

### Paso 3. Imprime

Elige la DYMO compartida, DYMO Connect o el navegador, indica las copias (hasta 20) y pulsa «Imprimir etiquetas». Con la DYMO compartida se ve el avance y, si alguna no sale, cuál fue.

## Ficha técnica

| Campo | Detalle |
| --- | --- |
| Rutas | /speedlocker (consola) · /speedlocker/acceso (inicio de sesión) · mismas pestañas que TPMS (#recibir, #costos…) |
| Formato del QR | SL-0024 → SL-V2-0024. También acepta SPEEDLOCKER-0024, prefijo PCB, guion bajo o espacio, minúsculas y versión explícita (SL-V2-0024, SL_V2_1_0024 → V2.1). |
| Versión por omisión | V2 (las placas son hardware V2.0 y el QR no trae versión). Solo la serie (24) → SL-V2-0024. |
| No válidos | Versión 0 o serie 0000. QR de Caiquén, Skudo Sigfox, Skudo AntiJammer, TPMS o Escáner TQT: se rechazan diciendo a qué módulo van. |
| Estados | RECIBIDA → PROGRAMADA (al guardar firmware) → FINALIZADA (soldada) → ENTREGADA (en almacén) · FALLA · BAJA |
| Exportación | SpeedLocker_placas_AAAAMMDD.xlsx con hojas Placas y Movimientos (últimos 2000) |
| Etiqueta | DYMO 30334 (57 × 32 mm): «SpeedLocker», el número de 4 dígitos (0001 a 9999) y un QR con la dirección de la ficha |
| Tarjetas en Costos/Materiales | Una: SpeedLocker |

## Problemas frecuentes

**Escribí la serie y busca SL-V2 aunque la ayuda dice V1.**

Es correcto: sin versión, SpeedLocker usa V2. Si tu placa es de otra versión, escribe el nombre completo (por ejemplo SL-V3-0024).

**Leí una placa y dice que es de AntiJammer, TPMS u otro módulo.**

El QR no es de SpeedLocker. Regístrala en el módulo que indica el mensaje.

**«no es un QR de placa SpeedLocker (ej. SL-0024)».**

El texto no tiene el formato SL-serie. Revisa el QR o escribe la serie impresa.

**Materiales dice «Inventario preparado, sin activar».**

Falta registrar las entradas y activar el inventario. Ver la guía Costos y Materiales.

## Guías relacionadas

- [TPMS](tpms.md)
- [Costos y Materiales](costos-materiales.md)
- [Skudo AntiJammer](skudo-antijammer.md)
