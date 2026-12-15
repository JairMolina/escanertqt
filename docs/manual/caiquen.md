<!-- Generado por scripts/generar_manual_md.py desde app/static/documentacion/guias/caiquen.json. No editar a mano. -->

# Caiquén

*Telemetría de tractocamión* · Ruta: `/caiquen` · Lectura: 4 min

Banco de las ECUMATICS (la tarjeta electrónica del Caiquén) y de los Caiquén 212 (el lector que se conecta al puerto de diagnóstico J1939 del tractocamión). Sigue 5 pasos: programar la ECUMATICS, recibirla por su QR, recibir el Caiquén 212, emparejarlos y sacar la etiqueta DYMO, el inventario y el Excel. Usa la misma consola que TPMS y Skudo Sigfox.

**Quién puede hacer qué**

- **Administrador**: Todo: programar, recibir, emparejar, editar, cambios en masa, eliminar, renombrar lotes de recepción, costos y materiales.
- **General**: Lo mismo que el administrador dentro de Caiquén, si su cuenta tiene asignado el módulo.
- **Consultor**: Solo consulta y descarga de Excel; no programa, recibe, empareja, edita ni borra.

## ¿Qué es?

Caiquén es el lector que toma los datos de la computadora del tractocamión (motor, velocidad, temperaturas y códigos de falla) por el puerto de diagnóstico J1939. Este módulo lleva el control de sus tarjetas ECUMATICS y de los Caiquén 212 en el banco de pruebas.

Sin sesión, /caiquen te lleva a su pantalla de acceso, /caiquen/acceso. Entra con la misma cuenta de la plataforma; tu cuenta necesita tener asignado el módulo Caiquén.

![Pantalla de acceso de Caiquén con el tractocamión conectado al lector J1939 y el formulario de inicio de sesión](../../app/static/documentacion/capturas/caiquen/acceso.jpg)

1. Correo
2. Contraseña
3. Entrar

## Cómo se llama cada cosa

ECUMATICS es la tarjeta electrónica; se identifica por su QR (por ejemplo ECUMATICS_V11_0012). Caiquén 212 es el dispositivo; trae impresa una serie de 5 dígitos que se teclea, y algunos no la traen. Pareja es una ECUMATICS con un Caiquén 212, siempre 1 a 1; de la pareja sale la etiqueta DYMO.

Serie asignada por TQT es la que recibe un Caiquén 212 que no trae serie: la letra X y 5 dígitos (X00008, X00009…). Las de fábrica son solo 5 dígitos, así que nunca se confunden. Las series internas anteriores de 5 dígitos (por ejemplo 00002) se conservan tal cual.

Lote de recepción es solo un nombre para agrupar lo que recibes juntos (por ejemplo «Marzo 2026»). Para registrar muchas piezas de una vez no se usa el lote: se usa «Pegar lista» o «Por cantidad».

## La consola

Abre en Inicio: cinco tarjetas numeradas, una por paso, con lo que está pendiente (ECUMATICS sin firmware, recibidas hoy, Caiquén 212 sin tarjeta, ECUMATICS sin pareja, parejas sin etiqueta impresa) y un botón al paso. Un glosario plegable explica los nombres.

El menú tiene dos grupos. Flujo: Inicio, 1 Programar, 2 Recibir ECUMATICS, 3 Recibir Caiquén 212, 4 Emparejar y 5 Inventario; Programar y Emparejar muestran un contador de pendientes. Consulta: Dashboard, Consultar, Lotes de recepción, Movimientos, Materiales, Costos y Excel, más el «Botón de escaneo».

En el celular, la barra inferior trae Inicio, Recibir, Emparejar, Inventario y Más; Programar, Recibir Caiquén 212 y el grupo Consulta están en «Más».

![Inventario de Caiquén con sus ECUMATICS (ECUMATICS_V1_…)](../../app/static/documentacion/capturas/caiquen/inventario.jpg)

## Los 5 pasos

### Paso 1. 1. Programar la ECUMATICS

En Programar escanea o teclea la ECUMATICS, escribe el firmware con el que la programaste y pulsa «Guardar firmware»: pasa de RECIBIDA a PROGRAMADA. Con «Programar varias seguidas», cada ECUMATICS que leas se guarda con el mismo firmware.

![Programar de Caiquén](../../app/static/documentacion/capturas/caiquen/programar.jpg)

### Paso 2. 2. Recibir ECUMATICS

