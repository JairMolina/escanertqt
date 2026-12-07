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

![Inventario de Caiquén con sus placas CQ-V1](../../app/static/documentacion/capturas/caiquen/inventario.jpg)

## Recibir y consultar placas Caiquén

### Paso 1. Lee el QR

El QR de la placa es ECUMATICS seguido de la versión de hardware y la serie, por ejemplo ECUMATICS_V11_0001 (hardware V11, serie 0001). Internamente se registra como CQ-V11-0001, pero el Inventario muestra el código ECUMATICS tal como está impreso. Si el QR está dañado, escribe el código completo impreso (ECUMATICS_V11_0004): si escribes solo la serie (0004) se toma como hardware V1. Un QR de otro módulo se rechaza: en la captura, SF-0002 es una placa Skudo Sigfox.

![Recibir de Caiquén: SF-0002 rechazado por ser Skudo Sigfox, lote Pruebas de campo](../../app/static/documentacion/capturas/caiquen/recibir.jpg)

1. Rechazo: va en Skudo Sigfox
2. Lote
3. Escribir código
4. Iniciar cámara

> **Nota:** Las placas registradas antes con nombre CQ (CQ-V1-0001) se conservan y se siguen consultando por ese nombre, por su serie o por el QR CQ-0001 de entonces.

### Paso 2. Programar

Busca la placa, escribe el firmware y pulsa «Guardar firmware»: pasa de RECIBIDA a PROGRAMADA.

![Programar de Caiquén](../../app/static/documentacion/capturas/caiquen/programar.jpg)

### Paso 3. Consultar

La ficha muestra hardware, firmware, serie, lote, fechas, operador, nota y el código leído; abajo, el historial.

![Ficha de CQ-V1-0009 dada de baja por una placa dañada, con su historial](../../app/static/documentacion/capturas/caiquen/consultar.jpg)

1. Placa o serie
2. Ficha
3. Historial

### Paso 4. Lotes

Agrupa las placas por entrega o prueba (por ejemplo «Pruebas de campo») y muestra su avance.

![Lotes de Caiquén](../../app/static/documentacion/capturas/caiquen/lotes.jpg)

## Costos

Cada placa es una «Tarjeta Caiquén». Su lista de materiales (transceptor CAN, PCB, conector de diagnóstico…) da el costo por QR. Ver la guía Costos y Materiales.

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
| Formato del QR | ECUMATICS_V11_0001 → CQ-V11-0001 (también tolera guion, espacios y minúsculas). Siguen aceptándose los formatos anteriores CQ-0001 y CAIQUEN-0001. Solo la serie (4) → CQ-V1-0004. |
| Inventario | Muestra el QR ECUMATICS leído; las placas dadas de alta a mano o con QR anterior muestran su nombre CQ. Orden: versión de hardware y serie, de menor a mayor. La búsqueda revisa nombre, código QR, serie, firmware y nota. |
| No válidos | QR de Skudo Sigfox, SpeedLocker, Skudo AntiJammer, TPMS o Escáner TQT: se rechazan diciendo a qué módulo van. |
| Estados | RECIBIDA → PROGRAMADA (al guardar firmware) · FALLA · BAJA |
| Exportación | Excel con hojas Placas y Movimientos |
| Tarjetas en Costos/Materiales | Una: Tarjeta Caiquén |

## Problemas frecuentes

**No veo Caiquén en el portal o me manda a /inicio.**

Tu cuenta no tiene asignado el módulo. Pide a un administrador que lo active en «Cuentas y módulos».

**Leí una placa y dice que es de Skudo Sigfox u otro módulo.**

El QR no es de Caiquén. Regístrala en el módulo que indica el mensaje.

**El QR real de mi placa no se reconoce.**

Escribe el código completo impreso (ECUMATICS_V11_0004) o da la placa de alta a mano con su versión y serie, y avisa al equipo.

## Guías relacionadas

- [Skudo Sigfox](skudo-sigfox.md)
- [TPMS](tpms.md)
- [Costos y Materiales](costos-materiales.md)
