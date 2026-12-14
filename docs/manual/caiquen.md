<!-- Generado por scripts/generar_manual_md.py desde app/static/documentacion/guias/caiquen.json. No editar a mano. -->

# Caiquén

*Telemetría de tractocamión* · Ruta: `/caiquen` · Lectura: 3 min

Banco de las placas Caiquén, el lector que se conecta al puerto de diagnóstico J1939 del tractocamión: se registran por su QR ECUMATICS (por ejemplo, ECUMATICS_V11_0001), se anota su firmware y se sigue su estado, lote e historial. Usa la misma consola que TPMS y Skudo Sigfox.

**Quién puede hacer qué**

- **Administrador**: Todo: recibir, programar, editar, cambios en masa, eliminar, renombrar lotes, costos y materiales.
- **General**: Lo mismo que el administrador dentro de Caiquén, si su cuenta tiene asignado el módulo.
- **Consultor**: Solo consulta y descarga de Excel; no registra, programa, edita ni borra.

## ¿Qué es?

Caiquén es el lector que toma los datos de la computadora del tractocamión (motor, velocidad, temperaturas y códigos de falla) por el puerto de diagnóstico J1939. Este módulo lleva el control de sus placas en el banco de pruebas.

Sin sesión, /caiquen te lleva a su pantalla de acceso, /caiquen/acceso. Entra con la misma cuenta de la plataforma; tu cuenta necesita tener asignado el módulo Caiquén.

![Pantalla de acceso de Caiquén con el tractocamión conectado al lector J1939 y el formulario de inicio de sesión](../../app/static/documentacion/capturas/caiquen/acceso.jpg)

1. Correo
2. Contraseña
3. Entrar

## La consola

Las pestañas son las mismas que en TPMS: Dashboard, Recibir, Programar, Consultar, Inventario, Lotes, Movimientos, Materiales, Costos y Excel, más el «Botón de escaneo». El uso de cada una está explicado en las guías de TPMS y Skudo Sigfox; aquí va lo propio de Caiquén.

![Inventario de Caiquén con sus placas ECUMATICS_V1_…](../../app/static/documentacion/capturas/caiquen/inventario.jpg)

## Recibir y consultar placas Caiquén

### Paso 1. Lee el QR

El QR de la placa es ECUMATICS seguido de la versión de hardware y la serie, por ejemplo ECUMATICS_V11_0001 (hardware V11, serie 0001). Todo el módulo muestra ese código tal como está impreso, también en las altas manuales y en las placas con QR anterior. Si el QR está dañado, escribe el código completo impreso (ECUMATICS_V11_0004). Si escribes solo la serie (0004), se usa la versión elegida en «Versión de las series sueltas» de Recibir (por defecto V11). Un QR de otro módulo se rechaza: en la captura, SF-0002 es una placa Skudo Sigfox.

![Recibir de Caiquén: SF-0002 rechazado por ser Skudo Sigfox, lote Pruebas de campo](../../app/static/documentacion/capturas/caiquen/recibir.jpg)

1. Rechazo: va en Skudo Sigfox
2. Lote
3. Escribir código
4. Iniciar cámara

> **Nota:** Las placas registradas antes con el formato anterior se conservan: se siguen consultando por su serie o por el QR de entonces (CQ-0001 o CAIQUEN-0001), y se ven como ECUMATICS_V1_0001.

### Paso 2. Programar

Busca la placa, escribe el firmware y pulsa «Guardar firmware»: pasa de RECIBIDA a PROGRAMADA.

![Programar de Caiquén](../../app/static/documentacion/capturas/caiquen/programar.jpg)

### Paso 3. Consultar

La ficha muestra hardware, firmware, serie, lote, fechas, operador, nota y el código leído; abajo, el historial.

![Ficha de ECUMATICS_V1_0009 dada de baja por una placa dañada, con su historial](../../app/static/documentacion/capturas/caiquen/consultar.jpg)

1. Placa o serie
2. Ficha
3. Historial

### Paso 4. Lotes

Agrupa las placas por entrega o prueba (por ejemplo «Pruebas de campo») y muestra su avance.

![Lotes de Caiquén](../../app/static/documentacion/capturas/caiquen/lotes.jpg)

## Recibir por lotes

En Recibir, el control «Qué recibes» elige entre «Tarjetas ECUMATICS» y «Caiquén 212». El control «Cómo» elige entre «Una por una», que registra cada lectura al momento, y «Pegar lote», que te deja pegar una lista, revisarla y registrarla completa.

Tarjetas ECUMATICS. Cada línea es un QR completo (ECUMATICS_V11_0001) o una serie de 1 a 4 dígitos. Una serie suelta usa la versión elegida en «Versión de las series sueltas» (por defecto V11). Un QR completo siempre usa la versión que trae. Con «Una por una», cada lectura usa esa misma versión.