En Recibir ECUMATICS elige «Escanear una a una» (cámara, lector USB, celular vinculado o serie tecleada) o «Pegar lista» (un QR o serie de 1 a 4 dígitos por línea; se revisa y se registra completa). El QR es ECUMATICS seguido de la versión y la serie, por ejemplo ECUMATICS_V11_0001. Si escribes solo la serie (0004) se usa la versión de «Lote y opciones avanzadas» (por defecto V11); ahí mismo está el lote de recepción, que es opcional. Un QR de otro módulo se rechaza diciendo a cuál va; en la captura, SF-0002 es una Skudo Sigfox.

![Recibir ECUMATICS: SF-0002 rechazado por ser Skudo Sigfox, lote de recepción Pruebas de campo](../../app/static/documentacion/capturas/caiquen/recibir.jpg)

> **Nota:** Las ECUMATICS registradas antes con el formato anterior se conservan: se siguen consultando por su serie o por el QR de entonces (CQ-0001 o CAIQUEN-0001), y se ven como ECUMATICS_V1_0001.

### Paso 3. 3. Recibir Caiquén 212

En Recibir Caiquén 212, arriba ves «Siguiente serie asignada por TQT» (por ejemplo X00008). Elige «Por cantidad» (indica cuántos llegaron, teclea la serie de 5 dígitos de los que la traen y marca «No trae serie» en los demás) o «Pegar lista» (una serie por línea; escribe - en los que no la traen). El lote y el firmware están en «Lote y firmware». Pulsa Revisar: la vista previa resume el resultado y «Detalle de las filas» muestra la serie real de cada fila («12345 · la trae» o «X00008 · asignada por TQT») y un resumen como «5 traen serie · 3 recibirán X00008–X00010 · 0 en conflicto». Entonces pulsa «Registrar 8 Caiquén 212». Al terminar puedes copiar las series asignadas para ponerlas en el Caiquén 212.

### Paso 4. 4. Emparejar

En Emparejar, paso 1: escanea o escribe la ECUMATICS, o abre «O elígela de la lista» (las que no tienen pareja, con búsqueda) y pulsa «Usar». Paso 2: teclea la serie de 5 dígitos del Caiquén 212, pulsa «No trae serie» para que TQT le asigne la siguiente (X00008), o pulsa «Emparejar» en la fila del Caiquén 212 que ya recibiste. Deja marcada «Imprimir la etiqueta al emparejar» y pulsa «Emparejar e imprimir etiqueta». En «Firmware y opciones» puedes poner el firmware del Caiquén 212 y marcar «Registrar la ECUMATICS si no existe», solo si es nueva. El mensaje «Listo: ECUMATICS_V11_0012 ↔ 12345. Escanea la siguiente» queda a la vista y la pareja nueva se resalta en «Parejas». «Caiquén 212 sin tarjeta», «Pegar lista de parejas» y «Parejas» están plegadas con su total: pulsa el título para abrirlas. Si la ECUMATICS no está programada se avisa, pero no se bloquea; si está de baja, no se empareja. «Deshacer» devuelve el Caiquén 212 a la lista «sin tarjeta» con su serie. Para muchas parejas, abre «Pegar lista de parejas».

### Paso 5. 5. Etiquetas, Inventario y Excel

La etiqueta DYMO lleva el QR «CAIQUEN 212 SN 12345» y la ECUMATICS. Si la DYMO no está disponible, la pareja queda guardada y puedes reimprimir desde la lista de parejas. El Inventario muestra las ECUMATICS y, en «Caiquén 212», los emparejados y los que siguen sin tarjeta. Excel descarga las hojas «Placas» (las ECUMATICS), «Movimientos» y «Parejas».

## Consultar y lotes de recepción

### Paso 1. Consultar

La ficha muestra hardware, firmware, serie, lote de recepción, fechas, operador, nota y el código leído; abajo, el historial.

![Ficha de ECUMATICS_V1_0009 dada de baja por una ECUMATICS dañada, con su historial](../../app/static/documentacion/capturas/caiquen/consultar.jpg)

1. Placa o serie
2. Ficha
3. Historial

### Paso 2. Lotes de recepción

Agrupa las ECUMATICS por entrega o prueba (por ejemplo «Pruebas de campo») y muestra su avance.

![Lotes de recepción de Caiquén](../../app/static/documentacion/capturas/caiquen/lotes.jpg)

## Revisar antes de registrar y límites

«Revisar» muestra cada línea con su resultado: nueva o lista, repetida, repetida dentro de la misma lista, en conflicto (una ECUMATICS ya tiene otra serie, o una serie ya está con otra ECUMATICS) o no válida. Solo se registran las válidas, y el servidor vuelve a comprobar todo al confirmar. Una lista ya registrada no se duplica: sus líneas salen como repetidas. Una serie de 4 o 6 dígitos no se rellena con ceros: la línea sale no válida.