Caiquén 212. Cada línea es la tarjeta seguida de la serie de 5 dígitos del Caiquén 212, separadas por espacio, tabulador, coma o punto y coma: por ejemplo, «ECUMATICS_V11_0004 12345». Una serie de 4 o 6 dígitos no se rellena con ceros: la línea sale inválida. Si la tarjeta no está dada de alta, «Tarjeta nueva» la registra en el mismo envío. Con «Una por una», escaneas la tarjeta, escribes la serie y pulsas Enter.

Caiquén 212 sin serie. Pulsa «No trae serie» (o marca «Las líneas sin serie son Caiquén sin serie» en Pegar lote) y el 212 recibe una serie interna X00001, X00002… en orden. Esa serie no se reutiliza: cada número se entrega una sola vez. Pon la etiqueta con ese SN X en el Caiquén.

Revisar antes de registrar. «Revisar» muestra cada línea con su resultado: nueva, repetida, duplicada dentro del mismo lote, en conflicto (una tarjeta ya tiene otra serie, o una serie ya está con otra tarjeta) o inválida. Solo se registran las válidas, y el servidor vuelve a validar al confirmar. Un lote ya registrado no se duplica: sus líneas salen como repetidas.

Etiquetas. Con «Imprimir etiquetas» se envían a la DYMO al registrar. Si la DYMO no está disponible, las parejas quedan guardadas y las etiquetas aparecen como pendientes, para imprimirlas después con «Imprimir pendientes».

Límites. Cada envío admite hasta 500 líneas de tarjetas o 200 de Caiquén 212, y hasta 120 caracteres por línea. Las líneas vacías o que empiezan con # se ignoran.

## Costos

Cada placa es una «Tarjeta ECUMATICS». Su lista de materiales (transceptor CAN, PCB, conector de diagnóstico…) da el costo por QR. Ver la guía Costos y Materiales.

![Costos de Caiquén: tarjeta de 208.30 MXN con tres materiales de demostración](../../app/static/documentacion/capturas/caiquen/costos.jpg)

1. Costo por tarjeta
2. Descargar, importar o agregar
3. Lista de materiales

## En el celular

El menú baja a la barra inferior y el resto de pestañas está en «Más».

![Caiquén en un celular](../../app/static/documentacion/capturas/caiquen/celular.jpg)

## Ficha técnica

| Campo | Detalle |
| --- | --- |
| Rutas | /caiquen (consola) · /caiquen/acceso (inicio de sesión) |
| Formato del QR | ECUMATICS_V11_0001 (también tolera guion, espacios y minúsculas). Siguen aceptándose los formatos anteriores CQ-0001 y CAIQUEN-0001. Solo la serie (4 dígitos) → se usa la versión elegida en Recibir (por defecto V11). |
| Nombre interno | Solo en la base de datos se guarda un nombre interno (CQ-V11-0001). No aparece en pantalla, en el Excel ni en los mensajes. |
| Inventario | Muestra el código ECUMATICS leído de cada placa, también en las altas manuales y en las placas con QR anterior. Orden: versión de hardware y serie, de menor a mayor. La búsqueda revisa el código ECUMATICS, el código QR, la serie, el firmware y la nota. |
| No válidos | QR de Skudo Sigfox, SpeedLocker, Skudo AntiJammer, TPMS o Escáner TQT: se rechazan diciendo a qué módulo van. |
| Estados | RECIBIDA → PROGRAMADA (al guardar firmware) · FALLA · BAJA |
| Exportación | Excel con hojas Placas y Movimientos |
| Tarjetas en Costos/Materiales | Una: Tarjeta ECUMATICS |

## Problemas frecuentes

**No veo Caiquén en el portal o me manda a /inicio.**

Tu cuenta no tiene asignado el módulo. Pide a un administrador que lo active en «Cuentas y módulos».

**Leí una placa y dice que es de Skudo Sigfox u otro módulo.**

El QR no es de Caiquén. Regístrala en el módulo que indica el mensaje.

**El QR real de mi placa no se reconoce.**

Escribe el código completo impreso (ECUMATICS_V11_0004) o da la placa de alta a mano con su versión y serie, y avisa al equipo.

**La serie de mi Caiquén 212 se marca como inválida.**

La serie debe tener exactamente 5 dígitos. Con 4 o 6 dígitos la línea no se registra: corrígela. Si el 212 no trae serie, usa «No trae serie» para recibir una serie interna X.

## Guías relacionadas

- [Skudo Sigfox](skudo-sigfox.md)
- [TPMS](tpms.md)
- [Costos y Materiales](costos-materiales.md)