Una serie asignada por TQT no se reutiliza: cada número se entrega una sola vez, aunque deshagas la pareja. Si pegas «-» sobre una ECUMATICS que ya está emparejada, queda como «ya emparejada», no como conflicto.

Cada envío admite hasta 1000 líneas o series. Las líneas vacías o que empiezan con # se ignoran.

## Costos

Cada ECUMATICS es una «Tarjeta ECUMATICS» en Costos y Materiales. Su lista de materiales (transceptor CAN, PCB, conector de diagnóstico…) da el costo por QR. Ver la guía Costos y Materiales.

![Costos de Caiquén: tarjeta de 208.30 MXN con tres materiales de demostración](../../app/static/documentacion/capturas/caiquen/costos.jpg)

1. Costo por tarjeta
2. Descargar, importar o agregar
3. Lista de materiales

## En el celular

La barra inferior trae Inicio, Recibir, Emparejar, Inventario y Más; el resto de secciones está en «Más». Las vistas previas se muestran como tarjetas, con botones de 44 px. Para no bajar tanto, las secciones largas se pliegan: pulsa su título para abrirlas o cerrarlas, y el dispositivo recuerda cómo las dejaste.

![Caiquén en un celular](../../app/static/documentacion/capturas/caiquen/celular.jpg)

## Ficha técnica

| Campo | Detalle |
| --- | --- |
| Rutas | /caiquen (consola) · /caiquen/acceso (inicio de sesión) |
| Vista inicial | Inicio: los 5 pasos con sus pendientes |
| Formato del QR de la ECUMATICS | ECUMATICS_V11_0001 (también tolera guion, espacios y minúsculas). Siguen aceptándose los formatos anteriores CQ-0001 y CAIQUEN-0001. Solo la serie (4 dígitos) → se usa la versión de «Opciones avanzadas» en Recibir ECUMATICS (por defecto V11). |
| Serie del Caiquén 212 | De fábrica: 5 dígitos, se teclea. Asignada por TQT: X y 5 dígitos (X00008), sin repetirse. Las internas anteriores de 5 dígitos se conservan. |
| Etiqueta | DYMO con QR «CAIQUEN 212 SN 12345» y la ECUMATICS |
| Nombre interno | Solo en la base de datos se guarda un nombre interno (CQ-V11-0001). No aparece en pantalla, en el Excel ni en los mensajes. |
| Inventario | Muestra el código ECUMATICS de cada tarjeta, también en las altas manuales y en las ECUMATICS con QR anterior, y los Caiquén 212 emparejados y sin tarjeta. La búsqueda revisa el código, la serie, el firmware y la nota. |
| No válidos | QR de Skudo Sigfox, SpeedLocker, Skudo AntiJammer, TPMS o Escáner TQT: se rechazan diciendo a qué módulo van. |
| Estados de la ECUMATICS | RECIBIDA → PROGRAMADA (al guardar firmware) · FALLA · BAJA |
| Exportación | Excel con las hojas Placas (ECUMATICS), Movimientos y Parejas |
| Tarjetas en Costos/Materiales | Una: Tarjeta ECUMATICS |

## Problemas frecuentes

**No veo Caiquén en el portal o me manda a /inicio.**

Tu cuenta no tiene asignado el módulo. Pide a un administrador que lo active en «Cuentas y módulos».

**Leí una ECUMATICS y dice que es de Skudo Sigfox u otro módulo.**

El QR no es de Caiquén. Regístrala en el módulo que indica el mensaje.

**El QR real de mi ECUMATICS no se reconoce.**

Escribe el código completo impreso (ECUMATICS_V11_0004) o dala de alta a mano en Inventario con su versión y serie, y avisa al equipo.

**La serie de mi Caiquén 212 se marca como no válida.**

La serie debe tener exactamente 5 dígitos. Con 4 o 6 dígitos la línea no se registra: corrígela. Si el Caiquén 212 no trae serie, pulsa «No trae serie» (o escribe - en la lista) y TQT le asigna una serie X.

**Al emparejar dice que la ECUMATICS no está registrada.**

Marca «Registrar la ECUMATICS si no existe» si es nueva, o recíbela antes en Recibir ECUMATICS.

**La etiqueta no se imprimió.**

La DYMO compartida no estaba disponible. La pareja quedó guardada: usa «Reimprimir» en la lista de parejas.

## Guías relacionadas

- [Skudo Sigfox](skudo-sigfox.md)
- [TPMS](tpms.md)
- [Costos y Materiales](costos-materiales.md)
