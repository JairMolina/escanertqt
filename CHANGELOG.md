# Historial de versiones — Escáner TQT

## 1.4.150 — 2026-12-30 · Tarjetas devueltas: motivo del bloqueo y fecha correcta; botón Reporte Externo

- **Motivo a la vista:** una tarjeta devuelta dice que le falta una prueba TQT aprobada posterior a la devolución. Antes la lista salía vacía y el panel la mostraba como FINALIZADA. Igual con las marcadas «no sirve».
- **Fecha de finalizado:** tras una devolución se toma la primera prueba aprobada después de recibirla, no la de antes de la entrega. Las fechas ya guardadas no cambian.
- **Fechas y entrega:** «Finalizado» se edita solo con la tarjeta FINALIZADA. Antes se aceptaba, se borraba sola y aun así avisaba «Entrega guardada».
- **Reporte Externo:** el botón deja las letras negras sobre fondo oscuro; ahora es ámbar suave con icono, legible en tema claro y oscuro.
- Sin tablas ni columnas nuevas y sin cambios de firmware.

## 1.4.149 — 2026-12-29 · DYMO: el lote de R3 muestra las aprobadas y las que ya se imprimieron

- En «Imprimir lote R3 en DYMO…» cada R3 lleva la insignia **Aprobada** y, si ya salió su etiqueta, **Impresa** con la fecha (al pasar el cursor: quién y cuántas veces).
- Filtros con conteo: Todas, Aprobadas, Aprobadas pendientes y Ya impresas. Botón «Solo aprobadas sin imprimir».
- La ventana abre con solo las aprobadas sin imprimir marcadas; antes venían todas. Las impresas se pueden volver a marcar.
- Toda etiqueta R3 impresa queda registrada (lote, rango o escaneo). También cuentan las que ya había impreso la DYMO compartida.
- Tabla nueva `dymo_r3_impresas`, con regla en la herramienta de fusión. Sin cambios de firmware.

## 1.4.148 — 2026-12-22 · Bluetooth: una grabación pendiente ya no bloquea las demás placas

- **Pendientes por placa:** una actualización por Bluetooth sin comprobar bloquea solo su placa. Antes una sola (R1 0103) dejaba gris el botón de todas en esa pestaña. Un pendiente guardado con el formato anterior se sigue leyendo.
- **Motivo del botón gris:** la sección ESP32 dice por qué no se puede actualizar (navegador sin Bluetooth, STM32 pendiente, firmware sin OTA).
- **Instalación por serial sin terminar:** la clave de la R1 se guarda antes de grabar, así que ya no basta para darla por lista. Hace falta una instalación, un alta o una OTA confirmada. Mientras tanto aparece «Confirmar ESP32 por Bluetooth», que comprueba la placa y completa el registro.
- **Pruebas y grabación a la vez:** no se puede iniciar una prueba ni una campaña si la R1 o la R2 de esa tarjeta se está grabando por Bluetooth. Una campaña ya creada espera, también los 45 s en que la web puede corregir el nombre de la R1. Una grabación sin resultado deja de bloquear a los 10 minutos.
- Sin tablas ni columnas nuevas y sin cambios de firmware.

## 1.4.147 — 2026-12-21 · R1: el nombre se corrige solo, sin botón

- Se quita el botón «Corregir nombre Bluetooth» de la 1.4.146. La corrección automática al grabar el STM32 por Bluetooth se conserva igual.
- Una R1 que ya está en 5.0 y sigue como `0000` se corrige al volver a pulsar «Actualizar STM32 por Bluetooth» o con una prueba automática de un ciclo.

## 1.4.146 — 2026-12-21 · R1: ya no queda como 0000 después de programarla por Bluetooth

- La base genérica guarda `TQT_R1_V30_0000` en la EEPROM y la grabación del STM32 lo conservaba: la web mostraba el número del inventario y la placa se anunciaba como `0000`. Antes no pasaba porque el primer arranque ya tenía la identidad real.
- Al terminar «Actualizar STM32 por Bluetooth», la web lee el nombre que **anuncia la placa**. Si es el genérico, envía `RST4` (valores de fábrica), espera el reinicio y lo vuelve a leer, hasta 3 veces. Etapa nueva «Nombre Bluetooth»; si no queda bien, lo avisa en vez de darlo por bueno.
- Botón **Corregir nombre Bluetooth** para las R1 ya programadas: no graba firmware.
- Un nombre distinto del genérico no se cambia solo, para no borrar ajustes; se avisa. Sin cambios en la base de datos ni en el firmware.

## 1.4.145 — 2026-12-21 · Pruebas automáticas con R1 en firmware 5.0

- El agente de pruebas no reconocía la trama `S38` del firmware 5.0 como respuesta a su consulta de estado. Tras el primer movimiento se detenía con «Sigue pendiente S29 posterior a $SMSG=Status» y todas las pruebas siguientes fallaban igual. Afectaba a cualquier R1 en 5.0, también en producción (0083, 11 y 14 de diciembre).
- Una trama `S38` incompleta se descarta y no cuenta como evidencia.
- El agente de la Raspberry se actualiza solo. Sin cambios en la base de datos.

## 1.4.144 — 2026-12-18 · SpeedLocker: salida a almacén y QR en las etiquetas

- Estados nuevos **Finalizada** (programada y soldada) y **Entregada** (en almacén). Van en orden: Programada → Finalizada → Entregada; si falta un paso, la aplicación dice cuál. Se puede regresar una placa para corregir un error.
- Pestaña **Salida**: se elige «Finalizar» o «Entregar a almacén» y cada placa escaneada queda marcada. También hay un botón en la ficha de Consultar y en los cambios en masa de Inventario.
- Las fechas de finalizada y entregada se ven en la ficha y en el Excel; los conteos, en Dashboard y Lotes; cada paso, en Movimientos.
- La etiqueta DYMO lleva un **QR** que abre la ficha de la placa, con el firmware que trae en ese momento. Ese QR también sirve para leer la placa en Recibir, Programar, Salida y Consultar.
- En el celular, «Salida» ocupa el lugar de «Inventario» en la barra; Inventario está en «Más».

## 1.4.143 — 2026-12-18 · SpeedLocker: etiquetas DYMO

- Nueva sección **Etiquetas DYMO** en SpeedLocker (`/speedlocker#etiquetas`). Cada etiqueta de 57 × 32 mm lleva solo «SpeedLocker» y su número de 4 dígitos, sin QR.
- Los números se agregan uno por uno (número, código o escáner del celular), por rango «Desde – Hasta» o por lote completo, hasta 100 por tanda. No hace falta que la placa esté registrada.
- Imprime en la DYMO compartida (con avance y aviso de las que no salieron), en DYMO Connect o desde el navegador, de 1 a 20 copias.
- La cuenta de consulta ve la sección y la vista previa, sin imprimir. Sin cambios en la base de datos ni en la Raspberry.
- DYMO compartida: en una tanda larga, las etiquetas que esperan turno ya no se cancelan a los 10 minutos mientras la impresora siga avanzando.

## 1.4.142 — 2026-12-18 · DYMO compartida: salen todas las copias

- Al pedir varias copias en la DYMO compartida solo salía una: la Raspberry imprime una etiqueta por trabajo y no atiende el número de copias. Ahora el servidor le entrega cada copia como un trabajo propio. Aplica a todas las etiquetas (libres, tarjetas, R3, cable, AntiJammer y Caiquén); no hay que tocar la Raspberry.
- La pantalla sigue viendo un solo envío: «impresa» hasta que salen todas, con avance en Etiquetas libres. Si una copia falla o no se confirma, las que faltan se cancelan y se indica cuántas se confirmaron.
- Columna nueva `dymo_trabajos.grupo`, que se agrega sola conservando la cola.

## 1.4.141 — 2026-12-18 · Impresora: etiquetas libres

- Nueva pestaña **Etiquetas libres** en Impresora (`/impresora/etiquetas`), en cinco pasos: medida, contenido, editar y colocar, guardar, imprimir.
- **Medida**: 57 × 32 mm (rollo de la oficina), vertical 32 × 57, 89 × 28 (rollo 30252) u otra, de 15 a 105 mm de ancho y de 10 a 105 mm de alto.
- **Contenido**: textos, QR, líneas y marcos. Se mueven con ratón, dedo o flechas, se cambian de tamaño por las esquinas o escribiendo los milímetros; giro, alineación, letra automática o fija, deshacer y rehacer. Avisa si un texto no cabe, si algo queda cerca del borde o si un QR es demasiado pequeño.
- **Guardar**: diseños compartidos, con contador de impresiones; el borrador se recuerda en cada dispositivo.
- **Imprimir**: DYMO compartida (a tamaño real, centrada o girada en el rollo de 57 × 32; si no cabe se explica), DYMO por USB con DYMO Connect o el diálogo del navegador.
- La cuenta de consulta puede ver las etiquetas guardadas, sin editar ni imprimir.
- Tabla nueva `etiquetas_libres`, que se crea sola. El agente de la Raspberry no cambia. Celular: el título «Impresora» ya no queda tapado por el estado.
- El agente de la estación Windows sube a 1.4.141 solo en su número de versión, para ir junto con la web.

## 1.4.140 — 2026-12-15 · R1: estado coherente de STM32 y ESP32

- El panel reconoce la OTA verificada del STM32 posterior a una grabación J-Link. Antes podía mostrar el firmware J-Link antiguo mientras la lista ya usaba la versión registrada por OTA.
- Lista y detalle comparten el cálculo de vigencia: «Falta ESP32», «Falta STM32» o «Actualizada · STM32 y ESP32 al día». Una versión ESP32 desconocida o un intento posterior sin confirmar no da un falso verde. Se conservan las excepciones de las tarjetas finalizadas.
- Versiones instaladas/vigentes de ambos micros visibles por separado. La Flash J-Link anterior se conserva como historial, sin presentarla como lectura actual.
- Las nuevas confirmaciones OTA guardan su fecha real; las anteriores se reconocen con la fecha del trabajo, sin migrar ni reescribir registros. Programación conserva los mismos agentes, firmware y protocolos.
- Pruebas aisladas de J-Link→OTA, orden temporal, fallos posteriores y rechazo de evidencias incompatibles; Playwright escritorio/móvil con casos de ambos micros y regresión R3. Botones de Programación ajustan el texto a pantallas estrechas.

## 1.4.139 — 2026-12-15 · Caiquén: secciones desplegables y páginas cortas

- Las secciones largas se pliegan con su título, que muestra un resumen (lote, firmware, totales). Lo que cada quien abre o cierra se recuerda en su dispositivo (`caiquen_plegar.js/.css`).
- **Cámara**: apagada ocupa una franja baja en todo el módulo; al iniciarla toma su tamaño.
- **Recibir ECUMATICS**: se pliegan «Lote y opciones avanzadas» y «Lecturas de esta sesión».
- **Recibir Caiquén 212**: se pliega «Lote y firmware»; «Revisar» queda fijo abajo; al revisar, las series se pliegan y se ve el resultado. En el celular cada serie ocupa un renglón.
- **Vistas previas** (212 y «Pegar lista»): el detalle va plegado y se abre solo si hay problemas o son 5 filas o menos.
- **Emparejar**: se pliegan la lista de ECUMATICS, «Firmware y opciones», los 212 sin tarjeta y las parejas; en pantallas anchas los dos pasos van lado a lado. Si un aviso se refiere a una opción plegada, se abre sola.
- **Dashboard, Consultar y Movimientos**: paneles e historial plegables; los movimientos se agrupan por día (con filtros se abren todos). Inicio más compacto en el celular.
- Sin cambios de API, base de datos ni firmware.

## 1.4.138 — 2026-12-15 · Caiquén: menú «Flujo» sin amontonarse

- Menú lateral (escritorio): cada paso lleva un solo marcador, su número, unido por una línea con el siguiente; antes mostraba icono + número + texto + contador en 216 px y los nombres se partían en dos renglones. Riel de 248 px y texto en un renglón.
- El contador de pendientes es una etiqueta rectangular tenue, para no confundirse con el número del paso.
- Inicio: las 5 tarjetas llenan la rejilla (3 + 2, o 2 + 2 + 1) y el glosario ocupa el mismo ancho. La barra inferior del celular no cambia.

## v1.4.137 — 2026-12-14

- Alta Bluetooth de la base genérica R1: la API admite la versión 5.0. Antes rechazaba la solicitud con `String should match pattern '^4\.0$'` antes de preparar el ticket.
- La entrada valida el formato de versión; el servicio conserva la comprobación exacta de versión, hash aprobado, HW, MAC y arranque. La base de R2 sigue requiriendo 4.0.
- Pruebas HTTP de preparación y confirmación del alta R1, versiones y hashes no aprobados, formato inválido y compatibilidad con el alta R2 4.0.
- Instrucciones de la base R1: el nombre anunciado por BLE puede conservar el anterior por la configuración del STM32; el perfil genérico verificado por la web es independiente. Sin cambios en imágenes ni scripts de grabación.

## 1.4.136 — 2026-12-14 · Caiquén: flujo guiado y auditoría

Auditoría completa del módulo Caiquén con varios agentes (backend, frontend/UX, QA en navegador, pruebas, revisión escéptica) y rediseño para que siga el proceso real: 1 Programar ECUMATICS → 2 Recibir ECUMATICS (QR) → 3 Recibir Caiquén 212 → 4 Emparejar → 5 Etiquetas, inventario y Excel.
- **Inicio**: nueva vista por defecto con los 5 pasos numerados, contador de pendientes por paso y glosario (ECUMATICS = tarjeta, Caiquén 212 = dispositivo, pareja = ambos). Menú ordenado por flujo (Flujo / Consulta) con contadores en Programar y Emparejar; móvil: Inicio · Recibir · Emparejar · Inventario · Más. Costos vuelve al menú.
- **Recibir separado**: «Recibir ECUMATICS» (escanear una a una / pegar lista) y «Recibir Caiquén 212» (por cantidad / pegar lista). Se quitó el doble selector y el alta 212+tarjeta duplicada (vive solo en Emparejar). Versión de series en «Opciones avanzadas».
- **Series asignadas por TQT con prefijo X** (X00001…), decisión del usuario para no chocar con las de fábrica de 5 dígitos (revierte el cambio a 00001… del mismo día). Las internas 0000N ya emitidas siguen válidas; el contador continúa después de ellas. `GET /api/caiquen/212/siguiente-serie`. La vista previa de los lotes muestra la serie real de cada fila y un resumen («2 traen serie · 3 recibirán X00001–X00003») antes de confirmar.
- **Emparejar guiado**: paso 1 ECUMATICS (escanear/escribir o lista con búsqueda), paso 2 Caiquén 212 (serie tecleada con teclado numérico, «No trae serie» o lista de 212 sin tarjeta con botón por fila). Casilla «Registrar la ECUMATICS si no existe» (`alta_tarjeta` en `POST /parejas`), aviso si la tarjeta no está programada (BAJA se rechaza), mensaje persistente y pareja nueva resaltada.
- **Arreglos de datos**: deshacer una pareja devuelve el Caiquén 212 a «sin tarjeta» con su serie, FW, origen y lote (antes se perdía); emparejar un 212 sin tarjeta hereda su FW y lote; «series agotadas» ya no salta en lotes sin series asignadas; «-» sobre una tarjeta ya emparejada es SIN_CAMBIO; las ECUMATICS en BAJA no cuentan como «sin pareja»; nueva columna `caiquen_parejas.lote`.
- **API**: errores de validación 422 uniformes (antes 400 en `POST /parejas`); topes de lote a 1000; `/resumen` con `parejas_sin_imprimir`, `sin_firmware`, `sin_pareja`, `sueltos_212`; filtro de Movimientos sin distinguir mayúsculas; mensajes con «ECUMATICS» en vez de «placa».
- **Excel**: hoja nueva «Parejas» (ECUMATICS, serie 212, origen, FW, lote, creada, impresa).
- **Accesibilidad**: labels visibles, objetivos de 44 px, `aria-live`, foco al cambiar de paso, filas como tarjetas a 375 px.
- Guía y manual reescritos con los 5 pasos. Pruebas nuevas: `tests/test_caiquen_flujo_1_4_136.py`.

## Caiquén · Recibir por lotes — 2026-12-14 (web; la versión de la app sigue en 1.4.135)

Sin cambio de `APP_VERSION` ni de `AGENT_VERSION`: no obliga a las estaciones Windows a actualizarse.
- **Caiquén 212 sin tarjeta (rango)**: en Recibir → Caiquén 212 → «Rango de lote» se indica cuántos llegaron y la serie de los que la traen; los que no traen reciben la siguiente serie libre (00001…09999, en orden). Quedan en «Caiquén 212 sin tarjeta» (Emparejar) hasta emparejarse con su tarjeta. Nueva tabla `caiquen_212_sueltos` (se crea sola al primer uso). Las series internas pasan de X##### a 5 dígitos; las X ya emitidas siguen siendo válidas.
- **Inventario**: columna «Caiquén 212» con la serie y el FW de cada tarjeta emparejada (o «Sin 212»).
- **Inventario · Caiquén 212**: conmutador «Tarjetas ECUMATICS / Caiquén 212». La vista de Caiquén 212 lista los emparejados (con su tarjeta) y los que están sin tarjeta (con «Emparejar»), con filtro «Con tarjeta / Sin tarjeta». Nuevo endpoint `GET /api/caiquen/212/inventario`.
- **Dashboard**: dos tarjetas nuevas, «Caiquén 212» (total) y «212 sin tarjeta»; `GET /api/caiquen/resumen` devuelve `c212`.
- **Recibir por lotes**: «Tarjetas ECUMATICS / Caiquén 212» × «Una por una / Pegar lote». Vista previa por línea (válida, repetida, conflicto, inválida) y confirmación en una sola operación. Máximo 500 tarjetas o 200 parejas por lote.
- **Versión de series sueltas**: selector visible (por defecto V11). Antes una serie sola como «0004» se registraba como V1 sin avisar; ahora la versión se elige en pantalla y el servidor la acepta con `version`.
- **Caiquén 212 sin serie**: serie interna `X00001`, `X00002`…, monotónica (no se reutiliza aunque se deshaga la pareja), con `serie_origen = interna` y su etiqueta DYMO. Si la DYMO no está lista, las etiquetas quedan en «pendientes».
- **ECUMATICS en todo el módulo**: consultar, programar, emparejar, Excel y Movimientos muestran `ECUMATICS_Vxx_nnnn`; `CQ-…` queda solo como nombre interno de base de datos y en formatos de QR aceptados.
- Nuevos endpoints: `POST /api/caiquen/pcb/lote`, `POST /api/caiquen/parejas/lote`, `POST /api/caiquen/parejas/imprimir`. Campos opcionales nuevos: `version` (escanear, por-codigo) y `sin_serie` (parejas).
- Migración idempotente: columna `caiquen_parejas.serie_origen` (sin reescribir la tabla) e índice `ix_caiquen_eventos_accion`.

## v1.4.135 — 2026-12-09

R1: **base genérica para grabar en serie**, como la de la R2. Se graba la misma imagen en todas las R1 HW 3.0; después la web les asigna sus datos por Bluetooth y las sube a la versión vigente.
- `firmware/r1_base_generica/`:
  - ESP32 5.0 genérico (`TQT-R1-V30-XXXX`, sin clave) y STM32 cargador + 4.9 con identidad de relleno (`TQT_R1_V30_0000`), con su manifiesto SHA-256;
  - `programar_esp32.ps1`: detecta el modo descarga y graba sola;
  - `programar_stm32.cmd`/`.py`: detecta la R1 por J-Link, graba, compara la lectura y reinicia;
  - `LEEME.md` con el procedimiento.
  - Las imágenes se generan con `tools/r1_base_generica.py` a partir de los archivos del catálogo (`esp32_firmware.r1_generic`).
- Web, Programación › TQT R1 › ESP32: «Dar de alta ESP32 genérico por Bluetooth».
  - Reconoce la base genérica por su `app_sha256` y comprueba la MAC si la R1 ya tenía una.
  - Asigna el nombre y una clave propia. Al confirmar el arranque, registra la MAC y el evento `ESP32_PROGRAMADA` (ESP32 R1 FW 5.0).
  - No exige la grabación J-Link previa.
  - Después, «STM32 por Bluetooth» graba la 5.0 con la identidad real.
- `esp32_ota.capability` de la R1 sin clave indica `needs_enrollment`. La base genérica de la R1 no se puede subir al catálogo (`tests/test_r1_base_generica.py`).

## v1.4.134 — 2026-12-08

ESP32 de la R1 por HW: cada binario declara qué HW de la R1 admite y la web elige con el HW de la placa (el del QR, p. ej. V40), no por lote.
- El HW admitido sale del JSON junto al binario en `firmware/esp32_r1` («hw_compat»), igual que los FW multi-HW del STM32: `TQT_R1_ESP_V5_0.json` = «2.0,3.0,4.0» y `ESP32_BLE_SERIAL.json` = «3.0». Se aplica también a las entradas ya guardadas. Un binario sin HW declarado sirve para cualquiera (como antes).
- Programación ESP32 R1 solo ofrece los binarios que admiten el HW de la placa (también al instalar por serial y en la OTA), y el estado «Falta ESP32» de Programación R1 compara contra el vigente de ese HW (`tests/test_r1_esp32_estado.py`).
- Si un HW nuevo necesita otro binario: se agrega con su propio JSON y se quita ese HW del JSON del anterior.
- Programación · ESP32 de la R1: la lista y el detalle muestran el estado del ESP32 como en la R2 («Actualizada», «Desactualizada», «Sin registro» o «Finalizada»), con la versión instalada y la vigente para el HW de la placa.

## v1.4.133 — 2026-12-08

Programación R1: la tarjeta solo sale «Actualizada» cuando el STM32 **y** el ESP32 (Bluetooth/OTA) están en la versión vigente; sin el ESP32 5.x no se puede actualizar por OTA.
- Estados parciales: «Falta ESP32» en morado (STM32 al día, ESP32 pendiente) y «Falta STM32» en azul (ESP32 al día, STM32 pendiente). Si faltan los dos sigue «Desactualizada» (naranja). Las finalizadas no cambian.
- La versión del ESP32 de cada R1 sale de la bitácora (`ESP32_PROGRAMADA` por serial y `ESP32_OTA_VERIFICADA`); la vigente es la más alta del catálogo ESP32 de la R1 (`esp32_firmware.r1_esp32`). `GET /api/pcb` y `GET /api/stm32/estado/{id}` devuelven `esp32_fw` y `esp32_vigente` (`tests/test_r1_esp32_estado.py`).

## v1.4.132 — 2026-12-08

Monitor: al actualizarse solo (eventos en vivo) las tablas ya no regresan arriba. `util.pintarTabla` conserva el desplazamiento de la tabla (vertical y horizontal) y de la página, y el foco ya no la mueve (`preventScroll`). En Tarjetas, el panel de detalle abierto también conserva su desplazamiento. Aplica a Inventario, Inventario TQTR, Tarjetas y Resumen (`tests/test_monitor_scroll.py`).

## v1.4.131 — 2026-12-08

Monitor · **Tarjetas**: el «fw x.y» de la R1 y la R2 sale en naranja con un punto cuando la placa tiene un FW anterior al vigente (al pasar el ratón: «Desactualizada: tiene 4.4, vigente 5.0»).
- Misma regla que Programación: R1 = versión aprobada más alta compatible con su HW (incluye los FW multi-HW); R2 = estado «Desactualizada» de Programación R2. Las tarjetas finalizadas no se marcan.
- Nuevo `GET /api/stm32/fw-desactualizadas` (`app/services/fw_vigencia.py`); si falla, la tabla se muestra igual sin marcas (`tests/test_fw_desactualizadas_monitor.py`).

## v1.4.130 — 2026-12-08

Programación R1 (STM32): la lista y el detalle vuelven a marcar «Desactualizada» a las tarjetas en proceso con un FW anterior al aprobado vigente.
- Causa: los FW multi-HW (4.9 y 5.0 S38) guardan su HW como lista («2.0,3.0,4.0») y la vista comparaba el texto completo contra el HW de la placa, así que nunca contaban; una R1 HW 3.0 con 4.4 (p. ej. la 0127) salía «Actualizada».
- Ahora cuenta si el HW de la placa está en la lista (`hwMatch` en `stm32_programacion.js`), igual que el servidor (`stm32_firmware.hw_match`). Las tarjetas finalizadas siguen sin aviso (`tests/test_fw_multihw_estado.py`).

## v1.4.129 — 2026-12-08

Caiquén · **Emparejar**: firmware del Caiquén 212.
- Campo opcional «Firmware del Caiquén 212» al emparejar (hasta 40 caracteres: letras, números, punto, guion o +).
- En la lista de parejas se ve «FW …» y el botón **FW** lo pone, cambia o quita (`PUT /api/caiquen/parejas/{id}/fw`). El buscador también encuentra por FW.
- **Consultar** muestra en la ficha de la tarjeta ECUMATICS el Caiquén 212 emparejado y su FW (`GET /api/caiquen/pcb/{id}/pareja`).
- Cada cambio de FW queda en el historial (evento `fw_caiquen`). Columna `fw` nueva en `caiquen_parejas` (se añade sola).

Caiquén · **siempre ECUMATICS, nunca CQ**: el nombre interno `CQ-V11-0004` ya no se muestra en ninguna vista, aviso, historial, movimiento ni Excel; se ve `ECUMATICS_V11_0004` (QR leído o derivado para altas manuales; `caiquen.ecumatics()` y `CQ.ecumatics()`). La búsqueda sigue aceptando CQ, ECUMATICS o la serie; la BD no cambia.
- Excel de Caiquén: primera columna «Tarjeta ECUMATICS» y nuevas «Caiquén 212 (serie)» y «FW Caiquén 212»; Movimientos con ECUMATICS; un texto que empieza con «=» se guarda como texto, no como fórmula (`tests/test_caiquen_ecumatics.py`).

Roles · **el consultor descarga los Excel de todos los módulos** (revisado con `tests/test_consultor_descargas.py`: Escáner TQT, reporte de Tarjetas, Inventario TQTR, Impresora, TPMS, AntiJammer, SpeedLocker, Sigfox, Caiquén y Costos de cada uno).
- Consola: el consultor ya entra a **Inventario TQTR** (solo lectura) para descargar su Excel; los botones de Configuración se le ocultan.
- Costos de Caiquén: la descarga fallaba con cualquier rol por la «é» del nombre del archivo; ahora la cabecera lleva nombre ASCII + `filename*` UTF-8.

Administración · **«Descargar copia de la base (.db)» con barra de progreso y tiempo restante** (`static/js/descarga_bd.js`, en /admin y en el centro de administración del portal).
- Preparación: `GET /api/admin/respaldo/preparar/{id}` devuelve `fase`, `pct`, `faltan_s` y `bytes`. La verificación de integridad no informa avance: se estima como 0.8 × lo que tardó la copia.
- Descarga: en Chrome/Edge se elige dónde guardar al hacer clic y el archivo se escribe a disco por partes, con MB, velocidad y tiempo restante. En otros navegadores la descarga la muestra el propio navegador.
- Validación multiagente (Haiku backend, Sonnet frontend y seguridad, Opus visual): copia en un solo paso (por bloques se reiniciaba con escrituras concurrentes; el avance se mide por el tamaño del destino); columna `fw` migrada por ruta de BD; FW en su propia fila en móvil; sin `.db` vacío si falla; hora de las parejas en hora local; el consultor no ve Configuración ni «Editar» de Costos/Stock en Inventario TQTR.

## v1.4.128 — 2026-12-08

Programación R1 · se retira la semilla **5.0 S30** (`seed-R1-multihw-fw50`): la 5.0 vigente es la S38 aprobada desde la web. Al arrancar se borra si sigue en beta (queda el evento `STM32_FIRMWARE_RETIRADO`); un firmware aprobado nunca se quita solo. El HEX S30 pasa a `tests/fixtures` como dato de prueba. El agente sube a 1.4.128 junto con la web (sin cambios de funcionamiento).

## v1.4.127 — 2026-12-08

R1 FW 5.0 · **trama S38** con diagnóstico remoto y CRC, en la web, el servidor y el agente (1.4.127):
- Campos nuevos después de AMP: **AMPMAX** (límite activo del paro), **DIR**, **CAUSA** (cómo terminó el movimiento), **MS**, **MSPICO**, **MSREF** (tiempo de referencia aprendido) y **SAL** (cambios de sensores); al final **CRC** (CRC-16/CCITT-FALSE).
- Una S38 con CRC incorrecto se descarta y no cuenta como evidencia. S29 y S30 se siguen aceptando.

Pruebas TQT · el panel «Sensores y estados S29/S30/S38» muestra los 38 campos, con etiquetas para DIR y CAUSA. Al terminar la prueba de banco, si la tarjeta manda S38, se envía `MSREF:0` para que aprenda la referencia en el vehículo.

Comandos · FW 5.0 agrega `$SMSG=AMP:n` (4.0 A + n, de 0.0 a 6.0), `AMP:?`, `MSREF:0` y `MSREF:?`. Error 24: valor fuera de rango (AMP o MSREF).

Caché · `validacion_web.js`, `sec_validacion.js` y `comandos_core.js` llevan `?v=14127`; el contrato de sensores, `?v=1427`.

## v1.4.126 — 2026-12-07

Programación · **TQT R1 en dos partes**: pestañas «STM32 · cable o Bluetooth» y «ESP32 · cable o Bluetooth». La R1 elegida se conserva al cambiar de pestaña.
- **STM32:** «Por cable (J-Link)» o «Por Bluetooth». La actualización por Bluetooth pasó aquí desde la sección del ESP32 (`r1_stm_ble.js`). Solo ofrece la línea 5.x; la 4.9 es la base que se graba por J-Link.
- **ESP32:** «ESP32 por cable (USB)» y «ESP32 por Bluetooth», sin opciones del STM32.
- **Etapas visibles** de las actualizaciones por Bluetooth (`ota_pasos.js`):
  - STM32: conectar, preparar, enviar al ESP32, programando, comprobando y guardado.
  - ESP32: conectar, preparar, enviando, actualizando (reinicio), comprobando y guardado.

Pruebas TQT · el panel «Sensores y estados S29/S30» muestra los **30 campos**, con **AMP** (corriente del motor) después de MOV. Si la tarjeta o el agente todavía no lo mandan, AMP aparece como «—».

Comandos · **FW 5.0** es la versión de referencia: mismos comandos que 4.4, con R1 HW 2.0, 3.0 y 4.0. Las notas explican AMP (trama S30) y el regreso al origen por sobrecorriente. La comparación inicial es 4.4 → 5.0. La 4.9 no se lista.

Caché · los scripts que cambiaron en la 1.4.123 (`esp32_ota.js`, `validacion_web.js`, `sec_validacion.js`) ahora llevan `?v=14126`, para que el navegador no use la versión anterior.

## v1.4.125 — 2026-12-07

Caiquén · Emparejar muestra las tarjetas con el nombre de su QR (`ECUMATICS_V11_0001`) en la lista «sin pareja»,
la tarjeta elegida, la tabla de parejas, la vista previa, los avisos y el modal de deshacer (antes salía el nombre
interno `CQ-V11-0001`). La etiqueta DYMO ya usaba el nombre ECUMATICS.

## v1.4.124 — 2026-12-07

Caiquén · sección «Emparejar» (grupo Operación): junta una tarjeta ECUMATICS con un dispositivo Caiquén 212
(B-Electronics) del que se teclea a mano su número de serie de 5 dígitos. Cada tarjeta y cada serie solo pueden
estar en una pareja (409 si se repiten); se puede deshacer. Al emparejar se imprime en la DYMO compartida una
etiqueta con QR («CAIQUEN 212 SN 12345» + «ECUMATICS_V11_0001») y el texto; si la DYMO no está en línea la pareja
se guarda igual y se avisa. Vista previa, reimpresión y lista con buscador. Tabla `caiquen_parejas`; API
`/api/caiquen/parejas` (GET/POST/DELETE, `etiqueta.svg`, `imprimir`) y `/api/caiquen/etiquetas/estado`;
tipo de etiqueta «caiquen» en la cola de la DYMO compartida. Consultor solo ve.

## v1.4.123 — 2026-12-07

Programación · **OTA de la R1 por Web Bluetooth** (detalle en `docs/R1_MULTIHW.md`):
- **STM32:** «Actualizar STM32 por Bluetooth».
  - La web arma la imagen `.tqtstm` con el firmware del catálogo y la identidad de la placa, la firma con la clave de la unidad y la manda cifrada.
  - El ESP32 graba el STM32 por el cargador V1.1.
  - El resultado solo se guarda cuando la R1 confirma la versión nueva.
- **ESP32 5.x:** instalación por serial con la plantilla `base-R1-v50`, que asigna la clave OTA de la placa. Después las versiones siguientes van por Bluetooth.
- Nueva beta **R1 5.0** (`seed-R1-multihw-fw50`, HW 2.0/3.0/4.0), que solo se instala por OTA.
  - Con paro por sobrecorriente, el motor **regresa al estado de origen**.
  - Campo nuevo **AMP**: corriente del motor.

Trama de estado **S30**: la R1 5.0 agrega `AMP` después de `MOV`.
- Validación, sensores y el agente de la estación aceptan S29 y S30.
- **Hay que volver a descargar el agente.**
- Las plataformas externas que lean la trama por posición deben considerar el campo nuevo.

## v1.4.122 — 2026-12-07

Pruebas TQT · «Reporte Externo» (botón amarillo junto a «Cerrar reporte»): el reporte de la tarjeta en lenguaje
sencillo para cualquier persona: resultado, qué se revisó (abrir/cerrar el perno por cable, por Bluetooth desde la
R1 y desde la R2), motivo de una falla y observaciones, sin comandos, tramas, MAC ni LOG. Módulo
`static/js/tqt_reporte_externo.js`. Al imprimir/guardar PDF (técnico y externo) el archivo se llama
«Reporte · TQT_Rx_Vxx_xxxx» según la tarjeta.

Administración · «Descargar copia de la base (.db)» funciona al primer clic: con una base de 200+ MB la copia y su
verificación tardaban más que el límite de Cloudflare (~100 s) y la primera petición fallaba. Ahora la copia se
prepara en segundo plano (`POST /api/admin/respaldo/preparar`, estado en `GET …/preparar/{id}`), el botón muestra
«Preparando copia… N s» y el navegador la baja directo con un enlace de un solo uso (`GET …/archivo/{id}`, caduca
en 15 min) sin cargar la base en la memoria de la página.

## v1.4.121 — 2026-12-04

Programación · R1 STM32, **línea multi-HW** (detalle en `docs/R1_MULTIHW.md`):
- El firmware declara la lista de HW compatibles (perfil TQTFWM3: `2.0,3.0,4.0`). La identidad guarda el HW real de la placa y debe estar en la lista. Un HW con otros pines abrirá la línea 6.0.
- Nueva base **R1 4.9** (`seed-R1-multihw-fw49`, en beta) para HW 2.0, 3.0 y 4.0. La primera grabación por J-Link lleva cargador V1.1 + aplicación + registro + identidad; desde ahí, la tarjeta se actualiza por OTA (5.0).
- El cargador V1.1 rechaza, antes de borrar, una imagen que no declara el HW de la tarjeta.
- Los firmware 4.x (TQTFWM2, un solo HW) siguen igual.
- Estaciones: hay que volver a descargar el agente para grabar la 4.9. Un agente anterior la rechaza sin grabar.

Programación · tarjetas **finalizadas**: ya no se marcan «Desactualizada» aunque exista una versión más nueva. Están selladas y su primera carga fue por J-Link, así que el aviso parecía una falla. Ahora muestran «Finalizada»: en R1, R2 y R3, en la lista y en el detalle, y en R2 sin la versión «vigente». Las tarjetas en proceso, y las devueltas, sí siguen mostrando el aviso.

## v1.4.120 — 2026-12-04

Caiquén · el escáner reconoce el QR real `ECUMATICS_V11_0001` y lo registra como `CQ-V11-0001`. El mismo formato se reconoce desde los otros módulos para evitar clasificarlo como una placa ajena.

## v1.4.119 — 2026-12-04

Pruebas automáticas · sin 500 «database is locked» mientras corre una prueba.
- La lectura de una ejecución (`GET /api/validacion/tqt/runs/{id}` y `/events`, que la página consulta durante la prueba) hacía un `UPDATE` dentro de una transacción diferida, después de un `SELECT`. Si el agente escribía un evento entre los dos, SQLite fallaba al instante, sin esperar `busy_timeout`, y la página mostraba 500 aunque la prueba siguiera bien.
- Ahora la lectura solo lee. La marca de «interrumpida» (sin latido 45 s web / 120 s agente) se hace aparte, con `BEGIN IMMEDIATE` y solo cuando hace falta; si no hay candado se reintenta en la siguiente consulta.
- Los 502 los da Cloudflare cuando el servidor se reinicia (despliegues); no vienen de la app.

## v1.4.118 — 2026-12-04

Programación · tarjetas **HW 2.0** devueltas: el firmware actual ya se puede instalar en HW 2.0 (detalle en `docs/HW20_DEVOLUCIONES.md`).
- La web elige el firmware por el HW de la placa (`pcb.version` del QR: V20, V30 y después V40). Los catálogos nunca mezclan HW.
- R2 HW 2.0: nuevas imágenes `base-R2-hw20-v40-generic` (base genérica 4.0, alta por BLE) y `base-R2-hw20-v42` (4.2 por OTA). Variante del FW 4.2 sin LED, porque el LED de la 2.0 está en IO35, que es solo entrada, y con IO27 (relevador K1) junto con R_C, como el FW original de la 2.0.
- La base genérica ya no está fija en el código: `capability` devuelve `generic_base_id` según el HW. Si no hay base para ese HW, la página avisa y no instala nada.
- STM32 HW 2.0 en **beta**: R1 4.4 (`seed-R1-hw20-fw44`; mismo código, identidad HW 2.0) y R3 1.1 (`seed-R3-hw20-fw11`). Se eligen a mano y se aprueban después de la prueba física.
- Comandos R1: HW 2.0 aparece como hardware conocido, con los mismos comandos que el 3.0.

## v1.4.117 — 2026-12-02

Inventario TQTR · Dashboard: el «Por qué» ya no se despliega dentro de la casilla; cada casilla se abre con clic (o Enter/Espacio) en un modal.
- PCBA posibles, TQT R1 + R2 + R3, Quintalock y Translock: ficha del material que limita (disponible, uso por tarjeta, alcanza para, cuánto falta para una más, proveedor, categoría, entradas, consumida, stock mínimo) y tabla con todos los materiales del grupo; botón «Ir a Solicitud de material».
- El resto de las casillas muestra en el modal el desglose de la 1.4.116.

## v1.4.116 — 2026-12-02

Inventario TQTR · Dashboard: cada casilla trae «Por qué» con sus elementos relacionados.
- PCBA posibles R1/R2/R3: qué material limita y la cuenta de cada componente (disponible ÷ cantidad por tarjeta). Aclara que son tarjetas que alcanzan a armarse con el material que queda, no tarjetas ya armadas.
- TQT R1 + R2 + R3, Quintalock, Translock, Armados que alcanzan: qué grupo o pieza manda y cómo se combinan.
- Registros, Suman existencia, Salidas, Componentes, En alerta: desglose por tipo de movimiento, por grupo y la lista de alertas.
- Costos: costo por armado por grupo, los materiales que más valen en existencia, producido por gabinete.
- Consumo: FINALIZADAS = con consumo por tarjeta + las de línea base (descontadas con salidas antes de consumo_desde) + otras; fórmulas de costo estándar, real y merma.

## v1.4.115 — 2026-12-02

Auditoría de Inventario TQTR con 4 agentes (lógica de stock, API/validación, frontend, QA visual escritorio+móvil):
- **Consumo perdido:** una tarjeta con línea base (las migradas en 1.4.6) que dejaba de estar FINALIZADA (quitar prueba, desemparejar, no sirve) perdía su consumo para siempre: al volver a FINALIZADA la base impedía descontarla. Ahora al revertir también se quita su base (como en la migración de 1.4.112).
- **Números no finitos:** «inf»/«nan» en cantidades, cantidad real de una tarjeta, costos o factores de conversión se guardaban y dejaban el inventario sin poder leerse (error en cada consulta). Se rechazan con un mensaje claro.
- Fechas como «2026-12-01abc» ya no se aceptan; no se quita un valor de categoría/condición/unidad en uso (antes solo movimiento); no se da de baja un componente con pedido en camino; recibir un pedido con dos clics simultáneos ya no crea dos entradas; el .xlsx exportado nunca guarda textos como fórmulas.
- Interfaz: el consultor ya no ve botones de escritura en Inventario TQTR; los botones de guardar se desactivan mientras guardan; editar un movimiento con un tipo que ya no está en el catálogo no lo cambia en silencio; una respuesta vieja de filtros ya no pisa a la nueva; «1 disuelta» en singular; sin desborde de 1 px en Configuración móvil.

## v1.4.114 — 2026-12-02

- **Devolución de almacén por revisión:** al escanear o consultar una TQT FINALIZADA y ENTREGADA aparece «Devolución por revisión» (Consultar, ficha rápida del escáner y Consultar móvil; motivo obligatorio y fecha). La tarjeta queda **DEVUELTA · EN REVISIÓN** (badge ámbar, filtro «Devueltas», segmento en el Dashboard), deja de ser FINALIZADA, su entrega anterior pasa al historial (`tqt_devoluciones`) y se limpia `fecha_real`; conserva su consumo de Inventario TQTR. Se cierra sola con una **prueba TQT aprobada posterior** (vuelve a FINALIZADA y se registra la nueva entrega). «Cancelar devolución» si se registró por error. API: `POST/DELETE /api/tarjetas/{id}/devolucion`, `GET /api/tarjetas/{id}/devoluciones`; evento `TARJETA_DEVUELTA`.
- **Desemparejar tarjetas con pruebas TQT:** daba «FOREIGN KEY constraint failed» (500), p. ej. la 0033. `tqt_test_runs`, `tqt_resistencia` y `tqt_prueba_confirmada` se reconstruyen una vez (`db._fk_tarjeta_sin_bloqueo`) para que la referencia a la tarjeta quede en NULL (historial conservado). Con una prueba o campaña en curso responde 409.
- Estatus de Consultar muestra «NO SIRVE» y «DEVUELTA»; «no sirve» solo cuenta mientras la placa culpable siga en la tarjeta; la migración de la 0033 exige la placa `TQT-R2-V30-0033`; con el panel abierto los badges de Estado se apilan en vez de cortarse.

## v1.4.113 — 2026-12-02

- **FINALIZADA a mano (primeras tarjetas):** tabla `tqt_finalizada_manual`. Migración única `finalizadas_manuales_v1_4_113` (solo si número y gabinete coinciden): Quintalock 0032, 0026, 0025, 0024, 0027, 0036, 0031, 0023 y Translock 0011, 0012, 0013, 0014, 0015, 0016, 0017, 0020, 0021, 0022, 0034, 0037. Son las primeras tarjetas de la plataforma (entregadas antes de Pruebas automáticas y de los estados nuevos): **conservan su estado anterior** (p. ej. «Completa · programada · Skytec») y a su lado se muestran **FINALIZADA** y **ENTREGADA** (tienen fecha de entrega). Conservan su `fecha_finalizado` (si no tienen, la de entrega).
- **Tarjeta «No sirve»:** la tarjeta completa se marca por la placa que falló (`PUT /api/tarjetas/{id}/no-sirve {ranura, motivo}`, `ranura` vacía quita la marca; botón «No sirve…» en el panel de la tarjeta; badge rojo «NO SIRVE · R2»). Nunca es FINALIZADA. Al desemparejarla, solo esa placa queda en **FALLA** (evento PCB_FALLA) y las demás vuelven sueltas (DISPONIBLE); cambiar esa placa en la ranura también la deja en FALLA y quita la marca. Migración única `no_sirve_v1_4_113`: tarjeta 0033 por su R2 (TQT-R2-V30-0033).
- **Secciones relacionadas:** Dashboard con «No sirve» en Estado de las tarjetas (y en «necesitan atención») y FINALIZADAS incluye las confirmadas a mano; Tarjetas con filtro «No sirve»; Inventario de PCB marca «No sirve» en la placa culpable (`no_sirve` en `/api/pcb`).

## v1.4.112 — 2026-12-02

- **Ticket por gabinete:** el tipo de equipo sale del gabinete de cada tarjeta (la 0105 Translock salía como Quintalock por texto fijo); sin gabinete no se genera.
- **Estado ENTREGADA** = FINALIZADA + `fecha_real` (entrega a almacén): badge FINALIZADA + ENTREGADA, filtro Entregadas, columna Entrega solo si está entregada. Una `fecha_real` sin FINALIZADA ya no cuenta como entregada.
- **Tarjetas:** contador total con desglose por gabinete, filtro por gabinete (Todos/Quintalock/Translock/Sin gabinete), «Completas» incluye finalizadas, búsqueda 105 = 0105 y por MAC (≥4 hex). Contador «N tarjetas en total · M seleccionadas» en la fila de «Por emparejar»; se quitan la barra de selección (Desemparejar seleccionadas / Quitar selección) y el texto «x seleccionadas de y».
- **Consultar:** línea de tiempo Llegada → Programada → Finalizada → Entregada (sin «Proyectada»).
- **Inventario TQTR:** consume materiales solo cuando la tarjeta queda FINALIZADA; `fecha_finalizado` = día en que quedó FINALIZADA. Migraciones únicas `fecha_finalizado_finalizada_v1_4_111` e `inv_tqtr_consumo_finalizada_v1_4_111` (revierten consumos de tarjetas no finalizadas: las existencias suben).

## v1.4.111 — 2026-12-01

- **Seguridad · Avast:** `/cert` y `/ca` (descarga de la autoridad certificadora raíz LOCAL) ya no se sirven por el dominio público: si la petición llega por Cloudflare (`CF-Ray`/`CF-Connecting-IP`) responden **404**. En la LAN (`http://IP:8080/cert`) siguen igual para instalarla en PCs y celulares. Un sitio de Internet que ofrece instalar un certificado raíz es una señal fuerte de sitio malicioso para los antivirus.

## v1.4.110 — 2026-12-01

- **Seguridad · señales anti-phishing (Avast marcaba el sitio):** `next` del login solo acepta rutas internas (un único «/», sin «//», «\\», esquema ni caracteres de control) en el servidor (`destino_seguro`) y en `login.js`; se cierra el desvío `next=/%09/evil.com`, que el navegador convertía en `//evil.com` tras iniciar sesión.
- Rutas inexistentes fuera de `/api` (p. ej. `/wp-login.php`, `/.env`) responden **404** en vez de 302 al login. Las páginas reales (incluido `/antijammer?pcb=…` de los QR) siguen redirigiendo a su acceso con `next`.
- Visitas por `http://` vía Cloudflare (`X-Forwarded-Proto: http`) a páginas GET/HEAD → **308** a la misma URL en `https://`. La API y los envíos no se redirigen (agentes de estaciones intactos); sin esa cabecera (LAN) nada cambia.
- Cabeceras: `Strict-Transport-Security` (solo por https), `Permissions-Policy` (cámara solo para este origen; micrófono, ubicación y pagos apagados), `Cross-Origin-Opener-Policy: same-origin` y CSP con `form-action 'self'`.
- **Correo SMTP:** si el servidor (Hostinger) cierra la conexión después de recibir el mensaje completo sin responder el «250» final, el envío cuenta como entregado sin confirmación (log de aviso, sin reintento) en vez de dar **502** aunque el correo sí llegaba. Timeout SMTP de 20 a 60 s.
- Nuevos `/robots.txt` (`Disallow: /`) y `/.well-known/security.txt` (contacto en `TQT_SECURITY_CONTACT`). Pantallas de acceso con descripción «Escáner TQT · Inventario interno» y `noindex, nofollow`.

## v1.4.109 — 2026-12-01

- **Skudo AntiJammer · etiqueta del gabinete:** ya no dice «SKUDO n». A la derecha del QR va la placa con su tipo, p. ej. «SJ-0020 RX», y debajo su compañera, «SJ-0010 TX» (o «Sin pareja»). Se sigue imprimiendo por pareja: una etiqueta para cada placa.
- **QR con enlace directo:** el QR lleva `<TQT_PUBLIC_URL o host>/antijammer?pcb=SJ-V1-0020`. Con sesión abierta lleva a Consultar con la ficha: hardware, firmware, pareja, compañera e historial. Sin sesión pide iniciar sesión y después abre la ficha (vía `next`). Funciona también con el rol de consulta.
- El escáner de la app y la API (`parse_antijammer`, `_nombre_de_codigo`, `T.pcbAntijammer`) aceptan la URL del QR y el nombre corto `SJ-0020`. La ficha muestra «SJ-0020 RX» / «SJ-0010 TX».
- La DYMO compartida recibe la URL en el trabajo (`{"nombre","qr"}`). Los trabajos encolados antes del cambio se imprimen con `url_qr`.

## v1.4.108 — 2026-11-30

- **Skudo AntiJammer · sección «Tarjetas»** (junto a Emparejar; en celular dentro de «Más»): una fila por pareja «SKUDO n» con su RX y TX, estado y fecha de entrega; chips por estado con conteos, buscador y filtro de mes. Pruebas manuales: el estado se cambia a mano Emparejada → Aprobada → Entregada (fecha por omisión hoy y notas), también en lote con casillas, y se puede regresar. Al **aprobar** (una o varias) se envían solas a la DYMO compartida las etiquetas de cada pareja (RX y TX); si la DYMO no está lista avisa y ofrece abrir Etiquetas DYMO. Botón «Etiquetas» para reimprimir en parejas aprobadas y entregadas.
- API: `PUT /api/antijammer/parejas/{id}/estado {estado, fecha_entrega?, notas?}` (`antijammer_parejas.cambiar_estado`). Aprobar exige pareja completa y entregar exige aprobada (409); fecha futura/inválida o estado desconocido → 400. Columnas nuevas en `antijammer_parejas`: estado, aprobada_en/por, fecha_entrega, entregada_por, notas. Eventos por placa `aprobada`, `entregada`, `estado_pareja`. Una pareja aprobada o entregada no se deshace, renumera ni cambia de placas hasta regresarla a Emparejada.

## v1.4.107 — 2026-11-30

- **Escáner TQT · Tarjetas · botón «Ticket»** (amarillo, a la izquierda de «Sincronizar Skytec»): hoja para elegir las TQT a entregar; genera el texto del ticket (actividad, pruebas, resultado, equipos «Quintalock NNNN» con R1/R2 + MAC y R3, fecha de entrega más reciente) y lo copia al portapapeles.
- **FINALIZADA · última prueba concluyente:** una prueba posterior `no_verificado`/sin resultado (p. ej. ciclos de campaña con otra tarjeta en el banco) ya no anula una prueba aprobada; una fallida sí. Misma regla en FINALIZADA, migraciones de R3 y `excel_dymo._exigir_aprobada`. Migración única `_aprobar_r3_ultima_concluyente` (0100 pasa a FINALIZADA y R3 aprobada).
- **Prueba confirmada a mano:** tabla `tqt_prueba_confirmada` (cuenta como prueba aprobada, con motivo y origen). Migración única `_registrar_pruebas_confirmadas` para la 0085 (entrega 2026-11-27): el sistema solo guardó pruebas fallidas del 2026-11-24; el usuario confirmó la prueba física.

## v1.4.106 — 2026-11-27

- **Skudo AntiJammer · Etiqueta DYMO del gabinete:** dice «SKUDO n» en vez de «PAREJA n» y vuelve a llevar QR a la izquierda con el nombre de la placa (p. ej. `SJ-V1-0015`). RX/TX sigue grande a la derecha. Aplica a vista previa, navegador, DYMO Connect y DYMO compartida.
- **Skudo AntiJammer · Consultar:** al escanear ese QR la ficha muestra la pareja («SKUDO n · RX/TX») y la compañera, con botón para abrir su ficha, además del hardware, firmware, lote, fechas e historial.

## v1.4.105 — 2026-11-27

- **Skudo AntiJammer · Cambiar número de pareja:** en Emparejar cada pareja tiene el botón «Número» para escribir a mano su número real (el número de emparejado era solo el orden). Si otra pareja ya tiene ese número y le falta justo esta placa (una solo RX y otra solo TX), se unen; si chocan, no se cambia nada (409). La etiqueta DYMO toma el número nuevo y queda registro «renumerada» en Movimientos (`PUT /api/antijammer/parejas/{id} {numero}`).

## v1.4.104 — 2026-11-26

- **Skudo AntiJammer · Número de pareja al programar:** en Programar se elige si la placa es RX o TX y el número de pareja que se le dio al programarla. Cuando la RX y la TX comparten número quedan emparejadas solas; mientras falta la otra, la pareja aparece incompleta. Si el número ya tiene esa RX/TX, no se guarda nada (409). Reprogramar con otro número cambia la placa de pareja.
- **Skudo AntiJammer · Emparejar:** campo «Número de pareja» manual (vacío = el siguiente libre), parejas incompletas con botón Completar y botón Etiquetas por pareja. Las parejas de 1.4.103 toman su id como número (migración automática de `antijammer_parejas`).
- **Skudo AntiJammer · Etiqueta DYMO:** solo lleva «PAREJA n» y RX/TX grande (sin QR, nombre, lote ni fecha) y se imprime por pareja: al elegir una placa entra también su compañera. Las placas sin número no se imprimen y se avisa.

## v1.4.103 — 2026-11-25

- **Inventario TQTR (auditoría de consumo):** si el mismo material aparece en dos filas de Costos del mismo evento, se suma en una sola fila de consumo; antes la conciliación chocaba con UNIQUE y dejaba de descontar.
- **Inventario TQTR:** no se puede dar de baja un componente que ya se consumió en tarjetas (su consumo dejaba de restar en existencias).
- **Inventario TQTR (pantalla):** Costos y Componentes siempre recargan datos frescos, el dashboard muestra los componentes sin grupo en «Otros» y la pestaña recarga al volver a ella en el navegador.
- **Inventario TQTR:** un material que está en Costos de dos eventos (p. ej. R1/R2 y R3, o placas y gabinete) ahora descuenta en ambos; antes solo descontaba en el primero (UNIQUE pasa a tarjeta+componente+origen, migración `_migrar_unico_origen` conserva los datos).
- **Skudo AntiJammer · Etiquetas DYMO:** sección nueva debajo de Excel para la etiqueta del gabinete (30334, 57×32 mm): QR con el identificador, «SKUDO ANTIJAMMER» + RX/TX si está asignada en Materiales, lote y fecha. Vista previa e impresión por DYMO compartida, DYMO Connect o navegador (`/api/antijammer/etiquetas/*`).
- **Skudo AntiJammer · Emparejar (Operación):** cada equipo es una placa RX + una TX. Escaneando o eligiendo dos placas se nombran RX y TX y quedan como pareja numerada (`antijammer_parejas`, `/api/antijammer/parejas`); el RX/TX se guarda también en Materiales para el consumo y la etiqueta. Filtro por mes de recepción, placas sin pareja, deshacer (conserva RX/TX) y registro en Movimientos.

## v1.4.102 — 2026-11-25

- **Etiqueta DYMO R3:** la línea punteada horizontal que separa la mitad del QR de la mitad del cable ahora se imprime (navegador, DYMO Connect y Raspberry).
- **Pruebas TQT:** al seleccionar una tarjeta ya probada y aprobada aparece el botón Imprimir etiqueta sin repetir la prueba.

## v1.4.101 — 2026-11-09

- Solicitud de material muestra cuántos componentes se deben pedir del total. El CSV conserva toda la tabla, incluyendo las filas cubiertas por existencias, con la misma numeración y los mismos conteos que la web.

## v1.4.100 — 2026-11-09

- AntiJammer muestra en Componentes solo los materiales de producción vigentes en Costos. Al editar la descripción, informa que las existencias y los movimientos quedan asociados al material anterior. El inventario se actualiza al salir de Costos.

## v1.4.99 — 2026-11-06

- **R3 entregadas ya no salen «Sin programar»:** las 17 R3 asignadas de la BD local pertenecían a tarjetas entregadas el 5–19 oct (antes de registrar el firmware de R3) y figuraban sin programar. Migración única (marca `r3_programadas_entregadas_v1_4_99` en `ajustes`): las R3 ASIGNADAS sin firmware de tarjetas con fecha de entrega quedan programadas (firmware interno `s/d`, versión no registrada; no se inventa una versión) y, si su última prueba TQT fue aprobada o con advertencias, también «Aprobada». Las R3 en stock y las de tarjetas no entregadas no se tocan.
- **Ficha de la R3:** «Programación» y «Aprobación» ya no se traslapan en paneles angostos (dos columnas y el badge parte línea).

## v1.4.98 — 2026-11-06

- **Tarjetas › detalle:** «Para finalizar» ahora es una **lista por placa** (chip R1/R2/R3 + qué falta: Sin placa asignada, Falta MAC, Falta firmware, Falta programar en R3, Falta el candado en Skytec, Falta prueba TQT aprobada). La API de tarjetas trae el campo nuevo `faltantes` (`[{placa, motivo}]`, vacío si ya está FINALIZADA) y `r3.programada`; el JS usa `T.faltantesFinalizar` (con cálculo de respaldo).
- **R3 sin MAC ni versión de firmware:** en Tarjetas (celda y ficha), Consultar (web y móvil), Copiar datos, Inventario PCB, Resumen, etiquetas DYMO, Validación y avisos en vivo la R3 solo muestra **Programada / Sin programar** y **Aprobada / Sin aprobar**. El firmware interno se conserva (es lo que define «programada»); la pantalla de captura de firmware R3 en MACs no cambia. El evento de aprobar R3 ya no escribe el FW.
- Textos corregidos: FINALIZADA no exige R3 aprobada (KPI del Resumen, panel); «Aprobar R3» ya no dice «lista para finalizar».

## v1.4.97 — 2026-11-06

- **Tarjeta FINALIZADA con estilo propio:** el dorado se confundía con el ámbar de «Falta R3 · R1 y R2 programadas». Ahora el badge es **fucsia** (token `--final`, claro y oscuro; ningún otro estado ni placa usa ese tono) con destello que cruza y brillitos, y respeta «movimiento reducido». Mismo color en el KPI «FINALIZADAS» del Resumen. Solo CSS/JS de presentación (`badge[data-k="final"]`, `kind: 'final'`).
- **Auditoría:** FINALIZADA es un estado derivado en vivo (`_SQL_FINALIZADA`), no se guarda: las 6 tarjetas de la BD local que cumplen (0018, 0028, 0030, 0040, 0041, 0045) ya salen finalizadas; las demás no cumplen (sin R3, R3 sin firmware, sin Skytec o sin prueba TQT aprobada).

## v1.4.96 — 2026-11-06

- **Pruebas automáticas:** en la tabla de ciclos el «Motivo» largo ya no se traslapa con la columna LOG (.txt); el texto se parte en líneas (solo CSS).

- **Tarjetas anteriores a 1.4.94 ya se imprimen «Aprobada»:** auditoría sobre la BD local (100 tarjetas): las 12 R3 entregadas con última prueba TQT aprobada (6) o con advertencias (6) tenían `aprobada=0` y el servidor respondía 403. Al arrancar, una sola vez (marca `r3_aprobadas_anteriores_v1_4_96` en `ajustes`), esas R3 pasan a «Aprobada» (`aprobada_por = 'migración v1.4.96'`). Fallidas, no verificadas, sin prueba o sin firmware no se tocan; si luego se desaprueba una a mano ya no se vuelve a aprobar sola.
- **Etiqueta «Aprobada» de la tarjeta** (`/api/dymo/label/{id}/xml|archivo?aprobada=` y DYMO compartida) ahora también se emite con prueba «aprobado con advertencias» (antes solo `aprobado`); la fallida sigue en 403.
- **Validación:** el botón de imprimir aprobada también aparece cuando la prueba termina «aprobada con advertencias».

## v1.4.95 — 2026-11-06

- **Pruebas TQT:** si una prueba termina mientras el operador está en otro módulo, (1) el servidor emite `PRUEBA_TQT_TERMINADA` y quien la inició recibe una notificación («Prueba TQT de la tarjeta 0072 terminó: aprobada» con botón «Ver e imprimir etiqueta»), y (2) al volver a Pruebas TQT la vista recupera el resultado de la última prueba terminada (pasos, reporte y botón de imprimir etiqueta si salió aprobada) sin repetirla.
- **FINALIZADA** ya no exige aprobar la R3, cuenta también «aprobado con advertencias» y se muestra en dorado.

## v1.4.94 — 2026-11-06

- **Etiquetas DYMO:** vuelve la zona «Cable» (retirada en `5dc5d76`/1.4.89) y el botón amarillo «Imprimir como aprobada» en Tarjetas y en R3 (la leyenda «Aprobada» solo sale si la última prueba TQT quedó aprobada / si la R3 está aprobada; remoto `r3_aprobada`).
- **R3 «Aprobada»:** columnas `aprobada/aprobada_en/aprobada_por` en `pcb_inventario`, `POST /api/pcb/{id}/aprobar|desaprobar` (solo R3 programada; se anula sola al cambiar firmware, pasar a FALLA/BAJA o salir de la tarjeta). En el celular, Emparejar › «Aprobar R3» (escaneo) y panel en la ranura R3 de la tarjeta.
- **Tarjeta FINALIZADA:** R1+R2+R3 programadas + Skytec + prueba TQT aprobada + R3 aprobada (`tarjeta.finalizada`, filtro `estado=finalizada`, badge en Tarjetas/Consultar/Resumen, «Para finalizar: …» en el panel, reporte por día y Excel).
- **Inventario de PCB (escritorio):** «Cambiar» y «Falla» por placa (mismos endpoints que Emparejar móvil).

## v1.4.93 — 2026-11-05

- Pruebas TQT al volver de otro módulo: el seguimiento de una prueba (`/runs/{id}/events`, `/cancel`, `/log`) devolvía 500 cuando la prueba era de otro lote seleccionado o no existía y la vista quedaba «en prueba activa» sin avance; ahora responde 400 con el motivo y la vista lo muestra (sigue esperando sin repetir la prueba).
- La vista recupera sola una prueba de agente/Raspberry en curso al volver (se vuelve a seguir desde su primer evento); una prueba del navegador sin latido se libera a los 45 s (antes 120 s) para poder reintentar. No se suelta la reserva de la Raspberry con una prueba en curso.

## v1.4.92 — 2026-11-05

- Pruebas TQT: la tarjeta «Puerto serial» pasa a llamarse «Puerto» y añade el selector «Este equipo / Raspberry del banco». La Raspberry (la de Pruebas automáticas) se elige a propósito, no se recuerda entre visitas, se reserva por cuenta con la misma reserva de Pruebas automáticas (otra cuenta la ve ocupada; no se usa con una campaña activa) y se libera al volver a «Este equipo» o cerrar la pestaña. `GET /stations?raspberry=1` y `POST /raspberry/liberar`. Los agentes y puentes de otras cuentas siguen sin mezclarse.

## v1.4.91 — 2026-11-05

- La luna Pruebas automáticas tiene su propia pantalla de acceso (`/pruebas-automaticas/acceso`, misma cuenta y API que `/login`); sin sesión, la luna, su página, JS y API redirigen/responden con ella y el cierre de sesión vuelve ahí. Escáner TQT conserva `/login`. Sin migración.

## v1.4.90 — 2026-11-05

- Solicitud de material y pestaña Costos en el Inventario de componentes de Sigfox, TPMS, Caiquen y SpeedLocker (misma calculadora que AntiJammer; `por_tarjeta` ya se expone en todos los módulos). Costos se incrusta como pestaña sin salir de la vista.
- Escáner TQT: pestaña «Solicitud de material» en Inventario TQTR (productos y BOM de Componentes, existencias disponibles, con o sin descontar, CSV).
- Estilos de la solicitud movidos de `antijammer_consola.css` a `costeo.css`. Sin migración. Sin commit ni despliegue en producción.

## v1.4.89 — 2026-11-05

- AntiJammer: inventarios de PCB y componentes separados, solicitud RX/TX con o sin existencias y descarga CSV sin modificar el stock. Integra el piloto aprobado sobre la versión de producción 1.4.88, con el Centro de Administración y la etiqueta R3 conservados.

## Sin versionar (rama comandos-pruebas-auto-1.4.78, avance sin commitear)
- **Etiqueta R3 = una R3 arriba (QR + nombre) y abajo el cable de esa R3** («TQT: 0123 / R3: 0102»; sin cable «TQT: ----»). Parámetro opcional `cable` en `/api/dymo/r3/xml|archivo`, `.label`/`.dymo`/SVG remoto y vista previa; el endpoint pide exactamente 1 `nombre` y el trabajo remoto `r3` acepta 1 nombre + `cable`. Pruebas: tests.test_dymo_r3, test_dymo_remoto, test_qa_dymo, test_cable_r3_auto (48 OK, unittest). No cambia la versión.

## v1.4.88 — 2026-11-03
- **Administración migrada al Centro de administración** (núcleo «Administrar» de `/inicio`). El panel ahora tiene pestañas: **Cuentas, Resumen, Tarjetas, PCB, Movimientos, Borrado y Clave** (`app/static/js/centro_admin.js`). Incluye totales, lotes, inventario, copia de la base (.db), interruptor «Cable R3 automático», tablas con selección y eliminación, movimientos con filtros y CSV, vaciar lote / borrar todo (palabra de confirmación), cambio de clave, exportar Excel y enviar por correo.
- **Doble control:** se entra con la sesión de administrador del portal y las secciones de datos piden además la contraseña de `/admin` (mismo token `X-Admin-Token`, 30 min, botón «Bloquear»). Al cerrar el panel no queda ningún dato en pantalla.
- **Cuentas:** activar/desactivar, eliminar (confirmación en línea; no sobre la propia sesión), estado «Desactivada» / «Invitación caducada», último acceso y «Probar envío de correo». API `/api/plataforma`: `PATCH /cuentas/{email}` acepta `activo`; nuevos `DELETE /cuentas/{email}` y `POST /correo/prueba`; la lista trae `ultimo_acceso` e `inv_exp`. Siempre queda al menos un administrador activo.
- **`/admin` ahora redirige** a `/inicio?centro=1` (conserva `#seccion`, p. ej. `#movimientos`, y `?next=/monitor`, que vuelve al monitor tras desbloquear). Los endpoints `/api/admin/*` no cambian. `admin.html`/`admin.js` quedan como archivos sin enlace.
- **Módulos en el Centro (opción B):** nueva pestaña «Módulos» con selector de módulo y colecciones (`app/routers/plataforma_admin.py`: `GET /api/plataforma/admin/modulos`, `GET|DELETE .../{id}/colecciones/{col}`; rol administrador + clave de `/admin`, respaldo antes de borrar). Borrables: Escáner TQT (tarjetas, PCB), Impresora (activos) y placas de Caiquén, Skudo AntiJammer, Skudo Sigfox, TPMS y SpeedLocker. Tarjetas y PCB salieron de las pestañas fijas del Centro.
- **MAC en mayúsculas en Escáner TQT** (pantallas, API, Excel, etiquetas DYMO —trama y QR ahora en mayúsculas—) con migración idempotente `db.asegurar_macs_mayusculas()` (no toca las que colisionen; avisa en `MIGRATION_WARNINGS`).
- Agente 1.4.88 (solo sube la versión, igual que la web).

## v1.4.87 — 2026-11-02
- **Placas sueltas sin lote visibles.** Las placas recibidas antes de existir los lotes (lote vacío) ya salen en cualquier lote elegido (inventario, conteos, consulta por código/número, escaneo y resumen). Al asignarse a una tarjeta toman el lote de la tarjeta. El inventario ahora filtra siempre con el lote de la tarjeta o el de recepción, igual que los conteos.
- **Caché de placas del Dashboard con clave de lote** (como el de tarjetas): cambiar de lote no muestra placas del anterior.
- **Seguridad:** el WebSocket de la planta exige al menos un módulo asignado; los tokens de instaladores anteriores caducan a los 7 días (los antiguos sin fecha siguen valiendo); el código del instalador `.sh` caduca a los 5 min (antes 15); prueba que exige token propio en toda ruta pública de agente (`/api/stm32/agent/`, `/api/dymo/remoto/agente/`).
- Campañas: una advertencia de protección de motor (err=15) ya no se perdona como «aprobado con advertencias».
- Agente 1.4.87.

## v1.4.86 — 2026-11-02
- **Auditoría (4 agentes) y correcciones.** El reintento del perno (1.4.85) ahora solo ocurre ante el timeout «No llegó S29 final» (no tapa error de motor 3/4 ni MOV de más), pide un Status NUEVO antes de repetir, respeta la cancelación y, en la recuperación de la etapa 2, comprueba con un Status nuevo que el motor ya no está en marcha antes de invertir el sentido (POFF).
- agent.log conserva los errores «No llegó S29…»; solo se omiten las tramas RX S29 y las consultas Status periódicas.
- Pruebas Automáticas: el comando con ciclo en curso se confirma pulsando el botón otra vez (sin diálogo nativo, que la suite prohíbe). Pruebas actualizadas al diseño vigente (historial de campañas compartido entre lotes, R3 automática por defecto, instalador por código).
- Agente 1.4.86.

## v1.4.85 — 2026-11-02
- **Reintento automático del movimiento del perno.** Si tras enviar PPON/POFF (serie o BLE) pasan 10 s (el recorrido normal es de 3–4 s) y los sensores leen ON=0 OFF=0, se repite el MISMO comando una vez. Si asienta, la etapa queda aprobada con la nota «reintento automático», el log dice «REINTENTO AUTOMÁTICO …» y el reporte lleva el aviso y `motor_reintentos`. Si aun así no asienta, falla como antes. Si no llegó ninguna trama (comunicación) o los sensores están en otro estado, no se repite y falla como siempre.
- **Cómo cuenta:** en las campañas el ciclo es «aprobado con advertencias»; en Pruebas TQT el resultado guardado queda «no verificado» (estricto, no certifica). La recuperación de la etapa 2 (1.4.84) cuenta igual.
- Agente 1.4.85.

## v1.4.84 — 2026-11-02
- **Recuperación automática del perno (etapa 2).** Si al empezar un ciclo los sensores leen ON=0 OFF=0 (perno a medio camino), el motor envía PPON y, si no asienta, POFF, y vuelve a leer antes de fallar. Todo queda en la terminal («RECUPERACIÓN AUTOMÁTICA: …») y en el detalle de la etapa 2. Antes una racha de ese estado fallaba un ciclo por hora hasta intervenir a mano (Prueba8, ciclos 44–54).
- **Log del agente = terminal.** El agente ya no repite cada segundo el error de conexión (llenaba el log y tapaba los comandos) y al subir el log descarta esas líneas. El panel «Comandos» ahora va arriba del «Log del agente».
- Agente 1.4.84 (la Raspberry se autoactualiza).

## v1.4.83 — 2026-11-02
- **Pruebas automáticas: «Comandos» y «Log del agente» plegables** (cerrados por defecto) para ocupar menos espacio, también en móvil. Revisión de la vista móvil (375–768 px) del submódulo.
- Diagnóstico de la Prueba8 (64 ciclos): 16 fallos en dos rachas (ciclos 16–19 y 43–54). Cada racha empezó con un movimiento del perno que no dejó los sensores asentados y siguió con ON=0 OFF=0 hasta intervenir a mano.

## v1.4.82 — 2026-11-02
- **Placas sin lote ya salen en su lote.** Las 100 R3 recibidas en septiembre tenían `lote_id` vacío (se recibieron antes de que existieran los lotes) y al elegir «2026-09» no aparecían en Dashboard ni Tarjetas (solo las 29 montadas, que toman el lote de su tarjeta). Al iniciar, las placas sin lote pasan al lote de su mes de recepción.
- **Pruebas automáticas: historial compartido de verdad.** La lista, el detalle, el vivo y los logs de campañas ya no se filtran por el lote elegido en cada dispositivo (otro dispositivo con otro lote no veía las campañas).
- **Barra de ciclos en orden.** Un segmento por ciclo (verde, rojo, ámbar, en curso, pendiente) para ver en qué parte fallaron.
- **Log del agente = terminal.** El agente (1.4.82) escribe en agent.log los comandos TX/RX y las etapas; la web oculta por defecto errores de conexión, arranque y trazas.

## v1.4.81 — 2026-10-31
- **Pruebas automáticas: confirmación de sensores tras PPON/POFF.** Después de enviar ON/OFF el panel pide Status a la R1 y lee los sensores hasta 30 s: PPON espera apertura (ON 0 · OFF 1), POFF espera cierre (ON 1 · OFF 0). Muestra «✓ el sensor SÍ leyó…, se destrabó» (con el cambio de MOV), «ya estaba» si no hubo cambio, o «✗ el sensor NO leyó… sigue trabado». El banco expone ON/OFF/TQT/MOV/err/PB del último Status.

## v1.4.80 — 2026-10-31
- **Comandos de Pruebas automáticas en cualquier momento.** ON/OFF y el resto ya no se deshabilitan con un ciclo en curso: la web pide confirmación, pausa la campaña, corta el ciclo (acción `interrumpir`, el firmware termina el movimiento que ya empezó), envía el comando y deja la campaña pausada para reanudar. Ese ciclo no cuenta como falla ni cierra la campaña con «detener en falla».
- **Corregido el parpadeo de la barra de la pausa entre ciclos.** Si el último ciclo había terminado con una etapa fallida, cada sondeo (2 s) borraba la cuenta atrás y el temporizador (1 s) ocultaba la barra; ahora solo un ciclo en marcha la cancela.

## v1.4.79 — 2026-10-31
- **Pruebas automáticas: panel «Comandos»** bajo «Log del agente». ON (PPON), OFF (POFF), Reset normal y los comandos serie de Pruebas TQT se envían a la R1 por el puerto de la Raspberry (`POST /api/pruebas-auto/comando`). PPON/POFF usan la tarjeta de la campaña activa o pausada (sin campaña, la de «Nueva campaña») y verifican su MAC, así se puede pausar, destrabar el perno y reanudar; se bloquean durante un ciclo y sin puerto conectado. RESET_FACTORY no está disponible.

## v1.4.78 — 2026-10-30
- **R3 se empareja como R1 y R2.** Por defecto «R3 automática»: la R3 se monta en la tarjeta de su mismo número al crear o completar tarjetas (API `r3=auto` por defecto; interfaz sin preferencia guardada antigua). «R3 manual» sigue disponible en Tarjetas.
- Diagnóstico con BD de 1.4.76: 100 tarjetas (0011–0130), 29 R3 asignadas; con el modo automático se montan 54 R3 libres del mismo número. 17 tarjetas quedan sin R3 porque no hay R3 libre con su número.

## v1.4.77 — 2026-10-30
- **Historial de campañas de Pruebas automáticas compartido.** Lista, detalle, registro en vivo y logs (campaña y ciclo) los ve cualquier cuenta. Pausar, detener y eliminar siguen siendo del dueño o de un administrador; la página oculta esas acciones cuando la campaña es ajena (campo `mia`).
- Las sesiones de la Raspberry (banco, ocupación, log del agente) no cambian.
- Prueba local con BD de 1.4.76 en Docker local. Sin commit ni despliegue en producción.

## v1.4.76 — 2026-10-29
- El lote seleccionado se transmite a las consultas y operaciones de tarjetas, PCB y programación mediante un contexto por petición. Se elimina el salto a una tarjeta de otro lote cuando un número, QR o MAC no existe en el elegido.
- «Todos los lotes» en el selector permite consultar el conjunto completo. Las listas de programación y tarjetas identifican el lote; si un número es ambiguo, Consultar pide elegir su lote.
- Cambiar de lote limpia selecciones y datos anteriores, conserva la elección al recargar y descarta respuestas antiguas. No permite cambiar durante programación o prueba activa. Inventario, contadores, reportes, historiales y descargas conservan el mismo alcance.
- Las PCB asignadas siguen el lote de su tarjeta; las sueltas, el de recepción. Recepción y Excel mensual requieren un destino concreto; no usan silenciosamente el activo estando en Todos. Se conserva el traslado explícito de inventario entre lotes.
- Se integra sobre main 1.4.75 conservando portada y rendimiento. Solo se alinea AGENT_VERSION con la web; no cambia su lógica. Pruebas con datos sintéticos y hardware bloqueado. Ver evidencia y límites en docs/LOTES_ALCANCE_LOCAL.md.
- Publicada y desplegada con autorización tras revisión local. Salud y datos verificados; Prueba7 pausada y reanudada con autorización específica. Evidencia: docs/DESPLIEGUE_1.4.76_20261029.md.

## v1.4.74 — 2026-10-29
- **Agente 1.4.74: la conexión BLE se reintenta.** La campaña `78d9f0cf` (Prueba5, tarjeta 0057) aprobó 5 ciclos y el 6.º (23:00) falló en la etapa 6 con `BleakError: failed to discover services, device disconnected`: la R1 soltó el enlace al descubrir servicios y no había reintento. Ahora R1 y R2 se reintentan 2 veces con escaneo nuevo (`TestStation._conectar_ble`). Pruebas: `ConexionBleReintenta`.
- **Puente BLE de Windows: suelta la tarjeta si queda inactiva.** Si la web se cerraba o cambiaba de página (p. ej. de Pruebas TQT a Programación) sin desconectar, el puente seguía conectado a la tarjeta indefinidamente; mientras la ESP32 tiene una conexión no se anuncia, así que la OTA por Bluetooth de Programación (de esa u otra laptop) fallaba. Ahora el agente desconecta tras 180 s sin comandos BLE (igual que la reserva del servidor).
- Auditoría: el servidor ya separa los Bluetooth por cuenta (`native_ble.stations/prepare`, `test_station.propia`, la Raspberry excluida) y Programación usa Web Bluetooth del propio navegador (adaptador local). No hay uso cruzado del Bluetooth de otro equipo.

## v1.4.73 — 2026-10-28
- **Agente 1.4.73: el `$OK` ya no llega tarde a la R1.** En el ciclo 2 de la prueba del 2026-10-28 a las 15:36, el perno cerró bien pero la etapa 13 falló con «R1 no observó cerrado tras POFF por R2»:
  - **El retraso:** la Raspberry tardaba 1–2 s en responder `$OK` a cada trama (en el ciclo 1, unos 0.2 s).
  - **El efecto:** la R1 reintentaba; como envía sus mensajes en cola y espera el ACK de cada uno, se le acumularon. La trama de «cerrado» llegó 33 s después del POFF, cuando la espera era de 32 s.
  - **La causa:** el hilo serial escribía cada línea en el log y en la cola de eventos (SQLite con fsync en la SD) antes de mandar el `$OK`, y cada línea viajaba al servidor en su propio POST.

  Cambios:
  - el `$OK` se envía antes de registrar la línea;
  - la cola de eventos usa WAL y `synchronous=NORMAL`;
  - los eventos seguidos de una misma prueba viajan juntos, hasta 50 por POST;
  - la espera de la posición final en las etapas de R2 pasa de 32 s a 60 s.

  Pruebas: `test_ack_sale_antes_de_registrar_la_linea` y `test_cola_de_eventos_viaja_en_lotes`.
- **Pruebas automáticas: log del agente más legible.** Se ve como una terminal oscura:
  - las líneas repetidas seguidas se agrupan con «× N»;
  - los colores separan errores y Traceback (rojo), arranques y autoactualizaciones (verde), puerto y Bluetooth (azul) y reintentos de conexión (gris);
  - la hora sale atenuada;
  - la casilla «Ocultar reintentos de conexión» se recuerda en el navegador.

## v1.4.72 — 2026-10-28
- **Motor de pruebas (agente 1.4.72): la R2 se busca hasta 3 veces y también por dirección.** En la etapa 12 un solo escaneo de 7 s a veces no veía la R2 y el ciclo quedaba «no verificado: No se identificó R2 automáticamente por MACR». La MACR era correcta: en ciclos anteriores la misma MACR conectó la R2. Ahora:
  - hay hasta 3 escaneos con 2 s entre ellos;
  - se busca la R2 también por su dirección (MACR), aunque anuncie sin nombre, y se acepta por la MACR exacta;
  - el log explica la causa más común: un celular u otro equipo conectado a la R2 hace que deje de anunciarse.

  Prueba `test_r2_invisible_en_el_primer_escaneo_se_reintenta`.

## v1.4.71 — 2026-10-28
- **Pruebas automáticas: cuenta atrás entre ciclos.** Al terminar un ciclo, el panel de la campaña en curso muestra:
  - «Pausa entre ciclos · N s» y «El ciclo N empieza en m:ss», que se actualiza cada segundo;
  - la hora aproximada de inicio y una barra que se llena durante la pausa.

  La barra fija de abajo también dice «Siguiente ciclo (N) en m:ss». Al llegar a cero muestra «Iniciando el ciclo N: esperando a la Raspberry…». Tras el último ciclo dice «cerrando la campaña» y no muestra cuenta atrás. Solo frontend: se calcula con el fin del ciclo y la pausa de la campaña.

## v1.4.70 — 2026-10-28
- **Pruebas automáticas: los reintentos de ACK ya no tiran un ciclo bueno.** Esto aplica solo a campañas, por decisión del usuario. Un ciclo cuenta como «aprobado con advertencias» y la campaña sigue si cumple todo esto:
  - las 14 etapas aprobadas;
  - la identidad coincide con el inventario;
  - el único problema de comunicación fueron reintentos de ACK de la R1, sin tramas parciales o dañadas ni errores de escritura.

  El resultado guardado de la prueba no cambia (`tqt_test_runs.result` sigue «no_verificado») y Pruebas TQT sigue igual de estricta para certificar y liberar tarjetas. Caso real: el ciclo del 2026-10-28 a las 14:59 pasó las 14 etapas con 3 reintentos de ACK y la campaña se detuvo. Función `pruebas_auto.resultado_ciclo`, que usan el conteo, el encadenado de ciclos, el detalle y el último fallo.

## v1.4.69 — 2026-10-28
- **Pruebas TQT › Controles manuales: las partes Serial y Bluetooth quedan separadas.**
  - «ON/OFF BLE» con el puente de Windows ya no pide «Conecta el puerto serial». Con serial conectado se verifica antes con un S29 (MAC y motor quieto); sin serial se envía igual, porque el puente solo conecta la MAC del inventario, y avisa que hay que comprobar el movimiento a la vista.
  - Cada parte tiene su propia línea de mensajes: «Serial · …» bajo los botones seriales y «Bluetooth · …» bajo los de Bluetooth, en lugar de una sola compartida. Serial avisa por su cuenta si está desconectado o falta elegir la tarjeta.

## v1.4.68 — 2026-10-28
- **Pruebas automáticas: por qué falló cada prueba.** Ahora se ve en tres sitios:
  - en la línea plegada de cada campaña, el último ciclo fallido o sin verificar con su etapa y detalle;
  - al abrirla, un recuadro «Por qué falló»;
  - en la tabla de ciclos, una columna «Motivo».

  El motivo de cierre de una campaña fallida ya dice la etapa y el detalle, no solo «Ciclo N fallido». Sale del reporte del agente (`source_report`): `pruebas_auto.motivo_ciclo`, `ultimo_fallo` en la lista y `motivo` en `ciclos_detalle`.
- **Eliminar campaña del historial.** Hay un botón «Eliminar», con confirmación en dos pasos, en las campañas que no están en curso. Solo puede eliminarlas su dueño o un administrador. `DELETE /api/pruebas-auto/campanas/{id}` quita la campaña y su relación con los ciclos, pero las pruebas siguen en el historial de la tarjeta en Pruebas TQT. Agente 1.4.68 sin cambios de código.

## v1.4.67 — 2026-10-28
- **Pruebas automáticas: se aplican todos los ciclos.** Antes, cualquier ciclo «no verificado» o interrumpido cortaba la campaña aunque no se hubiera marcado «detener en falla». Ahora la campaña solo se corta así si se marcó esa opción o si hay 3 ciclos seguidos sin verificar.
- **Motor de pruebas (agente 1.4.67): espera el err viejo.** La R1 conserva su último err (13/14) hasta unos 2 min. Antes, si el ciclo siguiente lo encontraba todavía activo, se marcaba «no verificado: err ya estaba activo». Ahora espera hasta 150 s, pidiendo un Status cada 5 s, a que la R1 lo limpie, y sigue. Prueba `test_r2_espera_que_r1_limpie_err_anterior`.
- **La campaña sigue aunque salgas de la página o cambies de módulo**, porque la ejecuta la Raspberry; la página ahora lo dice.
- **«Liberar» ya no te saca de Pruebas automáticas.** La Raspberry queda libre para otra cuenta, sigues viendo la página y el botón pasa a «Usar la Raspberry».
- **Historial agrupado por tarjeta y plegable.**
  - Cada tarjeta muestra el total de campañas, aprobados y fallidos, y si tiene una campaña en curso; cada campaña también es plegable, con sus ciclos y LOG dentro.
  - Hay un buscador por nombre de prueba, firmware o tarjeta.
  - Lo que abres o cierras se mantiene entre refrescos.
- **Log del agente: botón «Limpiar».** Vacía la vista y desde ahí solo muestra las líneas nuevas; se recuerda en este navegador. «Mostrar todo» lo deshace. No borra nada en la Raspberry y el .txt sigue completo.

## v1.4.66 — 2026-10-28
- **Pruebas automáticas: rediseño con el estilo de Pruebas TQT.** Solo cambian `pruebas_auto.html`, `.css` y `.js`; la API y la lógica de las pruebas no cambian. La página queda así:
  - **Barra superior:** estado del banco (Raspberry, agente, puerto) y «en uso por ti · Liberar».
  - **«Preparar el banco»:** 3 tarjetas (agente con Instalar/Actualizar, Raspberry, puerto R1) que dicen qué falta y se compactan cuando todo está listo.
  - **«Campaña en curso»:**
    - ciclo N de M, barra de resultados, duración media y tiempo restante estimado;
    - la etapa actual destacada y las 14 etapas en 4 bloques plegables;
    - mosaico de sensores;
    - botones Pausar/Reanudar, «Detener al terminar el ciclo», «Detener ahora» (confirmación en dos pasos), LOG y Ver ciclos.
    - Sin campaña activa, ese lugar lo ocupa el formulario «Nueva campaña».
  - **A la derecha:** «Registro en vivo» y el log del agente.
  - **Abajo:** historial con ciclos desplegables, LOG por ciclo y «Repetir», que precarga el formulario.
  - **Overlay «Raspberry ocupada»:** rediseñado.

  «Iniciar campaña» se deshabilita, con el motivo, si no hay agente o la Raspberry está sin señal.

  **Por dónde va cada etapa.** Cada una lleva su chip de canal, que también sale en la etapa actual:
  - «Terminal serial → R1» en las etapas 1–6;
  - «Bluetooth → R1» en las 7–11;
  - «Bluetooth · cambia a R2» en la 12;
  - «Bluetooth → R2» en las 13–14.

  **Barra fija abajo mientras hay campaña activa o pausada.** Muestra ciclo, etapa y canal, con «Detener al terminar el ciclo» y «Detener ahora»; se ve aunque bajes por la página. Agente 1.4.66 sin cambios de código: solo acompaña la versión.

## v1.4.65 — 2026-10-28
- **Pruebas TQT / Pruebas automáticas: R2 ya no falla por un rebote del sensor.** En la etapa «R2 BLE · PPON, nuevo err=13» el motor llegaba bien (ON 0 · OFF 1, err=13) y una trama después el sensor de apertura rebotaba un instante (ON 0 · OFF 0) antes de volver a OFF 1. La comprobación tomaba la última trama en caché, justo la del rebote, y daba «Posición de R2 no se mantuvo estable». Ahora la posición tiene que sostenerse 1.5 s seguidos y confirmarse con un Status nuevo; si a los 10 s sigue cambiando, falla. Cada rebote queda en el log como «AVISO SENSOR» para revisar la alineación del imán y del sensor. La prueba `test_r2_rebote_del_sensor_al_llegar_se_tolera_y_avisa` reproduce el caso real: falla sin el cambio y pasa con él. Agente 1.4.65: el puente de Windows y la Raspberry con 1.4.64 se actualizan solos.
- **Pruebas automáticas: panel «En curso» y «Detener ahora».** El paso 5 muestra la campaña activa:
  - ciclo N de M y la etapa actual de las 14, con su detalle;
  - las 14 etapas en colores;
  - la última lectura (perno abierto o cerrado, ON/OFF, MOV, err, PB) y las últimas líneas del log;
  - se refresca cada 2 s;
  - dos botones: «Detener al terminar el ciclo» y «Detener ahora», que cancela el ciclo en curso y pide confirmar en dos pasos.

  Endpoints: `GET /api/pruebas-auto/campanas/{id}/vivo` y la acción `detener_ahora`.

## v1.4.64 — 2026-10-28
- **Inventario TQTR: un solo relevador y sensores con el actuador.** Los relevadores automotrices 12 VCD de R1, R2 y R3 pasan a ser un solo componente con stock único (las filas de Costos siguen por tarjeta; la de R3 queda como referencia sin componente). Los consumos ya registrados por tarjeta se juntan en una fila y las cantidades de armado se suman (8 por armado). Los sensores magnéticos CS1-U vienen montados en el actuador (2 por motor): dejan de descontarse aparte, de limitar los armados y de salir en el tablero; el actuador lo indica en sus notas. Migración única `_migrar_1464` (idempotente, marca `migr_1464_relevadores_sensores`).
- **Pruebas TQT: rediseño visual.** Nueva distribución según la propuesta: encabezado, tarjeta en prueba, conexiones, etapas en 4 bloques, y estado y sensores. Solo cambia la presentación; la lógica y los endpoints no cambian.
- **Pruebas TQT: modal «Elige la tarjeta en prueba».** Al escribir en la búsqueda o con «Ver tarjetas del lote» se abre un modal que se cierra con Cerrar, Esc o tocando fuera. Lista las tarjetas del lote elegido en el botón «Lote» del encabezado de la consola (antes, siempre las del lote activo: si estaba vacío decía «El lote activo no tiene tarjetas» aunque se viera otro lote). Al cambiar de lote se recarga. Tocar una tarjeta la elige y cierra el modal. Si marcas varias y pulsas «Probar seleccionadas», quedan como «Por probar» en la franja de la tarjeta: se cambia entre ellas con un toque y × las quita. El botón de escaneo (celular) elige la tarjeta, cierra el modal y responde «tarjeta #N lista» o el motivo si no se pudo. El panel de sensores S29 vuelve a ir a todo lo ancho con su marcado de 1.4.63.
- **Puente Bluetooth: instalador de doble clic y misma estación.** `POST /api/validacion/tqt/installer` acepta `formato: "zip"|"cmd"` (por defecto `zip`) y `station_id` opcional. Con un `station_id` propio (dueño sin distinguir mayúsculas), no revocado y que no sea la Raspberry, reutiliza esa estación (mismo id, nombre y dueño) y solo rota su token; si no, crea una nueva como antes. La respuesta siempre trae el header `X-TQT-Station`. Con `cmd` descarga un único `TQT_Puente_Bluetooth.cmd` (o `TQT_Agente_Pruebas.cmd`) con el ZIP embebido en base64: al abrirlo detiene el agente anterior de esa carpeta o de esa misma estación, extrae en `%LOCALAPPDATA%\TQT\PuenteBluetooth` (o `AgentePruebas`) conservando `.venv`, instala Python 3.12 con winget si falta, corre pip, crea el acceso directo en Inicio y lo deja en marcha oculto. El token solo va en `config.json`.
- **Puente Bluetooth: instalación en segundo plano con avance en la página.** El `.cmd` abre PowerShell oculto y su ventana se cierra al instante; puede verse un parpadeo. El instalador reporta sus etapas (copiando, Python, dependencias, arrancando, listo o error) a `POST /api/stm32/agent/tests/install-progress` usando el token de su `config.json`. La tarjeta Bluetooth muestra «Instalando…» y consulta `GET /api/validacion/tqt/installer/{id}/estado` (solo la estación propia). Cuando el puente está en línea con la versión nueva dice «✓ Todo correcto: … listo para usar». Si hay un error, sale en la página y en un aviso de Windows.
- **Reinstalar no deja el puente en 401.** Antes cada descarga rotaba el token, y un instalador descargado antes pero abierto después quedaba con «HTTP 401» y nunca aparecía en línea; por eso «Elegir dispositivo» no se activaba. Ahora se conservan válidos hasta 4 tokens anteriores de la misma estación (columna `stm32_stations.tokens_previos`). Revocar la estación los invalida todos.
- **Pruebas TQT: aviso de puente con el flujo nuevo.** El aviso al entrar ahora también sale cuando la cuenta no tiene ningún agente o puente con la versión actual (`sin_agente` en `GET /api/validacion/tqt/agentes/desactualizados`), no solo cuando tiene uno viejo. Explica el instalador de un solo `.cmd`: se instala en segundo plano, reemplaza al viejo y no hace falta descomprimir. Trae el botón «Instalar puente Bluetooth», que lo descarga en el momento. «Elegir dispositivo» ya no exige elegir antes la tarjeta: al tocar un dispositivo se busca su tarjeta por MAC (`/api/tarjetas/by-mac`), se selecciona y se conecta como R1 o R2.
- **Agente Windows: autoactualización.** El claim (`/api/stm32/agent/tests/claim`) devuelve `agent_version`. Si es distinta de la suya, el agente Windows baja `GET /api/stm32/agent/tests/package` (ZIP sin `config.json` ni pruebas, con la misma credencial de estación), lo extrae sin tocar `config.json`, `.venv`, `puerto_serie.txt`, `agent.log` ni `evidence`, corre pip si cambió `requirements.txt` y se relanza. Lo intenta una sola vez por versión y arranque, y no lo hace con una prueba, un comando o un Bluetooth en curso. `AGENT_VERSION` pasa a `1.4.64`. Al arrancar, el agente espera hasta 20 s a que el proceso anterior suelte el mutex.
- **Pruebas automáticas: la Raspberry se instala con un comando.** `POST /api/pruebas-auto/agente` acepta `formato: "zip"|"sh"|"comando"` (por defecto `zip`) y siempre responde con el header `X-TQT-Station`. Si el banco vigente no está revocado y es del operador (o lo pide un administrador), reutiliza esa estación con token nuevo (`station_rotate`): mismo id, así que las campañas, los ciclos y la presencia siguen ligados. Si no, crea una como antes, con las mismas reglas de ocupación y de campaña activa. `sh` descarga `instalar_tqt_pruebas.sh` (LF). `comando` devuelve `{comando, expira, station}` con `curl -fsSL '<servidor>/api/stm32/agent/tests/instalar/<codigo>.sh' | sh`. El código es de un solo uso, caduca a los 15 min y vive en memoria; si no existe, caducó o ya se usó, responde 404. Esa ruta no pide sesión ni Bearer: el middleware ya deja pasar `/api/stm32/agent/` y cada una de sus demás rutas exige el token de estación.
- **Instalador `.sh` autoextraíble (`app/services/instalador_linux.py`).** Es POSIX sh y lleva el script de instalación y el ZIP (base64) en dos here-documents, así funciona igual por tubería que como archivo. Los copia a un temporal y se relanza con `setsid nohup … --fondo` (registro en `~/tqt-pruebas-instalar.log`). En segundo plano hace lo siguiente:
  - Extrae y valida el paquete antes de tocar nada.
  - Detiene el agente previo de `~/tqt-pruebas`.
  - Copia los archivos conservando `.venv`, `puerto_serie.txt` y `agent.log`, con la carpeta en 700 y `config.json` en 600.
  - Instala `python3-venv` y `bluez` con `sudo -n` si faltan. Si no puede, termina en error con el comando exacto.
  - Si el usuario no está en `dialout`, lo avisa sin fallar.
  - Corre venv y pip.
  - Registra `@reboot sh $HOME/tqt-pruebas/iniciar.sh` en el crontab (idempotente).
  - Arranca el agente y comprueba a los 6 s que sigue vivo. Si no, el error trae las últimas líneas de `agent.log`.

  Reporta sus etapas a `install-progress` con el Bearer de `config.json`. El token va en un archivo de cabeceras 0600 y nunca se imprime ni aparece en la línea de comandos.
- **`GET /api/pruebas-auto/agente/instalacion`.** Devuelve `{etapa, mensaje, ts, en_linea, agent_version, servidor_version, listo}` de la estación del banco, donde `listo` es `en_linea` con la versión del servidor. Si otra cuenta ocupa la Raspberry responde 409, como el log del agente.
- **Agente Linux (Raspberry): autoactualización.** Usa la misma regla que Windows: un intento por versión y arranque, y nunca con una prueba, un comando o un Bluetooth en curso. Baja `/package`, corre pip con su venv si cambió `requirements.txt`, suelta el puerto y el candado fcntl y se relanza en una sesión nueva. El proceso nuevo espera el candado hasta 20 s. Si no puede relanzarse, vuelve a tomar el candado y sigue con la versión actual.
- **`iniciar.sh` (arranque al encender).** Si pip falla porque aún no hay red, arranca igual cuando la venv ya tiene pyserial y bleak. Antes `set -e` dejaba la Raspberry sin agente tras un reinicio sin red. Ahora el agente arranca con `setsid`.
- **Paquete del agente.** Ya no incluye `*.db` ni `.agent.lock` de la carpeta de desarrollo. Antes la copia del instalador podía pisar `outbox.db`.
- **Puente Bluetooth: escaneo para «Elegir dispositivo».** `/web/ble/commands` acepta `operation: "scan"` sin `mac`, `role` ni `tarjeta_id`, solo con un puente propio. `result.data` es una lista `[{name, address, rssi}]` de los BLE con nombre que ve la laptop en unos 7 s (TQT primero, luego por señal; máximo 60). `connect`, `send` y `disconnect` siguen exigiendo la MAC del inventario.
- **Pruebas automáticas, paso 1 en la página.** «Generar comando de instalación» muestra el comando `curl … | sh` de un solo uso con «Copiar» y la hora a la que caduca. Luego se ve «Esperando a que pegues el comando…», «Instalando…» por etapas y «✓ Todo correcto: agente … en línea en la Raspberry y listo para usar», o el error con el comando exacto que hay que correr. También está el enlace «Descargar el instalador (.sh)». Se quitan los pasos manuales de unzip, iniciar.sh y crontab.

## v1.4.63 — 2026-10-27
- **Inicio: easter egg.** Cinco estrellas del fondo destellan suave, una tras otra en ciclos de 10 s, desde los márgenes de la pantalla. Al tocarlas o pulsarlas en ese orden (escritorio y móvil) aparece «Creado y desarrollado por Jair Molina Arce» con el enlace a jairmolina.dev. Un toque fuera de orden reinicia la cuenta. Se cierra con Cerrar, Esc o tocando fuera. Con «reducir movimiento» solo cambia la opacidad. Solo `inicio.js` / `inicio.css`.

## v1.4.62 — 2026-10-27
- **Skytec: sin error falso al crear candados.** La llamada cortaba a los 8 s (tiempo por defecto de `api()`), pero Skytec tarda más: sesión, lista y 2 altas. Ahora espera hasta 2 min, muestra el avance («puede tardar hasta un minuto», «sigue procesando…») y al terminar dice «Candados listos en Skytec» con R1/R2 «creado ✓» o «ya existía ✓». Si Skytec falla o tarda en responder un alta, el servidor la confirma en la lista de Skytec antes de reportar error. Lo mismo en «Imprimir etiquetas».
- **Tarjetas › Por emparejar: botón «Sincronizar Skytec»** (a la derecha). Lee los candados de Skytec y marca o desmarca qué tarjetas con R1/R2 con MAC ya tienen los suyos (por identificador o MAC). Informa cuántas están completas, parciales y sin candado, y la lista de las que faltan. No crea nada en Skytec. Endpoint `POST /api/tarjetas/skytec/sincronizar`.

## v1.4.61 — 2026-10-27
- **Skytec ya no espera la R3.** El botón «Crear candados en Skytec» de Tarjetas aparece en cuanto R1 y R2 están programadas (con MAC y firmware), también en «Falta R3 · R1 y R2 programadas». La marca «· Skytec» se ve en ese estado y en los completos.

## v1.4.60 — 2026-10-27
- **Tarjetas: estado «Skytec» y botón «Crear candados en Skytec».** Cada alta (desde «Imprimir etiquetas» o desde Tarjetas) se guarda en la tabla nueva `skytec_candados` (tarjeta, ranura, nombre, MAC; se crea sola al iniciar). Una tarjeta con R1 y R2 registradas con su MAC vigente muestra «Completa · programada · Skytec». Si se cambia una placa, deja de contar. Las completas o validadas sin candado tienen el botón bajo «Pruebas e historial de esta tarjeta», que no exige prueba aprobada y avisa del resultado de cada ranura. Endpoint `POST /api/tarjetas/{id}/skytec`.
- **Pruebas TQT muestra la versión del agente.** La línea del agente o puente dice «agente <versión> (actualizado)» o «(viejo; actual …)». El aviso de agente viejo deja de salir en cuanto la cuenta tiene uno con la versión actual, aunque el viejo siga en línea.

## v1.4.59 — 2026-10-27
- **Inicio: los módulos son planetas, no esferas.** Cada uno conserva su color de acento y alterna 3 tipos: gigante con bandas y anillo inclinado (la mitad trasera del anillo queda oculta tras el disco), rocoso con continentes y cráteres, y bandas con tormenta ovalada. Todos tienen lado nocturno, reflejo y atmósfera. Se quitó la cruz de rayos de «estrella». Los módulos apagados se ven desaturados; en móvil no cambia (lista con icono). Solo `app/static/css/inicio.css`.

## v1.4.58 — 2026-10-27
- **Pruebas TQT da de alta los candados en Skytec al imprimir etiquetas.** Con un armado aprobado, «Imprimir etiquetas» registra en Skytec (Gestión de Translock › Candados) 2 candados, R1 y R2: nombre = identificador = nombre completo (`TQT_R1_V30_0029`), su MAC y la marca «TQT Nueva versión» (id 8). Bajo el botón se muestra «Candado creado en Skytec correctamente» o el error de cada uno. Reimprimir no duplica: si el identificador o la MAC ya existen, avisa «ya estaba registrado». Servicio `app/services/skytec.py` (urllib, timeout de 20 s), endpoint `POST /api/validacion/tqt/tarjetas/{id}/skytec`, que exige la última prueba aprobada. Credenciales solo en `.env`: `TQT_SKYTEC_USER` / `TQT_SKYTEC_PASSWORD`; si faltan, se informa y no se registra nada. Pruebas: `tests/test_skytec.py` (sin red).
- **Programación R2: «Actualizar por Bluetooth» se habilita tras instalar la base genérica.** Antes el selector se quedaba en «Base genérica XXXX · USB» y el botón seguía deshabilitado. Ahora se propone el firmware OTA y el panel muestra en la fila «En la placa» lo que respondió la tarjeta (FW, nombre XXXX y MAC, sin asignar). La BD no cambia hasta que la OTA queda verificada.

## v1.4.57 — 2026-10-27
- **Pruebas TQT avisa a quien tenga un agente o puente Bluetooth viejo.** Al entrar, si la cuenta tiene un agente/puente visto en los últimos 7 días con una versión distinta de la que se descarga hoy (`AGENT_VERSION` de `station/test_station/agent.py`), aparece una ventana con la lista y los pasos para reinstalarlo (cerrar el viejo, «Preparar puente Bluetooth»/«Descargar agente de pruebas», extraer en carpeta nueva, iniciar.cmd). Uno viejo apagado deja de contar cuando la cuenta ya tiene uno actualizado; no incluye otras cuentas ni la Raspberry. Endpoint `GET /api/validacion/tqt/agentes/desactualizados`; prueba `test_aviso_de_agente_viejo`.
- Raspberry actualizada por SSH al agente `1.4.56-pruebas-auto` (respaldo `~/tqt-pruebas-respaldo-20261027-1510`), 0 errores tras el arranque.

## v1.4.56 — 2026-10-27
- **Bluetooth y agentes separados por cuenta (auditoría).** Pruebas TQT: `/stations` (modo agente) solo lista los agentes de la cuenta con sesión; crear pruebas y mandar comandos (`/runs`, `/commands`) a un agente de otra cuenta o a la Raspberry se rechaza (`test_station.propia`); cancelar una prueba solo lo puede quien la inició, el dueño del agente o un administrador (403). Los puentes BLE ya estaban por dueño (`native_ble.stations/prepare/result`) y la Raspberry solo la maneja Pruebas automáticas con su ocupación por cuenta (v1.4.52).
- **«El puente no atendió a tiempo; comando vencido sin ejecutar».** El agente abría una conexión TLS nueva en cada petición (el puente solo-BLE, 4 por segundo) con 10 s de espera; un handshake lento («handshake operation timed out», visto también en la Raspberry) consumía los 8 s de vida de un `send` (PPON/POFF) y vencía sin atenderse. Ahora el agente reusa una conexión keep-alive por hilo (reintenta una vez si el servidor cerró la inactiva), el claim espera 5 s y el `send` vive 20 s. Medido contra producción: 0.38 s la primera petición y ~0.12 s las siguientes por la misma conexión. Agente `1.4.56-pruebas-auto`: hay que volver a descargar el puente/agente de la laptop y actualizar la Raspberry.
- Pruebas automáticas: «Detener y liberar (administrador)» confirma en dos pasos dentro de la pantalla en vez de `confirm()` nativo (lo marcaba `test_qa_e2e.test_sin_dialogos_nativos`).
- Pruebas: `test_cada_cuenta_ve_y_usa_solo_sus_agentes` y `station/test_station/tests/test_agente_http.py` (keep-alive, reconexión tras cierre, 4xx y 410).

## v1.4.55 — 2026-10-27
- **Pruebas TQT (modo agente): un puente «solo BLE» ya no se ofrece como agente.** Verificado en producción con v1.4.54: la Raspberry ya no aparece en `/stations` ni en `/web/ble/stations`, pero `/stations` (sin filtro de dueño) mostraba el puente «Bluetooth TQT Windows (solo BLE)» de otra cuenta como único agente en línea, y la página lo elegía como «Agente Windows» aunque no abre el COM ni ejecuta pruebas. Ahora `/stations` omite las estaciones con `ble_only`. Prueba nueva `test_lista_de_agentes_sin_raspberry_ni_puentes_solo_ble` (falla sin el cambio). Agente de la Raspberry actualizado por SSH a 1.4.51-pruebas-auto (respaldo en `~/tqt-pruebas-respaldo-20261027-1435`).

## v1.4.54 — 2026-10-27
- **Pruebas TQT ya no usa la Raspberry de Pruebas automáticas.** El agente de la Raspberry se anuncia como puente Bluetooth y como agente (igual que el de Windows) y quedaba registrado a nombre de quien descargó su ZIP; por eso Pruebas TQT lo listaba en «Puente Bluetooth Windows» (lo elegía solo si era el único en línea: el escaneo/conexión de R1/R2 se hacía con el Bluetooth de la Raspberry) y en el modo agente (lista `/stations` sin filtro de dueño). Ahora `RASPBERRY_LIKE`/`no_raspberry` en `test_station.py` (por fragmento del nombre, porque `station_create` lo guarda como «<cuenta> · Raspberry · Pruebas automátic», y por el banco vigente) la excluyen de `/web/ble/stations` y `/stations`, y rechazan crear pruebas, comandos manuales y comandos BLE de Pruebas TQT sobre ella; Pruebas automáticas la sigue manejando. Prueba nueva `test_pruebas_tqt_no_usa_la_raspberry`.

## v1.4.53 — 2026-10-27
- **Diagrama: el scroll del esquema funciona.** El lienzo tenía `overscroll-behavior: contain` y `max-height: 700px`: sin zoom no había nada que desplazar y aun así la rueda no pasaba a la página (sobre el esquema no se movía nada); con zoom atrapaba la rueda en un scroll vertical interno. Ahora el lienzo solo se desplaza en horizontal (rueda horizontal, Shift+rueda o barra) y la rueda vertical siempre mueve la página. Con zoom, además, se arrastra con el ratón (cursor de mano); un arrastre no selecciona el cable. Medido en Chrome: rueda vertical sobre el esquema mueve la página 300 px con zoom 100 % y 175 %, rueda horizontal desplaza el lienzo y un arrastre de 200 px lo mueve 200 px.

## v1.4.52 — 2026-10-27
- **Pruebas automáticas: sesiones separadas por cuenta.** La Raspberry es de una sola cuenta a la vez: la toma quien entra a la página (o crea una campaña) y la conserva mientras tenga una campaña activa/pausada o siga en la página (latido cada 5 s; se libera sola 2 min después de salir sin campaña). Cada cuenta ve solo sus campañas, ciclos y LOG; el log del agente solo lo ve quien tiene la Raspberry. Si otra cuenta la usa, la API responde 409 con quién y desde cuándo, y la página muestra a pantalla completa **«Raspberry ocupada»** (cuenta, hora y campaña con su avance); se quita sola cuando queda libre y la Raspberry pasa a esta cuenta. Cabecera «Raspberry en uso por ti» con «Liberar» (bloqueado con campaña en curso). El administrador puede «Detener y liberar». Columnas `ocupado_por/desde/visto` en `tqt_resistencia_banco`; endpoints `/api/pruebas-auto/banco/tomar` y `/banco/liberar`. Pruebas: 4 casos nuevos en `tests/test_pruebas_auto.py` (14 en total).
- **Diagrama (`/monitor#/diagrama`): rediseño** con las skills de frontend (`sec_diagrama.css/js`, `diagrama_svg.js`; datos y lógica intactos): el esquema SVG sigue el tema claro/oscuro con textos más grandes y contorno en cada cable para que negro/blanco se vean en ambos temas; selección, hover y foco evidentes; selector HW segmentado, búsqueda con icono y barra de progreso de revisión; vistas como pestañas; lista de conexiones compacta con chip de estado; ficha con datos en filas; tabla AK7V y comparación con chips; estados de carga (esqueleto) y vacíos con acción; objetivos táctiles de 44 px y prefers-reduced-motion. 7 pruebas Node del diagrama en verde.

## v1.4.51 — 2026-10-27
- Número 1.4.50 sin usar (se saltó a pedido del usuario). Antes de numerar se publicó como «v1.4.xx» y se desplegó en `b7e9554` con APP_VERSION 1.4.49.
- **Portal `/inicio`: luna «Pruebas automáticas» en el planeta Escáner TQT.** Los módulos admiten `lunas` en `app/modulos.py` (hasta 3 por planeta). La luna orbita su estrella en una elipse de 48×16 px (14 s por vuelta), pasa por delante abajo y por detrás arriba (más tenue), y se detiene al pasar el cursor sobre el planeta. Sin movimiento con `prefers-reduced-motion`; en modo lista (móvil) aparece como etiqueta bajo la tarjeta. La luna es un enlace a su submódulo.
- **Diseño de la luna**: esfera de 14 px con luz, terminador y cráteres, halo del color del planeta; órbita que se desvanece por detrás; escala de profundidad (más grande delante, más chica detrás); etiqueta sólida con icono de ciclo unida a la luna por un trazo; resalta al pasar el cursor por la luna o su planeta. El nombre de la luna solo aparece con el cursor encima de ella (o con foco de teclado); toda la luna es el enlace y frena la órbita sin abrir la ficha del planeta. En móvil (lista) el nombre sigue visible.
- **Pruebas automáticas (`/pruebas-automaticas`)**: campañas de resistencia de firmware sobre Pruebas TQT para dejar tarjetas armadas probándose en un banco fijo (la Raspberry de la DYMO). Cada campaña repite N veces la MISMA secuencia de 14 etapas (cada ciclo es una ejecución normal de `tqt_test_runs` con su reporte y LOG). El servidor encadena los ciclos dentro del `claim` del agente (`services/pruebas_auto.programar`): solo con la estación libre, puerto serie conectado y la pausa cumplida. Un ciclo interrumpido o no verificado detiene la campaña (exige revisión física); un fallido la detiene si se pidió. No libera tarjetas ni cambia su estado de fabricación. Tablas `tqt_resistencia` y `tqt_resistencia_ciclos`; API `/api/pruebas-auto` (campañas, acciones pausar/reanudar/detener y búsqueda de tarjetas armadas).
- **Agente de Pruebas TQT en Linux**: `iniciar.sh` (venv + pyserial/bleak, segundo plano), candado de instancia única con `fcntl`, y `serial_port` opcional en `config.json` para conectarse solo al puerto de la R1 y reintentar cada 10 s. El instalador acepta `puerto_serie` (`/dev/...` o `COMn`). `*.sh` con fin de línea LF en `.gitattributes`.
- **Dirigido a la Raspberry (Linux), en 5 pasos** (`/pruebas-automaticas`): 1) agente: «Descargar agente» crea la credencial y la fija como EL banco (`tqt_resistencia_banco`; reinstalar se bloquea con una campaña activa o pausada); 2) Raspberry: en línea, última señal, equipo, sistema y versión del agente; 3) puerto serie: lista los USB de la Raspberry con su ruta estable `/dev/serial/by-id/…` y descripción, Conectar/Desconectar (comandos normales de Pruebas TQT); el agente recuerda el puerto (`puerto_serie.txt`) y se reconecta solo tras reinicio o desconexión, y olvida al desconectar a mano; 4) campaña sin elegir banco; 5) seguimiento, LOG por ciclo y de toda la campaña en `.txt`, y log del agente: «Traer log» pide la cola de `agent.log` (256 KB) que el agente sube en su siguiente `claim` (`/api/stm32/agent/tests/agent-log`), con visor y descarga `.txt`. Modo claro/oscuro (preferencia `tqt.tema` de Escáner TQT) y versión visible en la cabecera.
- **Agente: USB desconectado.** Al quitar el USB de la R1, el hilo de lectura se detenía pero pyserial seguía marcando el puerto abierto: el agente no se reconectaba y la web lo daba por listo (el servidor podía encolar ciclos que fallarían). Ahora `serial_alive()` lo detecta, cierra el puerto, informa «sin puerto» y se reconecta solo al puerto recordado. `agent.log` empieza con una línea de arranque (versión, equipo, sistema y servidor). Pruebas: `station/test_station/tests/test_agente_linux.py` (4 casos).
- **Caché de JS/CSS sin subir versión.** El `?v=` de los estáticos ahora es `<APP_VERSION>.<huella de 8 hex del contenido>`: cambia con cada archivo aunque no suba la versión. Antes, con la «v1.4.51», el navegador (caché de 4 h) seguía con el `inicio.js` anterior y la luna no se veía en producción hasta forzar la recarga. `test_version_estaticos` comprueba el formato nuevo.
- Pruebas: `tests/test_pruebas_auto.py` (10 casos; antes 7: ciclos completos, falla con y sin detener, interrupción, sin puerto/pausa, una campaña por estación, confirmación física).

## v1.4.49 — 2026-10-27
- Nueva sección «Diagrama» debajo de Comandos, integrada en la consola con sus fuentes, temas, cabecera y navegación. Consulta disponible también para las cuentas de consulta.
- Referencia HW20/HW30: selección de grupos y conexiones, búsqueda, ficha del cable, esquema interactivo, láminas originales ampliables, comparación de versiones y tabla AK7V. Conserva datos e imágenes del HTML aportado y su trazabilidad.
- Revisión personal por hardware, guardada en este navegador y exportable a JSON. No programa hardware ni escribe resultados en el historial de pruebas de producción.

## v1.4.48 — 2026-10-27
- Programación STM32 R1/R3: el panel de la última grabación verificada pasa a naranja si su FW es anterior al último aprobado para ese HW. Una grabación verificada ya no implica que el firmware esté actualizado.
- Lista y panel comparten la comparación de versiones; se muestran el aviso «Desactualizada» y las versiones instalada/vigente. Cambiar el firmware a programar no modifica el estado registrado. Beta y otro hardware no determinan la vigencia; sin catálogo confirmado no se asegura que esté actualizada.

## v1.4.47 — 2026-10-27
- Cierre de mantenimiento sobre `main` 1.4.46: las mejoras de agentes ya estaban integradas; se conserva la cuenta web asociada al agente, el actor real de cada operación, el botón de borrado seguro y los historiales.
- Verificado el retiro previo de 20 agentes físicos en el servidor. Se completó la limpieza pendiente de esta laptop: cuatro procesos detenidos, seis arranques automáticos retirados y siete carpetas conservadas en respaldo privado local, fuera de Git y memoria.
- Alinea versión visible, README, prueba de versión y documentación del estado real. Conserva lotes persistentes, Comandos, firmware beta y todos los datos de inventario; no programa hardware ni aprueba firmware.

## v1.4.46 — 2026-10-27
- Actualización de continuidad sobre `main` 1.4.45: conserva las integraciones de Comandos, lote persistente, catálogo beta/aprobado, selección fija de agentes y estado histórico de programación STM32.
- Alinea la versión del servidor, el README y la prueba de versión visible. Registra el estado real del despliegue y los pendientes vigentes en la memoria del proyecto.
- No cambia firmware ni aprueba imágenes beta; las pruebas físicas pendientes continúan pendientes.

## v1.4.45 — 2026-10-26
- Une las dos versiones que salieron como 1.4.44: la de `main` (`3ac4fdd`: README nuevo y lote persistente, descrita abajo) y la de `codex/gestionar-agentes-20261026` (`9eda711`, ya desplegada, más el arreglo `0ca9d86`). No cambia funciones: junta ambas para que producción avance por fast-forward desde `9eda711`.
- **Agentes de programación (de `codex/gestionar-agentes-20261026`):** retiro seguro de agentes y la cuenta web queda identificada (Programación STM32, `station/agent.py`, `station/test_station/agent.py`; detalle en docs/AGENTES_USUARIO_Y_BORRADO.md). `0ca9d86`: la migración que revoca estaciones es segura mientras los agentes consultan.
- `test_station_removal`: cierra sus conexiones SQLite (`contextlib.closing`). `with sqlite3.connect()` solo confirma; en Windows la conexión abierta impedía borrar la carpeta temporal y la prueba fallaba (en Linux pasaba).

## v1.4.44 — 2026-10-26 (main)
- **El lote elegido ya no se pierde:** en la consola (`/monitor`) el lote que eliges en la cabecera o con «Ver» vivía solo en la página; al recargar, o al abrir Etiquetas DYMO o Administración, volvía al lote activo (el más reciente). Ahora se recuerda en el navegador (`localStorage` `tqt.lote.vista`): la consola abre en ese lote, `/dymo` carga sus tarjetas y lo preselecciona en R3, y en `/admin` la lista de Tarjetas empieza en él. Cambiarlo en DYMO (R3) o en Admin (Tarjetas) también lo recuerda. Si el lote se borra, vuelve al activo. «Usar este lote» no cambia: sigue fijando el lote de tu cuenta, donde queda lo que recibes. «Vaciar lote» en Admin sigue proponiendo el lote activo.
- Une `main` (README nuevo y este cambio, publicado antes en `main` como «1.4.42», `77cabc0`) con la rama desplegada `codex/stm32-estado-actual-20261026` (1.4.42–1.4.43 de STM32). El número 1.4.42 de `main` chocaba con el de STM32, por eso este cambio queda como 1.4.44. La rama `codex/gestionar-agentes-20261026` no va incluida.
- La prueba de versión se había quedado en 1.4.39; ahora comprueba 1.4.44.

## v1.4.43 — 2026-10-26
- Programación STM32 R1/R3 separa los datos preparados (izquierda) del estado histórico independiente (derecha). Cambiar el firmware elegido no cambia el instalado/registrado.
- Nuevo endpoint de estado por PCB con última programación verificada por lectura, UID, identidad archivada y fecha, o inventario claramente indicado si no hay lectura. Nunca se infiere un firmware desde el selector.
- Un intento posterior sin verificar advierte que el contenido actual no está confirmado; se conserva el registro histórico. No se realizan lecturas físicas automáticas.

## v1.4.42 — 2026-10-26
- Programación STM32 R1/R3: selector de agente visible y elección persistida en el navegador. La desconexión o desaparición del agente fijado no selecciona otro ni borra la preferencia.
- Misma IP es solo información de red, sin selección automática. R1/R3 comparten una elección explícita; el nombre del instalador se identifica como registro de agente nuevo.
- Respuestas obsoletas se descartan y la estación de un trabajo permanece fija para programación y cancelación. Se conservan beta4.4 y estable predeterminado4.3.

## v1.4.41 — 2026-10-26
- Catálogo STM32 R1/R3 con imágenes nuevas beta, selección manual para banco y promoción explícita por administrador con evidencia. Predeterminado y vigencia usan solo aprobadas; una grabación correcta no promociona el firmware.
- Datos antiguos conservan estado aprobado; duplicados, hash y trabajos en curso mantienen su identidad. Correcciones FW4.4 y evidencia documentadas en FIRMWARE_BETA_STM32.md.
- Integra también la mejora de presencia de agentes ya desplegada en 1.4.40.

## v1.4.40 — 2026-10-26
- **Menos escrituras en la microSD por los agentes Windows:** los sondeos `/api/stm32/agent/claim`, `/ble/claim` y `/r2/claim` llegan ~9 veces por segundo entre todas las laptops y cada uno reescribía la presencia (`stm32_stations.last_seen`, `r2_agent_presence`). Ahora solo se reescribe si tiene más de 5 s (o si cambia la disponibilidad R2). La ventana «en línea» sigue en 20 s, así que la web ve igual a las estaciones; baja el desgaste de la SD y los `database is locked`.

## v1.4.39 — 2026-10-26
- **Manual de usuario interactivo** en `/documentacion/manual` (enlaces «Manual», «Abrir el manual» y «Ver guía» en cada proyecto de Documentación TEAM HW). Diez guías con capturas reales marcadas, pasos, ficha técnica, problemas frecuentes y buscador: Primeros pasos, Cuentas y permisos, Escáner TQT, TPMS, Skudo AntiJammer, SpeedLocker, Skudo Sigfox, Caiquén, Costos y Materiales e Impresora. Cada guía es un JSON en `static/documentacion/guias/` (índice en `indice.json`) y sus capturas van en `static/documentacion/capturas/<guía>/`.
- **Tema claro y oscuro en el manual:** botón sol/luna en la barra; sin elección sigue al sistema y la recuerda en este navegador. Celular revisado a 390 y 320 px (barra compacta, botones de pasos, URLs largas y globos de marcas ya no ensanchan la página).
- **Portada con fondo de PCB:** la ciudad de fondo (hero y ventana) se reemplaza por una placa de circuito con pistas y chips iluminados en rosa, naranja y violeta (`img/pcb-hero.jpg`, `img/pcb-detalle.jpg`).
- **Textos de la portada pasan de ciudad a PCB:** «La placa», «EXPLORE THE BOARD», «Una placa que nunca se apaga», «Siete circuitos. Una sola placa.», «La placa te espera» y cada proyecto es un «Circuito» (antes «Distrito»). El ícono del módulo en el portal pasa de edificios a chip. Guía Primeros pasos actualizada con captura nueva.
- **Documentación TEAM HW es pública:** `/documentacion`, `/documentacion/manual` y `/static/documentacion/` se abren sin iniciar sesión (el portal entra directo, `/api/modulos` la marca `publico`). Todo lo demás sigue pidiendo sesión. Revisión de seguridad del frontend: sin contraseñas, claves, tokens ni correos reales escritos en el código (solo ejemplos `@demo.mx` y `192.168.x.x`); los tokens de sesión solo existen en el navegador del usuario.
- **Seguridad:** una ruta con `..` o `\` (también codificada: `%2e%2e`, `%2f`, `%5c`) ya no puede salir de una carpeta pública; antes `/static/css/../js/x.js` permitía leer cualquier archivo de `/static` sin sesión. Ahora responde 404.
- **Manual en Markdown:** `python scripts/generar_manual_md.py` genera `docs/manual/*.md` (una por guía + índice) y borra las de guías eliminadas. `tests/test_manual_guias.py` falla si un módulo no tiene guía, si una guía cita una captura inexistente o si los .md no están al día.

## v1.4.38 — 2026-10-23
- **Nuevo módulo Documentación TEAM HW** (rosa #FF2E88, `/documentacion`): presentación cinematográfica de los proyectos de la Plataforma I+D, estilo página promocional de videojuego AAA con identidad propia. Hero «NEON CITY» letra por letra con «EXPLORE THE CITY», parallax con ratón y scroll, cifras animadas, ventana que se abre, mapa de los 7 distritos que se desliza en horizontal, un capítulo por proyecto (foto que se abre, texto que se arma, aura del color del módulo, botón «Abrir» y estado real desde /api/modulos), cinta de nombres y botón magnético que entra a la plataforma. GSAP 3.12.5 + ScrollTrigger servidos desde `/static/documentacion/vendor`; fotos de Unsplash. Respeta «reducir movimiento».
- **Órbitas del portal más realistas:** una órbita por módulo, las interiores giran más rápido (3.ª ley de Kepler), profundidad por inclinación (detrás del núcleo la estrella es más chica y tenue, el trazo de la órbita se desvanece por detrás) y la etiqueta que queda atrás se atenúa al cruzarse.
- **Acceso de Caiquén rediseñado:** ya no usa la escena de radio de Sigfox. Ahora muestra un tractocamión en ruta con el lector conectado al puerto de diagnóstico J1939, datos del motor en vivo (RPM, km/h, temperatura, diésel, códigos de falla) y la traza del bus CAN; logotipo de camión también en la consola.
- **Colores:** Impresora pasa de sello bermellón a gris grafito (acento #4A4E5C en claro, plata #B8B8C8 en oscuro). Caiquén pasa de azul acero a **rojo #EF4444** (planeta del portal y todo su módulo, con neutros de tinte rojo). En el portal ahora se lee «Caiquén» con acento.

## v1.4.37 — 2026-10-23
- **Nuevo módulo Caiquén** (azul acero #6C9BD9) en /caiquen y /caiquen/acceso, clon de Skudo Sigfox: recibir, programar, consultar, inventario, lotes, movimientos, Excel, botón de escaneo con celular, **Materiales** y **Costos** (una tarjeta por QR). API /api/caiquen y tablas propias.
- QR PROVISIONAL `CQ-0001` → `CQ-V1-0001` (acepta también `CAIQUEN-…`/`CAIQUÉN-…`). Los seis módulos se rechazan entre sí.

## v1.4.36 — 2026-10-23
- **Costos y Materiales también en TPMS y SpeedLocker** (pestañas «Materiales» y «Costos»; en celular, dentro de «Más»), con el mismo motor de AntiJammer y Sigfox: cotizador propio por módulo, una sola tarjeta por QR e inventario que descuenta al programar cada placa (tras «Activar inventario»).

## v1.4.35 — 2026-10-23
- **Inventario de materiales en Skudo AntiJammer y Skudo Sigfox** (pestaña «Materiales»; en celular, dentro de «Más»), con el criterio de Inventario TQTR: existencias = entradas − salidas − consumo, stock mínimo por material y «tarjetas posibles» con lo disponible (manda el material más escaso).
- **Cada placa programada descuenta** la lista de materiales de su tarjeta (la de Costos). Desprogramar o eliminar la placa devuelve el material; reprogramar lo vuelve a descontar sin duplicar. El consumo guarda la cantidad del momento.
- **Preparado sin inventario:** el descuento empieza al pulsar «Activar inventario» (fecha desde la que cuentan las placas; las anteriores no descuentan). Antes de eso la lista de materiales ya aparece con existencias en cero.
- AntiJammer: cada QR es una tarjeta RX o TX; las placas programadas sin tarjeta aparecen «por asignar» (botones RX/TX, por placa o todas) y al corregir RX↔TX se rehace el consumo.
- Entradas, salidas y ajustes (+/−) con nota y operador, eliminables por error; historial de movimientos y de consumo por placa. API `/api/<modulo>/materiales` (tablas `costeo_movimientos`, `costeo_consumos`, `costeo_pcb_tarjeta`, `costeo_minimos`).

## v1.4.34 — 2026-10-23
- **Costos por módulo (cotizador dentro de su módulo):** nueva pestaña «Costos» en Skudo AntiJammer y Skudo Sigfox (en celular, dentro de «Más»). Un solo motor para todos los módulos (`app/services/costeo.py`, `app/routers/costeo.py`, `js/costeo.js`, `css/costeo.css`) con tablas `costeo_componentes` / `costeo_meta` y columna `modulo`: cada proyecto tiene sus propios materiales y su propio tipo de cambio.
- Costo **por tarjeta** (cada QR es una tarjeta): AntiJammer RX y TX + equipo completo; Sigfox una tarjeta. Los costos **recurrentes** (licencia Sigfox anual) se muestran aparte y no suman a producción.
- **Importar Excel** del cotizador (hoja «Componentes»; proveedores y tipo de cambio desde «Dashboard de costos»; las filas «RX y TX» se reparten entre las dos tarjetas) y **Descargar cotizador** con fórmulas vivas. Alta, edición y baja de materiales; el consultor solo lee. API `/api/antijammer/costos` y `/api/sigfox/costos`.
- Para agregar costos a otro módulo basta con añadirlo a `costeo.MODULOS_COSTEO` y enganchar la pestaña en su HTML.

## v1.4.33 — 2026-10-22
- **Nuevo módulo Skudo Sigfox** (morado #A855F7), disponible en el portal: consola en `/sigfox` y acceso propio en `/sigfox/acceso`, clon de SpeedLocker (pestañas, filtros, operaciones en masa, movimientos, Excel `SkudoSigfox_placas_AAAAMMDD.xlsx` y botón de escaneo). API `/api/sigfox/*` (misma forma que `/api/speedlocker/*`) y tablas propias `sigfox_pcb` / `sigfox_eventos`.
- **QR de placa (provisional, falta foto del real):** `SF-0001` / `SF_0001` se registra como `SF-V1-0001` (sin versión = V1, `models.VERSION_SIGFOX`); acepta también `SKUDO-SIGFOX-…`, `SIGFOX-…`, espacios, minúsculas, prefijo PCB y solo la serie.
- Escáner TQT, TPMS, Skudo AntiJammer y SpeedLocker **rechazan** placas Sigfox con aviso para registrarlas en su módulo; Sigfox rechaza las de los cuatro.

## v1.4.32 — 2026-10-22
- **Nuevo módulo SpeedLocker** (azul celeste #38BDF8), disponible en el portal: consola en `/speedlocker` y acceso propio en `/speedlocker/acceso`, clon de Skudo AntiJammer (pestañas, filtros, operaciones en masa, movimientos, Excel `SpeedLocker_placas_AAAAMMDD.xlsx` y botón de escaneo). API `/api/speedlocker/*` (misma forma que `/api/antijammer/*`) y tablas propias `speedlocker_pcb` / `speedlocker_eventos`.
- **QR de placa:** el real es `SL-0024` y se registra como `SL-V2-0024` (la placa es hardware V2.0; sin versión en el QR = V2); acepta también `SL_0001`, `SPEEDLOCKER-…`, espacios, minúsculas, prefijo PCB y solo la serie.
- Escáner TQT, TPMS y Skudo AntiJammer **rechazan** placas SpeedLocker con aviso para registrarlas en su módulo; SpeedLocker rechaza las de TQT, TPMS y AntiJammer.

## v1.4.31 — 2026-10-22
- **Nuevo módulo Skudo AntiJammer** (verde #39FF14), disponible en el portal: consola en `/antijammer` y acceso propio en `/antijammer/acceso`, con las mismas pestañas, filtros, operaciones en masa, movimientos, exportación a Excel y botón de escaneo que TPMS. API `/api/antijammer/*` (misma forma que `/api/tpms/*`) y tablas propias `antijammer_pcb` / `antijammer_eventos`.
- **QR de placa:** el real es `SJ_0052` (serigrafía «ST - SJ») y se registra como `SJ-V1-0052`; tolera guiones, espacios, minúsculas y solo la serie. Escáner TQT y TPMS lo rechazan.
- Escáner TQT y TPMS **rechazan** placas Skudo AntiJammer con un aviso para registrarlas en su módulo.

## v1.4.30 — 2026-10-22
- **TPMS con «Botón de escaneo»** en la cabecera, igual que en la consola de Escáner TQT: muestra un QR para vincular el celular (/escaner) y cada lectura llega a la pestaña abierta. En **Recibir** registra la placa y en **Consultar** abre su ficha; desde otras pestañas (o con rol de consulta en Recibir) se abre en Consultar. El celular ve la respuesta («TPMS-V1-0004 · registrada», «no está registrada»…). Usa la misma API de vinculación `/api/escaner/*`, con respaldo por HTTP si se cae el WebSocket.

## v1.4.29 — 2026-10-21

- Corrige los errores intermitentes "database is locked" (500) al consultar o recibir en TPMS. `tpms._asegurar()`
  corre en cada petición y hacía lectura + UPDATE en un BEGIN diferido; con los agentes escribiendo ~9 veces por
  segundo, SQLite rechazaba la escritura al instante (sin esperar busy_timeout). Ahora usa BEGIN IMMEDIATE y espera.

## v1.4.28 — 2026-10-21
- **TPMS muestra su versión** en el pie de página («TPMS · Plataforma I+D · v1.4.28»).
- **TPMS con pestañas como Escáner TQT:** Recibir · Programar · Consultar · Inventario (barra inferior en celular, riel lateral en PC), con el estilo naranja de TPMS. No hay Emparejar ni MAC: cada placa TPMS es una sola tarjeta con hardware y firmware.
  - **Recibir:** escaneo o serie a mano, lote por dispositivo y contador de recibidas hoy.
  - **Programar:** escanea o teclea la placa y asigna el firmware (se recuerda el último); en modo lote guarda sin confirmar; «Marcar falla».
  - **Consultar:** ficha con hardware, firmware, estado, lote, fechas, quién la registró e historial.
  - **Inventario:** filtros por búsqueda, estado, hardware, firmware (incluye «sin firmware») y lote, con conteos; selección múltiple con firmware/hardware/lote/estado/eliminar en masa; editar y alta manual.
  - Una sola cámara compartida entre pestañas. El consultor ve todo, sin acciones de escritura.
  - **Consola en PC como la de Escáner TQT:** riel lateral con Operación (Dashboard, Recibir, Programar, Consultar) y Gestión (Inventario, Lotes, Movimientos, Excel); en celular, «Más» abre Dashboard, Lotes, Movimientos y Excel. Dashboard: cuadros por estado, recibidas hoy, actividad de 14 días, reparto por hardware y firmware y últimos movimientos (cada cifra abre Inventario filtrado). Lotes con conteos por estado y renombrar; Movimientos con filtros y páginas; Excel exporta las placas con los filtros de Inventario más los movimientos.
- **API TPMS:** `/api/tpms/pcb` (filtros), `/pcb/manual`, `/pcb/por-codigo`, `/pcb/{id}` (editar/eliminar), `/pcb/{id}/firmware`, `/pcb/masa` (todo o nada), `/resumen`, `/eventos`, `/lotes`, `/lotes/renombrar` y `/exportar` (xlsx). Historial propio (`tpms_eventos`): nada de TPMS cuenta en los tableros de Escáner TQT. La tabla `tpms_pcb` se amplía sola con firmware, estado y nota.

## v1.4.27 — 2026-10-21
- **Módulo TPMS disponible:** nueva identidad naranja, inicio de sesión propio en `/tpms/acceso` (misma cuenta que el resto de la plataforma) y página `/tpms` que por ahora es una ventana de escaneo de QR con cámara, entrada manual e historial de la sesión. Los permisos por módulo y las invitaciones ya lo incluían.
- **Placas TPMS por QR:** `/tpms` registra cada placa (tabla propia `tpms_pcb`: versión, serie, lote de texto libre, quién y cuándo) y avisa si ya estaba. Las PCB TPMS V1 traen por error la plantilla de la R3 Timer con guiones (`PCB_TQT-R3_V2_0_TIMER-0004`) y se registran como **TPMS-V1-0004**; también se acepta el formato propio `TPMS_V1_0004` y, a mano, solo la serie. La R3 Timer real (`PCB_TQT_R3_V2_0_TIMER_0073`, con guiones bajos; hay dos en producción) sigue siendo de Escáner TQT.
- **Escáner TQT rechaza las placas TPMS:** Recibir muestra «Placa TPMS: regístrala en el módulo TPMS» y no ofrece «¿Qué placa es?», para que no entren como R3 V20. Las placas TPMS no escriben en los eventos de Escáner TQT, así que no cuentan en sus tableros.
- **Escáner TQT — ya no se queda el JS viejo tras desplegar:** las páginas ponían `?v=` a mano en sus scripts y algunos llevaban meses sin cambiar (Inventario PCB seguía en `?v=1352`), así que Cloudflare/el navegador servían la versión anterior: por eso el filtro de hardware seguía mostrando «[object HTMLOptionElement]» y pocas versiones. Ahora el servidor sirve cada JS/CSS con la versión actual de la app.
- **Lotes cuentan sus placas:** la lista de lotes (consola, hoja de lotes y sección Lotes) muestra «N tarjetas · M placas»; antes un lote al que se movieron placas sueltas aparecía vacío porque solo contaba tarjetas. «Mover a lote» refresca el conteo al momento.

## v1.4.26 — 2026-10-21
- **Inventario PCB — filtros corregidos:** el filtro de hardware mostraba «[object HTMLOptionElement]» y no se podía usar (lo mismo pasaba con el de lote). Ahora dice «Todas las versiones de hardware» y cada opción lleva su conteo («Hardware V10 · 24»); el de lote muestra solo los lotes que tienen placas, también con conteo.
- **Selección coherente con los filtros:** al filtrar se quitan de la selección las placas que dejan de verse, así «Cambiar hardware», «Mover a lote» y «Eliminar» actúan solo sobre lo que está en pantalla.

## v1.4.25 — 2026-10-21
- **Inventario PCB — «Mover a lote»:** con una o varias placas seleccionadas se elige el lote destino. Las sueltas cambian de lote; si alguna está montada en una tarjeta de otro lote, la hoja lo avisa y solo se mueve marcando «Mover también esas tarjetas completas» (sus 3 placas y sus pruebas). Si el destino ya tiene una tarjeta con ese número no se mueve nada. Queda en la bitácora como «Placas o tarjetas movidas de lote» (evento único `LOTE_MOVIDO`).
- **Inventario PCB — filtro y columna «Lote»:** lote en el que se recibió cada placa («Sin lote» = recibidas antes de v1.4.24).
- **Cualquier cuenta elige su lote:** «Usar este lote» ya no es solo para administradores (excepto consultor); los textos dicen que el lote es propio de la cuenta.
- **Recibir muestra el lote:** chip «Lote …» junto a la versión; abre la misma hoja de lotes del encabezado.

## v1.4.24 — 2026-10-21
- **Cada usuario trabaja en su lote:** elegir o crear un lote ya no cambia el lote de los demás. La elección se guarda por cuenta; quien no ha elegido uno sigue en el lote general, que solo cambia sin sesión (tareas internas) o si aún no había ninguno activo. «Activo» en la lista de lotes es el lote propio, y el escritorio ya no anuncia «Cambió el lote activo» por el cambio de otro usuario.
- **Las placas recibidas guardan su lote:** cada alta en Recibir (QR o sin QR) registra el lote del usuario (`pcb_inventario.lote_id`, nueva columna que se agrega sola; las anteriores quedan sin lote). `GET /api/pcb?lote_id=` lista las recibidas en un lote. El emparejado sigue usando todas las disponibles (también las sobrantes de otros lotes).
- **Lote especial en todos los Android:** al tocar el botón, la página sube a la cámara, sale el aviso «Escanea una placa del lote nuevo» y se reinicia la cámara si estaba detenida. Además se olvida lo ya visto, así el QR que sigue en cuadro (el que dio «Código no reconocido») se toma como muestra; antes el escáner lo ignoraba mientras no saliera del cuadro.

## v1.4.23 — 2026-10-21
- **Lote especial con placa de muestra:** al tocar «Lote especial» la cámara pide «Escanea una placa del lote». Con esa lectura se abre la hoja con la vista previa («Leído TQT_R2_0008 → TQT-R2-V10-0008»), versión y tipo editables; «Activar y registrar» deja registrada la muestra y las siguientes placas del lote entran solas. Tocar el botón otra vez mientras espera abre la configuración sin escanear.

## v1.4.22 — 2026-10-21
- **Recibir — botón «Lote especial»:** para lotes cuyo QR no trae el formato TQT-R1-V30-0021. Se elige la versión del lote (V10 por defecto) y el tipo («Del QR»: R1/R2/R3 o Timer = R3; o fijo si el QR solo trae el número). Mientras está activo, cada QR se registra con su número y esa versión, sin preguntar «¿lote nuevo?». El botón muestra el modo activo y se desactiva desde el mismo botón.

## v1.4.21 — 2026-10-21
- **Recibir acepta los QR de las primeras placas:** `TQT_R2_0008` (sin versión) se registra como V10 y `TQT_Timer_0033` como R3 (Timer = R3). Mismo patrón en el celular y en el servidor; también lo usa la captura de MAC. Una «V» mal escrita (`V-`, `V3A`) sigue siendo inválida.
- **«¿Qué placa es?» para formatos desconocidos:** si un QR no se reconoce pero trae un número, en lugar de solo «Código no reconocido» se ofrece registrarla eligiendo R1, R2 o R3 (con la versión de la recepción actual). Cancelar no vuelve a preguntar por ese mismo código.

## v1.4.20 — 2026-10-21
- **Estado de programación correcto para tarjetas programadas fuera de la app:** el firmware capturado a mano (en la placa o en la tarjeta) cuenta como programada. TQT R2 ya no exige evidencia Bluetooth para dejar de mostrar «Sin programar»: compara el FW guardado con el más reciente («Actualizada»/«Desactualizada»); la verificación BLE sigue registrándose aparte. Las listas de R1/R3 heredan el firmware de la tarjeta igual que Tarjetas.
- **TQT R2 con el mismo diseño que R1/R3:** tarjeta elegida arriba, botones (instalar, verificar, subir BIN/HEX) en una fila, avance y resultado debajo, después firmware, Bluetooth, monitor e instalación USB.
- **Pruebas TQT:** «Historial de la tarjeta seleccionada» pasa debajo de «Elige una tarjeta» y solo aparece cuando hay una tarjeta elegida. «Prueba automática» y el resultado de la ejecución quedan lado a lado.
- **TQT R2 al elegir tarjeta:** detalle en dos mitades como R1/R3 (datos: nombre, ID, MAC, HW, firmware | estado de programación); el aviso vacío dice «Elige una R2»; monitor serial e instalación USB solo aparecen con una tarjeta elegida.

## v1.4.19 — 2026-10-20
- **Programación R1/R3 — estatus en la lista:** cada tarjeta muestra «Sin programar», «Desactualizada» o «Actualizada» (FW guardado contra el más alto compatible con su HW), igual que en TQT R2.
- **Detalle más compacto:** los datos de la tarjeta van en pares (dos por fila) en la primera mitad y el estado de programación en la segunda; los botones de programar, ESP32, subir HEX y cancelar suben justo debajo.
- **Estación J-Link automática:** ya no hay menú de estaciones; se usa solo el dispositivo de esta PC que está conectado (el último usado si sigue en línea), con botón «Actualizar».
- **Programación R1/R3:** el avance y resultado de la programación aparece justo debajo de los botones.
- **Pruebas TQT más compacto:** «Elige una tarjeta» pasa arriba (buscador y botón en una línea, lista más densa); «Pruebas TQT» y «Puerto serial» van apilados en una columna sin espacio sobrante, con «Elegir puerto» y «Desconectar» en la misma fila; Bluetooth R1/R2 a la derecha. Los datos del inventario (R1, R2, R3) quedan junto a «Elige una tarjeta» y el historial bajo «Puerto serial»; la prueba automática usa todo el ancho.

## v1.4.18 — 2026-10-20
- **Etiqueta de activo en dos líneas:** QR a la izquierda y «ACT» arriba con el número (0000) abajo, más grande.
- **Exportar Excel** en Impresora (`GET /api/activos/exportar.xlsx`): exporta lo filtrado o la selección, con una columna por característica; disponible también para consultor.
- **Selección y eliminación en lote:** casillas en el libro de activos con barra de acciones (exportar, imprimir, eliminar). Eliminar pide la **contraseña del usuario** (`POST /api/activos/eliminar-lote`, mismo límite de intentos que el login), borra los activos con su historial y queda en la bitácora (`ACTIVOS_ELIMINADOS`). También «Eliminar este activo» desde la ficha.

## v1.4.17 — 2026-10-20
- **Inicio de sesión propio del módulo Impresora** (`/impresora/acceso`): al entrar a Impresora desde el portal sin sesión ya no se abre el login de Escáner TQT. Misma cuenta y misma lógica (`login.js`: cambio de contraseña y «¿Olvidaste tu contraseña?»), con la identidad de Impresora.
  - El catálogo de módulos indica la pantalla de acceso de cada uno (`login`); el middleware y el portal la usan, y al terminar se vuelve al módulo.
  - Si la sesión caduca o se cierra dentro de Impresora, se vuelve a su propio acceso (`accesoDelModulo` en `common.js`).

## v1.4.16 — 2026-10-20
- **Impresora con interfaz propia** («libro de activos»: papel y tinta / grafito, placas plateadas, sellos de estado, acento bermellón), distinta de la consola de Escáner TQT.
- **Etiqueta solo con «ACT 0000» y el QR** (QR y texto más grandes en el mismo formato 30334). El QR abre la ficha del activo con el celular.
- **Imprimir etiqueta** siempre visible en la ficha: va a la DYMO compartida (Raspberry) por la misma cola que Escáner TQT. Estado de la impresora en la cabecera (`GET /api/activos/impresora/estado`).
- **Imprimir lote**: modal con filtros por fecha de alta (hoy, ayer, un día, rango), «solo sin imprimir», departamento y búsqueda; selección con casillas (máx. 500), envío a la Raspberry y avance por etiqueta (`GET /api/activos/lote/estado`) con reintento de las fallidas, o descarga `.zip`.
- `GET /api/activos` acepta `desde`, `hasta`, `impresa` y `codigos`; `POST /api/activos/imprimir-lote` resuelve el lote por filtros en el servidor.

## v1.4.15 — 2026-10-20
- **Impresora: importar activos desde Excel.** Botón «Importar Excel» con vista previa por hoja (nuevos, a actualizar, omitidos con motivo) antes de aplicar; por defecto solo las filas marcadas en verde. Conserva el número de activo del Excel (ACT82 → ACT 0082), detecta el formato de cada hoja (incluida una con encabezados recorridos), repara acentos dañados y, si un activo aparece en varias hojas, toma la fila modificada más recientemente.
  - Tras importar: imprimir todas las etiquetas en la DYMO compartida (`POST /api/activos/imprimir-lote`) o descargarlas en `.zip` (`/api/activos/etiquetas.zip`).
  - Servicio `app/services/activos_import.py` y `POST /api/activos/importar` (vista previa / aplicar, solo `.xlsx`, máx. 10 MB). Script `scripts/importar_activos_excel.py` para cargas iniciales.
- Activos con **departamento** y **características** (asignado a, colaborador, descripción, procesador, RAM, disco, pantalla, fecha de revisión, comentarios, datos de baja…), visibles y editables en la ficha; filtro y búsqueda por departamento. La etiqueta agrega una línea «Departamento · S/N».
- Pruebas nuevas en `tests/test_activos_import.py`.

## v1.4.14 — 2026-10-20
- **Módulo Impresora (disponible): registro de activos con etiqueta DYMO y QR.** Pantalla `/impresora` con lista y ficha, alta/edición con número sugerido (ACT 0000) y catálogos, historial de eventos y filtros.
  - Etiqueta en el mismo formato que Escáner TQT (30334, 57×32 mm): QR con el enlace `/impresora?activo=ACT-0001` y «ACT 0001» con el nombre del activo. Impresión por DYMO compartida (Raspberry, tipo `activo`), DYMO Connect del equipo, descarga `.dymo` o desde el navegador (SVG).
  - Consulta con el celular: «Vincular celular» (mismo escáner remoto que TQT), lector USB y cámara del teléfono; el QR abierto con la cámara normal lleva directo a la ficha.
  - Backend `app/services/activos.py` y `app/routers/activos.py` (`/api/activos`, tablas `activos` y `activos_eventos` que se crean solas). Consultor en solo lectura.
- **Permiso por módulo de cada ruta** (`modulos.modulo_de_ruta`): las rutas de Impresora exigen ese módulo, las de la app TQT exigen Escáner TQT y las compartidas (celular escáner, WebSocket, sesión, scripts comunes) basta con tener algún módulo.
- **Invitaciones por correo desde el núcleo I+D** a módulos concretos: `POST /api/plataforma/invitaciones` (correo, rol y módulos), reenviar y cancelar. Sin SMTP configurado devuelve el enlace para compartirlo a mano. El correo ahora habla de la plataforma I+D y lista los módulos; al activar la cuenta se entra al portal.
- Pruebas nuevas: `tests/test_activos.py`, `tests/test_invitaciones_modulo.py`.

## v1.4.13 — 2026-10-20
- **El núcleo I+D pide el acceso de administrador.** El núcleo es siempre un botón: sin sesión, o con una cuenta que no es administrador, despliega ahí mismo «Acceso de administrador» (correo y contraseña); al entrar, el mismo panel se convierte en «Cuentas y módulos».
- Órbitas: una sola elipse fina por anillo (antes se dibujaban tres trazos sobre la misma trayectoria que vibraban al pasar el cursor); el hover ya no se activa sobre las órbitas.
- Móvil revisado con emulación de dispositivo (360/390/412 px): sin desborde horizontal, tarjetas de módulo opacas (las marcas del fondo se veían a través en tema claro) y la fila «Dar o quitar a todos» del panel de cuentas en una sola línea deslizable con su etiqueta.
- `POST /api/plataforma/entrar`: solo abre sesión si la cuenta es administrador (403 sin crear sesión para las demás; 409 si debe cambiar su contraseña primero; mismo límite de intentos que el login). `/inicio` marca el equipo (`tqt_cid`) igual que `/login`.

## v1.4.12 — 2026-10-20
- **Centro de control en el núcleo I+D.** Para los administradores, el núcleo del portal despliega ahí mismo el panel «Cuentas y módulos»: matriz de cuentas × módulos con casillas, rol por cuenta, «Todos» por cuenta y «Dar/Quitar a todos» por módulo, búsqueda y guardado inmediato. En móvil es una hoja inferior con tarjetas por cuenta.
- API nueva `app/routers/plataforma.py` (sesión normal, solo administradores): `GET /api/plataforma/cuentas`, `PATCH /api/plataforma/cuentas/{email}` (rol y/o módulos), `POST /api/plataforma/modulos/{id}/todos`. Cada cambio queda en el log (`USUARIO_MODULOS`, `MODULO_TODOS`). Sigue la regla de que siempre quede un administrador activo.
- Pruebas nuevas en `tests/test_plataforma_cuentas.py`.

## v1.4.11 — 2026-10-20
- **Plataforma I+D.** El portal y su cabecera ahora dicen «I+D» (TQT queda solo en el módulo Escáner TQT). Las conexiones de la constelación son arcos que siguen las órbitas (antes se veían cuadradas).
- **7 módulos:** Escáner TQT (disponible) y SpeedLocker, Skudo AntiJammer, TPMS, Skudo Sigfox, Caiquen e Impresora («Próximamente»). El catálogo vive en `app/modulos.py`.
- **Acceso por módulo.** Los administradores entran a todos; las cuentas general y consultor solo a los módulos asignados (columna nueva `usuarios.modulos`; las cuentas existentes conservan Escáner TQT). Sin Escáner TQT asignado, las páginas de la app vuelven al portal con aviso y la API responde 403 (`X-Acceso: modulo`). `/api/modulos` y `/api/auth/yo` informan los módulos de la sesión.
  - Administración › Cuentas: chips de módulos por cuenta y hoja para asignarlos (`PATCH /api/admin/usuarios/{email}` con `modulos`).
  - El portal muestra «Sin acceso» en los módulos no asignados, la cuenta con su rol y «Cerrar sesión».
- Vista móvil del portal revisada (lista de módulos, cabecera compacta, safe-area).
- Pruebas nuevas de acceso por módulo en `tests/test_portal_modulos.py`.

## v1.4.10 — 2026-10-20
- **Portal de módulos (`/inicio`).** Escáner TQT pasa a ser un módulo de la plataforma. El portal es una constelación: el núcleo TQT al centro y los módulos como estrellas en órbita (Escáner TQT disponible; Almacén, Calidad y Reportes «Próximamente»). Funciona con teclado y lector de pantalla, respeta `prefers-reduced-motion`, tiene tema claro/oscuro y en móvil muestra una lista.
  - Los módulos se definen en un solo lugar (`MODULOS` en `app/main.py`, servido en `GET /api/modulos`, público y de solo lectura). Agregar un módulo = agregar una entrada.
  - Sin sesión, `/` lleva al portal (antes iba al login); las demás páginas siguen yendo a `/login?next=…`. Con sesión, `/` funciona igual. Al entrar a Escáner TQT el portal consulta `/api/auth/yo`: sin sesión abre el login; con sesión va a `/`, que ya decide por rol y dispositivo.
  - Enlace «← Módulos» en el login, la consola y las pantallas móviles.
  - No cambia ninguna URL existente (QR impresos, agentes de Windows, DYMO compartida).
- Pruebas nuevas en `tests/test_portal_modulos.py`.

## v1.4.9 — 2026-10-19
- **DYMO compartida: la cola ya no se atora.** «Aprobada» se valida solo al encolar; antes el agente la volvía a validar al descargar el SVG y, si el operador ya había iniciado otra prueba TQT de la misma tarjeta (aún sin resultado), recibía 403 y la etiqueta no salía. El reporte de error de la Raspberry se rechazaba con 422 y el agente lo reintentaba para siempre sin pedir más trabajo, así que nada más se imprimía.
  - `Resultado` del agente es tolerante: acepta `null` en `detalle`/`cups_id`, recorta textos largos y toma un estado desconocido como «error» (queda en el log).
  - Los vencimientos (10 min) también corren en cada latido, no solo cuando el agente pide trabajo.
- Pruebas nuevas en `tests/test_dymo_remoto.py`.

## v1.4.8 — 2026-10-19
- **Auditoría de «programada»: un solo criterio en toda la app** (R1/R2 con MAC y firmware; R3 con firmware; valores con solo espacios no cuentan; el firmware puede venir heredado de la tarjeta `firmware_rN`, igual que la API).
  - Servidor: `_R1R2_PROGRAMADAS` vive en `db.py` y lo usan el consumo de materiales y el reporte por fecha. El reporte por fecha ya no cuenta como «programada» una tarjeta con solo MAC, solo firmware o solo la R3: exige R1+R2 programadas y que su MAC o firmware se haya guardado en el rango.
  - Frontend: `T.programada` con trim y nuevo `T.conFw` (firmware heredado), usado por `r1r2Programadas`, `tarjetaProgramada`, Tarjetas, Consultar (móvil) y la ficha rápida de la consola (antes estas dos no veían el firmware heredado). Pruebas TQT mostraba «Programada» con solo el firmware de la R1; ahora usa la regla común.
  - Programación STM32 y programación por lote ahora avisan a la tarjeta (WS `TARJETA_ACTUALIZADA`) como el resto de la programación.
- Caché de `common.js`, `sec_tarjetas.js`, `consultar.js`, `escritorio.js`, `sec_validacion.js` y `sec_resumen.js` a `?v=1480`. Pruebas `tests/test_programada_criterio.py`.

## v1.4.7 — 2026-10-19
- **Inventario TQTR: consumo de materiales por evento** (antes todo se descontaba al quedar la tarjeta «completa»):
  - Materiales de R1/R2: cuando la R1 y la R2 de la tarjeta quedan **programadas** (MAC + firmware, misma regla que la app).
  - Materiales de R3: cuando la **R3 se asigna** a su TQT.
  - Caja Quintalock/Translock, actuador y armado final: cuando se **coloca el gabinete** (ya no exige tarjeta completa).
  - Si el evento se quita (firmware borrado, R3 retirada, gabinete quitado, desemparejar/borrar), vuelven la caja y el actuador; lo demás queda como consumido. Al volver el evento se reactivan las mismas filas (sin duplicar). Lo marcado «no incluido» en Costos ya no se descuenta.
- El descuento ocurre al momento (`consumir_por_evento` tras cada aviso de tarjeta, programación STM32, programación por lote y disolver), además de la conciliación al abrir el inventario.
- Solo desde hoy: la migración `migr_consumo_146` deja en línea base (`inv_tqtr_consumo_base`) lo que ya cumplía un evento sin consumo registrado; lo ya descontado se conserva. Textos de Inventario › Consumo actualizados. Caché `sec_inventario_tqtr.js` a `?v=1470`.

## v1.4.6 — 2026-10-19
- **«Cable R3» automático:** al asignar una R3 a una TQT (emparejar, armar o cambiar placa), el servidor encola solo la etiqueta «TQT: 0000 / R3: 0000» en la DYMO compartida (Raspberry); funciona aunque se empareje desde el celular y sin páginas abiertas. Interruptor en Administración › Resumen (ajuste `dymo_cable_r3_auto`, apagado por defecto).
- Cada pareja TQT + R3 se imprime una vez (tabla `dymo_cable_r3_hechas`); al encender el interruptor, las tarjetas que ya tenían R3 se marcan como hechas. Si la R3 cambia, sale la etiqueta nueva. Sin DYMO compartida en línea no se encola: queda pendiente y se reintenta en la siguiente actualización de esa tarjeta (bitácora `CABLE_R3_AUTO` / `CABLE_R3_SIN_DYMO`). La consola avisa con el evento WS `CABLE_R3_AUTO`.
- Servicio `app/services/cable_r3_auto.py`, gancho en `_notificar_tarjeta` (inventario.py), `GET/PUT /api/admin/dymo/cable-r3-auto`. Caché `admin.js` y `escritorio.js` a `?v=1460`. Pruebas `tests/test_cable_r3_auto.py`.

## v1.4.5 — 2026-10-19
- **Etiquetas DYMO › «Cable R3»:** nueva zona junto a «Cable» con la etiqueta de cable de 57 × 32 mm que dice «TQT: 0000» arriba y «R3: 0000» abajo (misma franja izquierda y línea de doblez). Al emparejar una R3 con su R1/R2 (eventos WS `TARJETA_EMPAREJADA`/`TARJETA_ACTUALIZADA`), la tarjeta y su R3 se cargan solas; también hay lista de tarjetas con R3 del lote y, al escribir el número de tarjeta, la R3 se llena sola.
- Servidor: parámetro opcional `r3` en `/api/dymo/cable/xml|svg|archivo` y en la DYMO compartida (`/api/dymo/remoto`, tipo `cable` con `r3`). Sin `r3` la etiqueta de cable no cambia. Caché `dymo.js` a `?v=1450`.

## v1.4.4 — 2026-10-16
- **DYMO compartida (Raspberry Pi):** cualquier usuario imprime en la LabelWriter conectada a la Raspberry sin mover la etiquetadora. En Etiquetas DYMO aparece «DYMO compartida» en el selector de impresora (tarjeta, lote, escaneo, R3 y cable); en Pruebas TQT, «Imprimir etiquetas» la usa si se eligió o si la PC no tiene DYMO Connect. La web espera a que la Raspberry confirme «impresa».
- Servidor: cola `/api/dymo/remoto` (sesión) y agente `/api/dymo/remoto/agente/*` (token Bearer propio, solo conexiones salientes desde la Raspberry). Cada etiqueta se entrega una vez; lo no tomado en 10 min se cancela (no sale tarde) y lo tomado sin confirmar queda «desconocido» (nunca se reimprime solo). «Aprobada» conserva la regla de la última prueba TQT aprobada. Sin agente en línea con impresora lista, no se encola. Alta del agente: `python -m app.services.dymo_remoto "Raspberry DYMO"` en el contenedor (muestra el token una vez).
- SVG para imprimir: tarjeta sin contorno de vista previa, nuevo SVG de R3 y fuente de respaldo Inconsolata (Linux). Etiqueta de cable SVG: «TQT» y el número ya caben en la franja (antes se cortaban a 36 pt). Caché `dymo.js`, `dymo_remoto.js`, `dymo_imprimir.js` a `?v=1420` y `sec_validacion.js` a `?v=1440`.

## v1.4.3 — 2026-10-16
- Integra la versión real de producción 1.4.1 (76d71a1) con los ajustes locales 1.4.1/1.4.2 (8983d99), sin descartar ninguna corrección.
- Conserva liberación de COM tras salir de una prueba y desbloqueo de tarjetas con pestañas abandonadas de otro operador, además de Web Serial + puente BLE Windows por MAC y la distribución de Validación.
- Caché de validacion_web.js y sec_validacion.js a 1430. Producción permanece en 1.4.1; esta integración se publica en la rama de trabajo.

## v1.4.2 — 2026-10-16
- Validación mantiene Web Serial y recupera exclusivamente Bluetooth Windows/Bleak por MAC, con un puente BLE sin abrir el COM. Sustituye el cambio completo de modo de 1.4.1.
- Conexión automática R1/R2 por MAC de inventario y S29; admite nombres antiguos sin alterar firmware. Autorización por operador/estación, comandos de un solo uso y evidencia nativa autenticada.
- Prueba física TQT 0039 / COM7: 14/14 etapas aprobadas en 108,2 s, final abierto. Resultado aprobado con advertencias por 28/99 líneas seriales ilegibles excluidas de evidencia. Solo base local aislada; producción sin cambios.
- Ver docs/VALIDACION_142.md para operación, verificaciones y límites.

## v1.4.1 — 2026-10-16
- Pruebas TQT: encabezado en tres bloques, ON/OFF junto a cada conexión y selector de tarjetas con historial antes de R1/R2; selección numérica por Enter.
- Bluetooth del navegador admite alias de la misma identidad (guiones, guiones bajos y V3_0/V30), conserva permisos y rechaza ambigüedad u otra unidad.
- Opción local de Validación «Usar Windows por MAC» recupera el motor anterior pyserial/Bleak completo; requiere su agente. Conexión manual elige por MAC, no la primera tarjeta encontrada.
- ON/OFF serial directo exige S29 fresco y ambas MAC; no genera aprobaciones. Ver docs/VALIDACION_141.md para verificaciones y límites.

## v1.4.1 (producción) — 2026-10-16
- **Pruebas TQT (web):** salir de la sección con una prueba en curso ahora libera el puerto COM cuando la prueba termina (antes quedaba abierto y Programación no podía usarlo hasta recargar).
- **Pruebas TQT (web):** una prueba web abandonada (sin latido por más de 2 min) de otro operador ya no bloquea la tarjeta: al iniciar se marca interrumpida / no verificada. Caché `sec_validacion.js` a `?v=1410`.

## v1.4.0 — 2026-10-16
Pruebas TQT (`#/validacion`) pasan a correr en el navegador; el agente de Windows queda como respaldo. Pendiente de aceptación en el banco físico.
- **1. Banco fijo:** sin selector de banco ni confirmación repetida; pulsar «Iniciar» es la intención del operador. Contexto fijo «banco de pruebas · modo seguro» (en la ruta web lo fija el servidor; en la del agente el campo `banco` se envía pero el backend lo ignora).
- **2. 14 etapas fijas:** las 14 filas se ven desde el inicio con indicador a la izquierda, no se reordenan ni se borran; la que no se ejecuta queda con su motivo (cancelada / no verificada).
- **3. Resultado arriba:** Aprobada / Aprobada con advertencias / Fallida / No verificada / Cancelada, con contador x/14, MAC registradas, del firmware y observadas, duración, HW/FW e interfaz usada.
- **4. Tarjeta e historial a la derecha:** búsqueda/escaneo y el historial de la tarjeta junto a la prueba.
- **5. Serial directo:** nueva capa `serial_web.js` (`TQTSerial`: un propietario por puerto, lector incremental, cola de escritura, liberación de locks) y motor `validacion_web.js` (`TQTValWeb`) con las 14 etapas: 57600 8N1, ACK 180 ms, guardia 300 ms, barrera S29, PPON/POFF por Web Bluetooth. Reutiliza puertos/dispositivos autorizados; si falta permiso BLE pide un clic («Autorizar R1/R2 BLE»). Backend `/api/validacion/tqt/web/runs` (crear, eventos por lotes, identidad, resultado) con las mismas reglas de aprobación y cotejo que el agente; el historial existente sigue igual. En la ruta web, fuera de la prueba, el registro muestra el monitor RX del puerto.
- **6. HW/FW:** semáforo de vigencia del firmware leído contra `/api/firmware` (sin compatibilidad por HW todavía).
- **7 y 8. Imprimir etiquetas:** con la prueba Aprobada, un botón imprime la etiqueta vigente con la leyenda «Aprobada» y la etiqueta de cable con el número, sin salir de la sección (`dymo_imprimir.js`, endpoint `/api/dymo/cable/svg`). Sin DYMO Connect abre el cuadro de impresión del navegador. «Aprobada» solo aparece en este flujo.
- **9. Últimos ON/OFF por etapa**, **10. ON/OFF manuales por BLE** (R1 o R2 conectada) y **11. indicadores serial/Bluetooth** visibles en la vista.
- **12. Tarjeta distinta:** si la conectada no es la seleccionada se pide confirmar; al aceptar, la prueba continúa sin reiniciar y el resultado se guarda bajo la detectada (se registran selección, detectada y consentimiento).
- **Salir con prueba en curso:** cambiar de sección con una prueba web en curso pide confirmación (si se acepta, se cancela y queda no verificada); cerrar o recargar la pestaña también avisa.
- **C. Programación:** R1 y R3 usan la misma plantilla de estado que R2 (`prog_estado.js`). Matriz de comunicación en `docs/V140_MATRIZ_SERIAL.md`.
- **D. OTA R2:** el envío avanza por notificaciones BLE, sin bucle de espera con temporizador; aviso discreto de mantener la pestaña visible (si Chrome/Windows suspenden la página puede tardar más).
- **Limitaciones / pendiente:** en la ruta web no hay comandos seriales manuales (solo monitor RX y ON/OFF BLE). Web Bluetooth no expone la MAC BLE: el vínculo se acepta solo con evidencia S29, si no queda «no verificado». Solo Chrome/Edge de escritorio en HTTPS. Programación R2 aún no migra a `TQTSerial`; STM32 R1/R3 sigue por J-Link con el puente. La detección de cancelación de R1/R3 en la plantilla común no se probó con un trabajo real. Punto 13 (Skytec) sin ejecutar. Caché a `?v=1400`.
- **Correcciones de revisión:** «Aprobada» (`?aprobada=1` en SVG/XML/archivo) solo si la última prueba TQT de la tarjeta quedó «aprobado» (si no, 403). El puerto serial solo se reabre con Pruebas TQT montada y se libera al salir (no choca con Programación). La ruta web ya no recibe las MAC del inventario al crear la prueba (solo huellas SHA-256) y err=13/14 de R2 cuentan solo en S29 posteriores a la etapa 11; carrera de prueba activa y `serial_health` no numérico devuelven 400; interfaz «Navegador» por `origin`; aviso de mantener la pestaña visible (registra si se oculta); BLE sin listeners RX duplicados. Caché `validacion_web.js`, `sec_validacion.js`, `dymo_imprimir.js` a `?v=1401`.
- **Límite de confianza (ruta web):** el informe lo arma el navegador del operador autenticado; el servidor valida estructura, S29 crudas e inventario pero no observa el hardware, así que un cliente manipulado podría fabricar evidencia (queda `trust_note` en cada informe). Las MAC siguen visibles al operador por otras vistas del inventario.

## v1.3.94 — 2026-10-16
- **Etiquetas DYMO:** la hoja ya no muestra todo desplegado. Debajo de la conexión hay cuatro botones (Tarjetas · Escanear · R3 · Cable) y solo se ve la zona elegida; se recuerda la última en ese navegador. «Escanear» muestra cuántas etiquetas hay en la lista y, si llega un escaneo del celular, la página cambia sola a esa zona. Los avisos de impresión y la ampliación de la vista quedan fuera de las zonas (sirven para todas). Caché `dymo.js` a `?v=1394`.

## v1.3.93 — 2026-10-15
- **Etiquetas cable:** «TQT 0000» ya no va centrado en su mitad: queda en una franja de 13 mm pegada al borde izquierdo (lejos de la línea punteada), así al doblar no se recorre hacia el doblez. Vista previa igual.

## v1.3.92 — 2026-10-15
- **Etiquetas cable:** el texto queda «TQT» arriba y el número abajo (en vertical). Botón «/» para R1/R2 con número diferente: pide «Número R1» y «Número R2» y la etiqueta sale «TQT 0021/0034». La API acepta `numero=0021/0034`. Caché `dymo.js` a `?v=1392`.

## v1.3.91 — 2026-10-15
- **Etiquetas DYMO:** se quita el texto largo de ayuda; queda una línea de estado y el botón «Instalar DYMO en esta PC», que descarga `Instalar_DYMO_TQT.cmd` (instala DYMO Connect con winget, driver incluido, y abre la prueba del servicio; si no hay winget abre la página oficial). Sin DYMO Connect, «Imprimir» sigue usando el cuadro de impresión de Chrome.
- **Etiquetas cable:** la línea punteada central es un elemento propio de 0.5 mm (vista previa e impresión con Chrome) y en el XML de DYMO una imagen más ancha con trazo de 0.5 mm. Caché `dymo.js` a `?v=1391`.

## v1.3.90 — 2026-10-15
- **Etiquetas DYMO en cualquier laptop:** si la PC no tiene DYMO Connect (o Chrome no deja hablar con él), los botones de imprimir (tarjeta, lote, escaneo, R3 y cable) abren el cuadro de impresión de Chrome con las etiquetas a 57 × 32 mm, una por página y en una sola tanda; solo necesita el driver de la LabelWriter. Las tarjetas se marcan impresas al cerrar el cuadro. Con DYMO Connect se sigue imprimiendo directo.
- **Etiquetas cable:** línea punteada vertical al centro, impresa (referencia para pegar la etiqueta); también en la vista previa. Caché `dymo.js` a `?v=1390`.

## v1.3.89 — 2026-10-15
- **Etiquetas DYMO en laptops:** se quita el consejo de abrir `https://localhost:8443/dymo` (solo existe en el servidor). La ayuda detecta cuando Chrome bloquea el «Acceso a la red local» (sitio público → DYMO Connect en 127.0.0.1) y explica cómo permitirlo; los pasos de DYMO Connect y del certificado local quedan más claros y se ofrece «Descargar .label» como alternativa. Caché `dymo_connect.js`/`dymo.js` a `?v=1389`.

## v1.3.88 — 2026-10-15
- Base R2 4.0: reconoce varias compilaciones registradas para permitir cargas desde Arduino IDE sin invalidar la base fija anterior.
- Incluye grabador local repetitivo del BIN fijo, comprobación previa sin abrir puerto e instrucciones Arduino. Corrige cabeceras de versión y eFuses en las fuentes, sin cambiar la lógica ni los BIN ya probados.

## v1.3.87 — 2026-10-15
- Integra la versión desplegada 1.3.84: conserva etiquetas de cable DYMO, terminal única y optimizaciones J-Link.
- R2: base genérica 4.0 XXXX, alta firmada y cifrada, FW 4.2 con nombre exacto del inventario y OTA rápida con recuperación GATT.
- R2 0067: flujo físico verificado por web y lectura BLE independiente; eFuses desactivados.

## v1.3.84 — 2026-10-15
- **Etiquetas cable:** el número va en vertical (girado 90°, se lee de abajo hacia arriba) en la mitad izquierda; vista previa igual.

## v1.3.83 — 2026-10-15
- **Etiquetas DYMO › Etiquetas cable:** nueva sección desplegable al final (debajo de Etiquetas R3). La etiqueta rectangular se divide a la mitad en vertical y solo la mitad izquierda lleva el número (grande y centrado); la derecha se enrolla en el cable. Rango «desde/hasta» (máx. 500), copias, vista previa, impresión en DYMO y descarga `.label`. API `GET /api/dymo/cable/xml` y `/api/dymo/cable/archivo`. Caché `dymo.js` a `?v=1383`.

## v1.3.82 — 2026-10-15
- **Programación ESP32 (R2 y R1):** se quita la terminal clara duplicada; el registro de grabación, esptool y la verificación salen en la terminal negra del monitor serial, que queda abierta y como principal. Caché `sec_programacion.js/.css` a `?v=1382`.

## v1.3.81 — 2026-10-15
- **Programación:** se quita la pestaña duplicada «R1 · ESP32 · BLE serial»; el flujo ESP32 de la R1 se abre con «Programar ESP32 R1» del panel STM32. Caché de `sec_programacion.js` a `?v=1381`.
- **Agente J-Link más rápido (R1/R3):** SWD a 4 MHz con reintento automático a 1 MHz (`TQT_SWD_KHZ`), grabación y lectura en una sola conexión, y lectura de verificación solo de las páginas del HEX y la de identidad (R1 48 KB, R3 14 KB; antes 512 KB). Sondeo de trabajos cada 1 s. Requiere reinstalar el agente en cada laptop.
- **ESP32:** esptool se precarga al abrir Programación y se descarga en paralelo con el firmware.

## v1.3.80 — 2026-10-15
- R2: OTA rápida con Write Without Response, bloques de hasta 500 bytes y notificaciones de avance; ventanas de ocho paquetes respetan la cola del receptor. FW 4.1 conserva el transporte anterior.
- Catálogo: plantilla R2 4.1.1 sin datos de unidad, seleccionada como versión más reciente. Conserva firmware anteriores, cifrado, identidad, cancelación y verificación del nuevo arranque.
- Integra la base 1.3.79 de la Orange Pi sin modificar el monitor serial, el flujo R1 ni los reportes. Prueba física aislada previa: 1.135.600 bytes enviados y validados en 71,758 s; el tiempo de Chrome queda por medir.

## v1.3.79 — 2026-10-14
- **Programación R2 ESP32 · Monitor serial:** panel estilo Arduino IDE (velocidad, abrir/cerrar, limpiar, enviar texto con fin de línea, «Reiniciar placa» por RTS/DTR) para leer el arranque (`waiting for download`, `rst:`…). Se cierra solo antes de grabar o leer la MAC, muestra la salida de esptool y de la verificación, y se reabre al terminar (opcional).
- **Grabación por serial más rápida:** sincroniza a 115200 y envía los datos a la «Velocidad de grabación» elegida (921600 por defecto, como Arduino IDE; se recuerda en el navegador). Si falla a alta velocidad, pide volver a BOOT y reintenta una vez a 115200.
- **Programación R1 ESP32:** firmware fijo `ESP32_BLE_SERIAL` 1.0 precompilado en el repo (core 3.3.12), igual para todas las R1 y sin catálogo ni subida; se descarga por `/api/esp32/bin` sin arduino-cli (antes fallaba en el servidor). Se graba como Arduino IDE sin borrar NVS (0x9000–0xE000), donde vive el nombre BLE que pone el STM32. Verificación por MAC al arrancar; no cambia el FW (STM32) de la R1; registra ESP32_PROGRAMADA.
- **Pestaña «R1 · ESP32 · BLE serial»:** misma interfaz que R2 (lista de R1, búsqueda, pasos, puerto, monitor, velocidad) con el firmware fijo; «Programar ESP32 R1» del panel STM32 abre esta pestaña. Corrige que al refrescar la lista la R1 elegida se perdía y la vista volvía a R2. Caché de `sec_programacion.js/.css` a `?v=1379`.
- **Tarjetas / Resumen / ficha:** el avance de programación se ve sin esperar la R3: estado «Falta R3 · R1 y R2 programadas», filtro y KPI «R1 y R2 programadas» y paso «Programada» con nota en la ficha. «Programadas (R1+R2+R3)» conserva la regla anterior. Caché `common/sec_tarjetas/sec_resumen.js` a `?v=1379`.
- **Tarjetas › Reporte por fecha:** incluye las tarjetas con programación en el rango (MAC o firmware guardado en R1/R2/R3, por día local; `escaneos.creado_en` está en UTC) con el contador «con programación», así «Hoy» + «R1 y R2 programadas» muestra lo programado hoy.
- **Orden de producción:** el ESP32 de la R1 solo se graba si su R2 tiene MAC y el último trabajo J-Link del STM32 de esa R1 está verificado (`GET /api/esp32/r1-gate/{id}`; el botón muestra qué falta).
- **OTA Bluetooth:** al verificar la actualización se notifica `PCB_ACTUALIZADA`/`TARJETA_ACTUALIZADA`, así Tarjetas e Inventario muestran la MAC y el FW nuevos sin recargar. Prueba de regresión: R2 programada en tarjeta sin R3 y con `firmware_r2` desactualizado devuelve MAC/FW en tarjetas, detalle, búsqueda por MAC y placa.

## v1.3.76 — 2026-10-14
- **Programación R2 ESP32:** catálogo persistente BIN/HEX, perfil HW/FW interno, nombre tomado del inventario y selector de la versión numérica más reciente compatible. Verificación INFO tras el arranque; se conserva el flujo anterior de R1.
- Integra los cambios existentes de v1.3.73–1.3.75: orden R2/R1/R3, semáforo STM32, rediseño de Pruebas y estación local J-Link. R2 FW4.0 conserva relés, BLE y eFuse del original.

## v1.3.75 — 2026-10-14
- **Programación STM32 R1/R3:** «Estación Windows conectada al J-Link» muestra solo la estación local (la que reporta desde la misma red que el navegador), no todas. El servidor recuerda en memoria la IP de cada agente; «Cambiar dispositivo» solo aparece si hay más de una estación local.

## v1.3.74 — 2026-10-14
- **Pruebas TQT:** rediseño de la sección en tarjetas (Tarjeta e inventario · Conexión y dispositivo · Controles manuales · Prueba automática · Sensores S29 · Historial), dos columnas que se apilan en <900px, botones espaciados de 40px y sin desbordes de 375px a escritorio.
- **Dispositivo de esta PC:** Programación STM32 (R1/R3) y Pruebas TQT recuerdan en cada navegador su propia estación (al descargar el instalador, al elegirla o si es la única conectada) y muestran solo «Dispositivo de esta PC» con opción «Cambiar dispositivo».

## v1.3.73 — 2026-10-14
- **Programación:** botones en orden R2 · ESP32 → R1 → R3.
- **Programación STM32 R1/R3:** el detalle de la tarjeta se divide en datos + semáforo de estado (rojo «Sin programar»/«Error al programar», amarillo «Programando…», verde «Programada») que se actualiza en vivo y relee el estado real de la placa.
- **Pruebas TQT:** los recuadros de sensores S29 ya no desbordan su contenido (MACs y etiquetas largas se ajustan).

## v1.3.72 — 2026-10-13
- **Programación STM32 R1/R3:** subir, validar y guardar HEX en un catálogo persistente. Selector de firmware compatible con la placa; por defecto elige la versión numérica más alta, con la subida más reciente en caso de empate.
- R1 obtiene HW/FW de su perfil y conserva la personalización por inventario; R3 solicita confirmar HW/FW al registrar una imagen sin perfil. Se conservan las versiones anteriores.
- Cada trabajo guarda el firmware elegido y su hash; una subida posterior no cambia una programación pendiente. Los HEX se incluyen en los respaldos de la base de datos.

## v1.3.71 — 2026-10-13
- **Programación STM32 R1/R3:** botón «Detener y cancelar programación» cancela los trabajos pendientes de la estación y solicita detener J-Link en los activos. Se mantiene el bloqueo hasta la confirmación del agente; una cancelación no registra firmware verificado.
- Recuperación del progreso al volver a la sección, vencimiento de trabajos en espera antes de crear otro y corrección del agente al recibir una R3 sin datos de R2.
- El agente de pruebas COM/BLE ya no anuncia por sí solo que la estación J-Link está conectada. Requiere actualizar el agente STM32 para detener procesos activos desde la web.

## v1.3.70 — 2026-10-13
- **Pruebas TQT:** integración de las 14 etapas originales de Test Station 0.6.3 mediante agente Windows para COM y Bluetooth, con progreso y sensores S29 en la web.
- Cotejo de R1/R2 con el inventario, historial independiente por ejecución y reportes con JSON, LOG original completo e impresión PDF. La aprobación funcional no cambia automáticamente el estado de fabricación de la tarjeta.
- Validación local con dos ejecuciones físicas de R1 0036 / COM10, ambas 14/14 aprobadas; Docker local aislado y documentación reproducible.

## v1.3.69 — 2026-10-12
- **Administración › Resumen:** botón «Descargar copia de la base (.db)» (solo con clave de administración): copia completa y verificada hecha en caliente (`GET /api/admin/respaldo/descargar`, `sqlite3.backup` + `integrity_check`), queda registrada en Movimientos (BD_DESCARGADA). Sirve para restaurar la base en otro equipo, p. ej. el Docker local.

## v1.3.68 — 2026-10-12
- **Inventario TQTR › Stock mínimo:** «Comprar» ahora es botón: se indica cantidad y llegada estimada (por defecto hoy + tiempo de entrega, editable) y el material pasa a «Comprado · faltan N días». Al cumplirse la fecha aparece «¿Llegó el material?»: Sí registra la Entrada en el inventario (suma al disponible); No vuelve a preguntar en 7 días. El pedido se puede editar o cancelar (`inv_tqtr_pedidos`, `POST /stock-minimo/{id}/pedido`, `PATCH /pedidos/{id}`, `POST /pedidos/{id}/llegada`).
- El contador de Stock mínimo cuenta solo lo pendiente (por comprar + llegadas por confirmar); el KPI muestra cuántos van en camino.
- La hoja de Stock mínimo explica la diferencia entre stock mínimo y punto de reorden.

## v1.3.67 — 2026-10-12
- **Tarjetas:** los botones Cambiar/Quitar de cada placa ahora aparecen junto a su R1/R2/R3, arriba en el panel (antes al final).
- **Pruebas y validación (varios usuarios):** si la conexión BLE de una laptop la abrió otro usuario se muestra «En uso por <usuario>» y no se pueden mandar comandos; sin confirmar «esta laptop» tampoco se puede buscar/conectar (evita mover la placa de otro compañero).

## v1.3.66 — 2026-10-12
- **Pruebas y validación:** «esta laptop» ya no depende solo de la IP: se recuerda en el navegador al descargar el instalador o con el botón «Sí, es esta laptop»; en IPv6 basta el mismo prefijo /64. El aviso muestra la IP del navegador y la del agente para diagnosticar.
- Si la búsqueda no encuentra placas, se indica qué laptop buscó y qué revisar (placa encendida, no conectada al celular u otra app, cerca de esa laptop).

## v1.3.65 — 2026-10-12
- **Pruebas y validación › Placas validadas:** nueva sección con solo las placas escaneadas, probadas y validadas (automática o manual), su tarjeta, quién probó (usuario · ID) y el estado de la tarjeta. Se seleccionan las tarjetas y «Marcar como validadas» las cambia a «Validada» en Tarjetas (`GET /api/validacion/placas-validadas`, `POST /api/validacion/tarjetas/validar`, registro TARJETA_VALIDADA).
- «Validada» de la tarjeta ahora se confirma explícitamente; la validación automática/manual es por placa. Las pruebas ON/OFF anteriores al 12-oct-2026 siguen contando como validadas.
- El «Registro de la sesión» muestra en cada línea el usuario y su ID.

## v1.3.64 — 2026-10-12
- **Pruebas y validación:** ficha «Tarjeta escaneada»: con el Botón de escaneo el celular escanea la tarjeta y se comparan los datos de la base (nombre BLE, MAC, firmware, tarjeta y pruebas ON/OFF) contra la placa conectada por Bluetooth (`GET /api/validacion/comparar`).
- Botones «Validar automático» (solo valida si todo coincide; si no, indica qué está mal) y «Validar manual» (valida aunque haya diferencias, con motivo opcional) → `POST /api/validacion/validar` (VALIDACION_AUTO / VALIDACION_MANUAL); ambas cuentan para el estado «Validada».
- Se quitaron el «Historial de pruebas» y el campo «Tarjeta o placa» (lo sustituye el escaneo).
- El selector de laptop solo muestra la laptop en uso con el agente conectado (`GET /api/validacion/estaciones`, por IP del agente).

## v1.3.63 — 2026-10-09
- **Pruebas y validación:** se quitó el aviso «No hay ninguna laptop con el agente conectada»; si no hay laptops conectadas, el selector lo indica y aparece «Instalar agente en esta laptop» en la misma sección. El Bluetooth lo usa el agente de la laptop (el navegador no ve la radio de la PC), por eso la lista sale vacía hasta instalarlo.
- **Agente 1.3.63:** J-Link pasa a ser opcional (antes el agente y el instalador se detenían sin J-Link, así que una laptop solo para Bluetooth nunca aparecía conectada); sin J-Link solo rechaza trabajos STM32.

## v1.3.62 — 2026-10-09
- **Etiquetas DYMO: impresas que no se marcaban.** La firma de «impresa» la calculaba el navegador con datos viejos (p. ej. MAC registrada después de abrir la página o tarjeta de otro lote) y no coincidía con la etiqueta real; ahora `POST /api/dymo/impresas` la calcula con el estado actual en la base y la devuelve. El registro se espera, reintenta y avisa si falla; cada etiqueta se marca en cuanto sale y la vista se actualiza al momento; el escaneo usa la ficha fresca. Las R3 y R1/R2 sueltas se imprimen pero no quedan registradas (se avisa).
- **Programación ESP32 de R2 con firmware V3.1 (FW 3.1.2)** según la especificación «Programador Web TQT R2 Arduino CLI»: solo se sustituye la directiva `#define Nombre_Del_Ble` en una copia temporal, con nombre calculado del inventario (`TQT_R2_V30_` + 4 dígitos, sin editar el prefijo); se rechazan números inválidos y fuentes sin la directiva, duplicada o dinámica, y se aborta si cambia otra línea. Hashes SHA-256 de fuente y copia. Asistente de BOOT/RESET manual antes y después de grabar; tras el arranque se envía `MAC` y se valida que el nombre BLE reportado sea exactamente el esperado («Identidad incorrecta» si no); si la placa ya tenía otra MAC pide autorización explícita. Se registra FW 3.1.2. La versión V2.1 anterior se conserva.

## v1.3.61 — 2026-10-09
- **Pruebas y validación sin ventana emergente.** La búsqueda y conexión Bluetooth la hace el agente Windows de la laptop (bleak, como el tester v1.1) y todo se muestra dentro de la página: selector de laptop, «Buscar placas», lista con dirección Bluetooth y RSSI, Conectar/Desconectar y ON/OFF. Se quitó Web Bluetooth. Servidor: cola de trabajos `/api/validacion/ble/trabajos|estado` y rutas del agente `/api/stm32/agent/ble/claim|evento|{id}/resultado`; cada conexión, comando, notificación y desconexión se registra solo en el historial (evento BLE_ESTADO).
- **Agente 1.3.61.** Reinstalar desde Programación › «Instalar agente en esta laptop»: instala bleak y atiende Bluetooth en un hilo aparte sin afectar la programación STM32.

## v1.3.60 — 2026-10-09
- **Pruebas y validación.** Botones renombrados a «ON · Meter perno» y «OFF · Sacar perno» (por BLE se siguen enviando PPON/POFF; el historial también muestra los nombres nuevos). Se quitaron los avisos de seguridad y de la MAC BLE. Las placas ya permitidas se listan y conectan dentro de la página (`navigator.bluetooth.getDevices`); el selector del navegador solo aparece con «Buscar placa nueva».

## v1.3.59 — 2026-10-09
- **Nuevo estado «Validada» en Tarjetas.** Una tarjeta es validada cuando en «Pruebas y validación» se enviaron con éxito PPON y POFF a ella o a cualquiera de sus placas. Badge «Completa · validada», filtro «Validadas» (orden: Falta placa → Sin MAC → Programadas → Validadas → Completas) y refresco automático de la consola al registrar una prueba BLE (evento VALIDACION_BLE). La tabla `validaciones_ble` ahora se crea con el esquema principal.

## v1.3.58 — 2026-10-09
- **Nueva sección «Pruebas y validación»** (Operación, debajo de Consultar). Prueba por Bluetooth LE desde Chrome/Edge (Web Bluetooth): conecta al dispositivo «TQT…», envía PPON/POFF exactos, muestra notificaciones y un registro; se vincula a una placa/tarjeta por código, QR o escáner remoto. Cada conexión, comando y respuesta queda en la tabla `validaciones_ble` (`/api/validacion/registros`, `/resumen`) con historial, KPIs del día y aviso por WebSocket. Botón para descargar el tester Windows v1.1 (`/api/validacion/tester.zip`, en `station/ble_tester/`) cuando el navegador no tiene Bluetooth; el navegador no expone la MAC BLE.

## v1.3.57 — 2026-10-09
- **Tarjetas: «Reporte por fecha» desplegable.** Se muestra cerrado; recuerda si lo dejaste abierto y se abre solo si ya hay fechas elegidas.
- **Programación: se quitó «Descargar HEX»** en R1 y R3 (sigue «Subir HEX» para leer la versión de un firmware).

## v1.3.56 — 2026-10-09
- **Desemparejar una sola placa.** Al desemparejar UNA tarjeta, la hoja pregunta qué desemparejar: toda la tarjeta o solo su R1, R2 o R3 (la placa elegida queda suelta y las demás siguen emparejadas, conservando las pruebas). Con varias tarjetas se desemparejan completas como antes.
- **Tarjetas: diseño y revisión.** Mejoras de diseño y estilo en la lista y el detalle, y revisión de las funciones compartidas con otras secciones.

## v1.3.55 — 2026-10-09
- **Programación con tres modos:** «R1 · STM32 / J-Link», «R2 · ESP32 · USB serial» (la lista muestra solo R2; la R1 llega con «Programar ESP32 R1») y nuevo **«R3 · STM32 / J-Link»**.
- **R3 desde la app.** Firmware PCB_TQT_R3_TIMER_WH-V3.0_FW-V1.0 (STM32F103RET6) convertido del .elf a `firmware/stm32_r3/r3_fw10.hex` (+ .json con hashes). Imagen fija sin identidad; el agente graba, lee toda la imagen de vuelta, compara su huella y el UID, y al verificarse registra FW 1.0 en la R3 (queda Programada). «Subir HEX» en R3 reconoce el firmware si es idéntico al de la app.
- **Agente 1.3.55.** Las estaciones deben reinstalar el agente (botón «Instalar agente en esta laptop») para programar R3; un agente anterior rechaza el trabajo sin grabar.

## v1.3.54 — 2026-10-09
- **Programar ESP32 R1 desde el panel STM32.** Botón junto a «Programar STM32 con J-Link» que abre el flujo ESP32 (USB serial) con la misma R1 elegida: compila el firmware ESP32_BLE_SERIAL de R1, flashea y guarda la MAC de la R1. Si el STM32 aún no está programado y verificado, avisa del orden (ESP32 R2 → STM32 R1 → ESP32 R1) antes de seguir.
- **Subir HEX.** Junto a «Descargar HEX», lee un .hex de STM32 (`POST /api/stm32/hex/analizar`, sin guardarlo) y muestra MCU, HW, versión FW, tamaño e identidad, comparado con el firmware base de la app.

## v1.3.53 — 2026-10-09
- **Etiquetas DYMO: escanear R1 y R2 para imprimir.** En "Escanear para imprimir", una R1/R2 sin tarjeta con R1 + R2 ya no se rechaza: se imprime individual en la misma tira doble (QR + nombre) que las R3, de dos en dos. Las R1/R2 de una tarjeta completa siguen sacando la etiqueta de su tarjeta. `/api/dymo/r3/xml|archivo` acepta nombres R1, R2 y R3.

## v1.3.52 — 2026-10-09
- **Menú de la consola por flujo de la tarjeta.** Operación: Dashboard → Tarjetas → Programación → MAC y firmware → Consultar. Inventario de PCB e Inventario TQTR pasan a Gestión.
- **Estado Programada en Tarjetas.** Una tarjeta completa con R1/R2 (MAC + firmware) y R3 (firmware) se marca "Completa · programada"; filtro "Programadas" en Tarjetas y Administración, KPI en el Dashboard y paso Programada en la ficha de estatus.
- **R1 STM32 / J-Link con el diseño de ESP32.** Paneles, lista de selección, pasos y barra de avance con el mismo estilo (claro/oscuro y móvil).
- **Instalador del agente STM32.** Se borra la carpeta temporal con la credencial al terminar, avisa borrar el archivo descargado y se quitó una ruta de Python local del desarrollador.

## v1.3.51 — 2026-10-09
- **J-Link sin ventana de consola.** El agente inicia Commander con CREATE_NO_WINDOW en Windows y conserva la salida en su diagnóstico.
- **Avance de programación en la web.** Indicador animado y etapas reales de preparación, conexión/grabación, lectura/verificación, reinicio y reporte. El avance requiere la credencial de la estación asignada y no registra firmware ni sustituye la verificación final. Al terminar correctamente, la web indica que ya se puede desconectar la R1.

## v1.3.50 — 2026-10-09
- **Programación con un botón desde la web.** El botón identifica la R1 y confirma la unidad conectada. El trabajo registra operador y confirmación vinculada a la PCB. El agente graba y verifica sin pedir PROGRAMAR en consola; rechaza trabajos antiguos sin confirmación web.
- **Instalador único para Windows.** La web genera un archivo Instalar_TQT que contiene el agente y su configuración privada, evita extraer ZIP manualmente y crea el inicio automático en segundo plano para el usuario actual. Usa Python y J-Link/STM32CubeIDE instalados y avisa si faltan. No requiere permisos de administrador. El agente evita procesos duplicados por estación y guarda diagnóstico en agente.log.

## v1.3.49 — 2026-10-09
- **Lectura del UID con J-Link corregida.** Commander interpreta las longitudes en hexadecimal: `12` leía 18 bytes y el agente rechazaba una lectura correcta después de grabar. Ahora solicita explícitamente `0xC` (12 bytes). Reproducido y comprobado por lectura real en la R1 0031. La prueba de regresión simula el formato numérico de Commander.

## v1.3.48 — 2026-10-09
- **STM32 desde la laptop.** El agente detecta también J-Link incluido con STM32CubeIDE. La web actualiza automáticamente las estaciones y los datos de la R2 vinculada cuando cambia el inventario, y admite buscar la serie de una R1 cuyo número de tarjeta es diferente.
- **Firmware probado.** Se actualiza el HEX base desde el proyecto FW 4.3 probado por el operador el 9 de octubre. La aplicación conserva todos sus bytes; la web añade únicamente la identidad individual. La grabación desde la web sigue requiriendo la confirmación física y la lectura de verificación del agente.
- **Diagnóstico del agente.** `python agent.py --check` verifica acceso HTTPS al servidor y localiza J-Link sin abrir la sonda ni tomar trabajos.
- **Conexión al dominio público.** Las peticiones del agente se identifican como TQT-Station para evitar el rechazo HTTP 403 del cliente Python genérico.

## v1.3.47 — 2026-10-08
- **R1 STM32 / J-Link en Programación.** Selección manual o por QR remoto, carga automática de la R2 vinculada y su MAC, identidad con HW/FW/CRC y HEX individual sin recompilar por unidad. R1 y R2 pueden tener números distintos.
- **Agente Windows descargable.** Conexión saliente autenticada, confirmación de la PCB física, lectura de verificación de Flash y UID, trabajos persistentes y protección contra operaciones simultáneas. Se registra firmware solo después de la verificación; queda pendiente la primera prueba de hardware.
- **Proyecto STM32CubeIDE FW 4.3.** Fuente completa, dependencias locales, Datos_editar.h y generador offline. Corrige el contador del timeout Debug y la consulta de sobrecorriente; conserva EEPROM y tramas.
- **Despliegue devsky.** Ejemplos sin secretos con montajes de código en solo lectura para evitar reconstrucciones grandes en la partición de desarrollo.

## v1.3.46 — 2026-10-08
- **QR de otras versiones.** Se reconocen etiquetas como `PCB_TQT_R3_V2_0_TIMER_0073` (versión con decimal "2_0" = V20 y texto entre la versión y el número) en Recibir, Consultar, MAC y firmware, DYMO y el servidor.
- **Recibir: ¿lote nuevo?** Si se escanea una placa de otra versión que la de la recepción actual, pregunta si es un lote nuevo: "Sí" confirma lo ya escaneado como su propio lote, cambia la versión por defecto e inicia el registro nuevo; "No" solo registra esa versión.
- **Escáner remoto más confiable.** El celular ve siempre la sección abierta en la PC (se actualiza en cada envío, al volver a la app y cada 10 s) y recibe la respuesta aunque se haya caído su conexión en tiempo real; la consola y DYMO recuperan los códigos que no les llegaron. Ya no hace falta desvincular al cambiar de sección.

## v1.3.45 — 2026-10-08
- **R3 en MAC y firmware.** Las R3 aparecen junto a las R1/R2 en "Pendientes" (las que no tienen firmware) y en "Con MAC" (las programadas), con filtro "R3". La columna MAC dice "No lleva MAC" y al elegir el firmware se guarda y queda "Programada". Al escanear una R3 (celular o lector USB) se abre la hoja **"Lote R3"**: cada R3 escaneada se agrega a la lista y con "Aplicar firmware a todas" se programa todo el lote con un solo firmware (también con el botón "Lote R3 (escanear)"). Botón **"Quitar firmware"** para regresar una R3 a "Sin firmware".
- **Escanear para imprimir en Etiquetas DYMO.** Nuevo panel con "Botón de escaneo" (vincula el celular con un QR) y campo para lector USB: se escanean solo las placas a imprimir. Una R1 o R2 agrega la etiqueta de su tarjeta (R1 + R2); las R3 se acomodan de dos en dos en la etiqueta R3 doble (si queda una sola, la otra mitad va vacía). "Imprimir escaneadas en DYMO" manda todo.

## v1.3.44 — 2026-10-07
- **Vincular el celular desde cualquier cámara.** El QR del "Botón de escaneo" de la consola se reconoce en Recibir, Emparejar, Programar y Consultar (y con la cámara del teléfono): el celular pasa directo a modo escáner vinculado, sin entrar antes a "Escáner para la consola".
- **R3 programada (sin MAC).** La R3 ya guarda su versión de firmware y queda "Programada" al tenerla. Al escanearla (Consultar, ficha de la consola, Inventario) se ve si está programada y con qué firmware. Se programa en el celular (Programar: selector de firmware para R3) y en la consola (MAC y firmware › pestaña "R3 firmware"; el escáner remoto la ubica ahí). Catálogo de firmware propio para R3. La R3 sigue sin aceptar MAC.
- **Lotes por mes, semana o día.** Al crear un lote se elige el tipo: Mes ("Septiembre 2026"), Semana ("Semana 40 · 28 sep–4 oct 2026") o Día ("15 sep 2026"); puede haber varios lotes en el mismo mes. Cada lote tiene su propio Excel (los de semana y día llevan sufijo). Los lotes existentes quedan como mensuales.
- **Rol Consultor en escritorio.** El consultor entra a la vista móvil (Consultar) y a la consola de escritorio, donde solo ve Dashboard, Tarjetas, Inventario de PCB, Consultar y Excel; las demás secciones no aparecen y los botones que modifican datos se ocultan. Sigue siendo de solo lectura.
- **Excel sin contraseña de administración.** Descargar el Excel ya no pide la clave de administración (solo la sesión). Importar, crear y sincronizar siguen protegidos. Enviar por correo el Excel del lote tampoco la pide (cuentas General y Administrador).
- **Etiquetas DYMO R3: dos por etiqueta.** La etiqueta de 57 × 32 mm se divide en dos tiras horizontales de 57 × 16 mm (se corta a lo largo) con una R3 en cada una: QR a la izquierda y nombre a la derecha. Si queda una sola R3, va en la tira de arriba. Selector "Imprimir: R3 de un lote" o "Rango de series"; con lote, "Imprimir lote R3 en DYMO…" abre una hoja con todas las R3 del lote para marcar cuáles imprimir (Marcar todas, Quitar todas, Solo programadas), igual que el lote de R1/R2. La hoja incluye también las R3 sueltas (registradas pero sin emparejar), con filtros "Solo de tarjetas" y "Solo sueltas".
- **Firmware a mano en Inventario de PCB.** El editor de una placa permite "Otra versión…" cuando la versión no está en el catálogo (p. ej. R3 sin catálogo), en lugar de solo las del catálogo.

## v1.3.43 — 2026-10-07
- **Consultar muestra el estatus de la tarjeta** (celular y escritorio): pasos Emparejada → Programada → Completa → Entregada con sus fechas, y datos de Llegada, Finalizada, Proyectada, Entrega y Gabinete. Cuando la tarjeta está **Completa**, ahí mismo se elige la **fecha real de entrega y el gabinete** (como la hoja "¿cuándo se entrega?" de la consola) y se puede corregir después. Las cuentas Consultor solo lo ven.
- **Tablets en vista de escritorio:** al abrir la app en una tablet (lado corto de 700 px o más: iPad, Galaxy Tab) se abre la consola de escritorio; los celulares siguen en la vista con cámara (también en horizontal).
- **Botón de escaneo (escáner remoto).** En la cabecera de la consola, en todas las secciones, el botón muestra un QR. El celular lo escanea (con su cámara o desde la app en *Más opciones › Escáner para la consola*), queda vinculado y lo que escanea aparece en la PC:
  - **MAC y firmware:** ubica la placa escaneada en Pendientes (o en "Con MAC" si ya tiene) y deja el cursor en su MAC; si después se escanea una MAC, se pone en esa placa.
  - **Inventario de PCB:** filtra la placa. **Tarjetas:** abre la tarjeta. **Consultar:** muestra la ficha.
  - **Dashboard, Inventario TQTR, Lotes, Excel y demás:** abre una ficha rápida con el estatus y las placas (con atajos a Tarjetas, Inventario o Consultar). Un código que no es de una placa va al buscador de la sección.
  - El celular ve en qué sección está la PC y qué hizo la consola con cada lectura. Solo quien escaneó el QR puede enviar códigos (el token no viaja por WebSocket); la vinculación caduca tras 12 h sin uso o con "Desvincular".

## v1.3.42 — 2026-10-07
- **Avisos de "Acceso restringido" por rol.** Cuando una cuenta General o Consultor intenta entrar a una zona sin permiso, ya no se le regresa sin explicación: aparece una hoja que dice a qué no tiene acceso, qué sí puede hacer su rol y que lo pida a un administrador. Aplica a:
  - **General:** Administración (página, menú "Más opciones", barra lateral de la consola, atajo de teclado), Movimientos, Excel protegido, y cambiar o crear lotes (la hoja de Lotes ya no muestra los botones; lo explica).
  - **Consultor:** Recibir, Emparejar, Programar, la consola de escritorio, Etiquetas DYMO, Administración y cualquier acción que cree, edite, envíe o borre (respuesta 403 de la API con `X-Acceso: rol`). Su logo lleva a Consultar.
  - Las pestañas y opciones bloqueadas se ven atenuadas con un candado. El servidor redirige con `?denegado=<zona>` y la página destino muestra el aviso. También se bloquean las copias `/static/*.html` de las páginas restringidas.
- **Seguridad:** una cuenta General o Consultor ya no puede aprobar el restablecimiento de contraseña de un Administrador (con eso podía quedarse con esa cuenta), y un Consultor no aprueba ninguno. Solo ve las solicitudes que puede aprobar.
- **Auditoría móvil (390 px):** menú "Más opciones" sin subrayado; Etiquetas DYMO ya no se sale de la pantalla; las 7 pestañas de Administración caben en el celular (Cuentas y Cuenta quedaban ocultas); la consola de escritorio en el celular acomoda su encabezado en dos filas (antes empujaba los botones fuera y la página se desplazaba de lado), el Dashboard pone R1/R2/R3 en una columna y las pestañas de Inventario TQTR y los botones de MAC bajan de línea. Se revisaron sin desbordes Recibir, Emparejar, Programar, Consultar, Administración (todas las pestañas), las 15 vistas de la consola, Login e Invitación.

## v1.3.41 — 2026-10-07
- **Tarjetas › Reporte por fecha con rango.** Campos "Desde" y "Hasta" (sin "Hasta" = un solo día) y atajos: Hoy, Ayer, Esta semana, Últimos 7 días, Este mes y Mes pasado. La tabla, el Excel y el envío por correo usan el rango (máximo un año). El Excel de un rango se llama `Tarjetas_AAAA-MM-DD_a_AAAA-MM-DD.xlsx`, agrega las columnas "Fecha finalizado" y "Fecha entrega" y una hoja "Por día" con completadas y entregadas de cada día.
- **Correos con diseño profesional y menos spam.** Todos los correos (Excel por correo, invitaciones, aviso de contraseña, stock mínimo y prueba) salen en texto + HTML con la plantilla de la marca: encabezado azul, indicadores, ficha del adjunto, mensaje del remitente y pie. Se agregan los encabezados `Content-Language`, `Auto-Submitted` y `X-Auto-Response-Suppress`. Los correos de solo texto con un adjunto eran los que los filtros mandaban a spam. El dominio ya tiene SPF, DKIM (Hostinger) y DMARC.

## v1.3.40 — 2026-10-06
- **Placas programadas.** Una R1/R2 con MAC y versión de firmware guardadas se muestra como "Programada" (o "Asignada · programada" si ya está en una tarjeta) en Inventario de PCB, Consultar, el detalle de la tarjeta y Administración; nuevo filtro "Programadas".
- **Inventario TQTR: Translock disponible = 16, como el Excel.** "Devolución" y "Desinstalado o Garantía" ya no suman a disponible: quedan aparte como "Devueltas / en revisión" (Translock: 2), con acciones "Pasar a disponible" o "Dar de baja" que registran el movimiento. Los armados que alcanzan con el stock bajan de 18 a 16 (los limita la caja Translock).

## v1.3.39 — 2026-10-06
- **Sensores magnéticos:** entrada de 73 en el Registro; con las 33 ya consumidas por los armados registrados, quedan 40 (migración única, también en bases existentes).
- **Silicón en gramos y catalizador en ml.** Por armado: 400 g de silicón y 6 ml de catalizador (Translock/Quintalock) y 100 g y 1.5 ml para la R3. Registros previos convertidos con factores editables en Configuración (envase de silicón = 1000 g, de catalizador = 15 ml). Costo por armado: **4,451.14 MXN** (Translock) / 4,625.14 (Quintalock).
- **Nueva pestaña "Stock Mínimo".** Mínimo, punto de reorden, armados objetivo, proveedor y tiempo de entrega por material; lista "Materiales a comprar" ordenada por urgencia (días de cobertura vs. tiempo de entrega) con cantidad sugerida. Aviso en el Dashboard de la sección y en la barra lateral, y correo a los administradores una vez cada vez que un material cruza su mínimo.
- **Auditoría de precios contra `Costos_Produccion_TQTR.xlsx`:** coinciden tipo de cambio, monedas, R2 y gabinete/actuador; cambian solo silicón y catalizador por las nuevas cantidades.

## v1.3.38 — 2026-10-06
- **Inventario TQTR descuenta materiales solo.** Al quedar completa una tarjeta (R1+R2+R3 y MAC de R1 y R2) se descuentan los materiales de sus tres placas; al asignarle gabinete se descuentan la caja (Quintalock/Translock) y el actuador, y si cambia de gabinete se ajusta. Solo cuentan las tarjetas completadas desde la activación (fecha editable en Configuración).
- **Ficha de materiales por tarjeta (merma).** Cantidad estándar vs. real de cada material, editable desde el detalle de la tarjeta (Tarjetas) y desde la nueva pestaña "Consumo" de Inventario TQTR; el costo real de la tarjeta y la merma se recalculan.
- **Desemparejar o borrar una tarjeta completa** devuelve al inventario solo el actuador y el gabinete; el resto queda como consumo de tarjeta disuelta. Funciona aunque nadie tenga abierta la consola (se concilia al arrancar y con un disparador en la base).
- Auditoría contra los dos Excel: diferencias (cables 0.55 vs 0.5 m, catalizador en ml vs piezas, relevador R3 fuera del total de costos) listadas en la pestaña Costos.

## v1.3.37 — 2026-10-06
- **"Enviar por correo" junto a cada exportación a Excel.** En Excel (copia del lote), Administración (Exportar Excel), Tarjetas (reporte por fecha) e Inventario TQTR. Se abre una ventana con las cuentas activas de la app como casillas, un campo para correos sin cuenta (separados por coma) y un mensaje opcional. El servidor genera el archivo (igual que la descarga) y lo manda adjunto por SMTP, un correo por destinatario (máx. 10). El Excel del lote sigue pidiendo la sesión de administración. Queda registrado en Movimientos (`EXCEL_CORREO`). Endpoints `GET /api/correo/destinatarios` y `POST /api/correo/excel`.

## v1.3.36 — 2026-10-06
- **"Resumen" ahora se llama "Dashboard"** en la consola de escritorio (el atajo `g r` sigue funcionando).
- **Etiquetas DYMO › Etiquetas R3.** Apartado propio para imprimir etiquetas de R3 que solo llevan el nombre de la placa (texto y QR): `TQT-R3-V30-0000`. La versión (V30) se puede cambiar; se imprime una serie o un rango (máx. 500 por tanda) con sus copias, con vista previa a escala real. Endpoints `GET /api/dymo/r3/xml` y `/api/dymo/r3/archivo`.
- **Inventario TQTR › Costos** (desde `Costos_Produccion_TQTR.xlsx`). Costo por armado (R1 + R2 + R3 + gabinete y actuador) = **4,426.28 MXN** con Translock y tipo de cambio 18.5, desglosado por placa; tipo de cambio y gabinete de costeo editables; valor del inventario en existencia, armados que alcanzan con el stock y costo de lo producido. KPIs de costo en el Dashboard de la sección y hoja "Costos" en la exportación.

## v1.3.35 — 2026-10-06
- **Administración › Cuentas: alta por invitación de correo.** El administrador escribe correo y rol; la persona recibe por SMTP un enlace (48 h, un solo uso) a `/invitacion`, elige su contraseña y entra directo. Nadie conoce la clave de otro. Si el correo falla, se muestra el enlace para compartirlo a mano. Lista de cuentas con cambio de rol, activar/desactivar, reenviar invitación y eliminar (doble clic para confirmar). Botón "Probar envío de correo". Todo queda en Movimientos.
- **Roles.** *Administrador*: todo, incluida Administración. *General*: opera la app sin acceso a Administración. *Consultor*: solo la página Consultar (escaneo) y lecturas; cualquier intento de crear, editar o mover datos responde 403 y las demás páginas lo mandan a Consultar. Las cuentas que ya existían quedan como administrador. Nunca se puede dejar la app sin un administrador activo.
- **Tarjetas › Reporte por fecha.** Se elige un día y se ve cuántas tarjetas se completaron (fecha de finalizado) y cuántas se entregaron (fecha real) en todos los lotes; la tabla se filtra a esas tarjetas y "Exportar Excel" descarga un reporte con encabezado, indicadores, tabla con filtros y nota de criterios (`GET /api/reporte-dia`, `/api/reporte-dia/excel`).
- **Nueva sección Inventario TQTR** en la consola de escritorio con el contenido del libro `INVENTARIO_TQTR_26_v.xlsx`.

## v1.3.34 — 2026-10-05
- **Correo saliente desde el backend (SMTP).** Nuevo `app/services/correo.py`: TLS implícito por el puerto 465 con validación de certificado, remitente fijo (`TQT_SMTP_FROM`) y Reply-To opcional. Las credenciales solo viven en variables de entorno (`TQT_SMTP_*`, plantilla sin contraseña en `.env.example`). Nuevo `POST /api/admin/correo/prueba` (solo supervisor) y aviso por correo a la cuenta cuando se restablece su contraseña (si el envío falla, el restablecimiento sigue). SPF, DKIM y DMARC verificados en PASS desde la app.
- **Sin contraseña inicial por defecto en el código.** `TQT_USER_SEED_PASSWORD` ya no trae valor: si no se define, no se crean las cuentas iniciales (las existentes no se tocan). Las pruebas leen la clave del entorno. Importante al instalar desde cero: define esa variable en `.env`.

## v1.3.33 — 2026-10-05
- **"¿Olvidaste tu contraseña?" aprobado por otra cuenta.** En el inicio de sesión se pide el correo; otra persona con sesión abierta ve la solicitud en la consola (icono de escudo con contador), la aprueba y recibe un código de 6 dígitos que le dicta en persona. Quien olvidó escribe el código y su contraseña nueva (mínimo 10 caracteres). Nadie teclea la clave de otra persona. El código vale 10 minutos y se bloquea tras 5 intentos; no se puede aprobar la propia solicitud; el cambio cierra las sesiones de esa cuenta y queda en la bitácora. Respuestas iguales exista o no el correo y límite de solicitudes por equipo.

## v1.3.32 — 2026-10-05
- **Resumen (escritorio): cada indicador se abre para ver su detalle.** Al hacer clic (o Enter) en Tarjetas, Completas, Con/Sin MAC, Falta placa, Finalizadas, Entregadas, Por entregar, Etiquetas por imprimir y los de Inventario de PCB, se abre una hoja con la lista de tarjetas o placas que lo componen, con acceso directo a la sección correspondiente.

## v1.3.31 — 2026-10-05
- **Administración: la hora de "Últimos movimientos" y de la bitácora ya es la local.** Se guardaba en UTC (6 h de adelanto); ahora se muestra y filtra por fecha en hora local del servidor.
- **Emparejar (móvil): los contadores se actualizan al instante.** "Completas" e "Incompl." cuentan las tarjetas del lote (misma regla que el Resumen) y la pantalla se refresca también cuando se empareja una tarjeta (faltaba escuchar ese aviso).

## v1.3.30 — 2026-10-05
- **Descargar copia .xlsx ya no se pierde al pedir la contraseña de administración.** Si la sesión de administración no estaba activa, tras escribir la contraseña correcta se regresa a la sección Excel y la copia se descarga sola, sin tener que volver a pulsar el botón.

## v1.3.29 — 2026-10-05
- **Emparejar (móvil): las tarjetas completas van al final.** Arriba quedan las pendientes (sin R3 o sin MAC) y, al completarse, la tarjeta baja sola al final de la lista.

## v1.3.28 — 2026-10-05
- **Entrega de tarjetas concluidas: selección múltiple.** En la hoja "¿cuándo se entrega?" ahora hay casilla por tarjeta y "Todas"; con una barra para elegir fecha y/o gabinete y "Aplicar" a las seleccionadas (el gabinete en blanco no cambia nada). Sigue pudiéndose editar cada fila.

## v1.3.27 — 2026-10-02
- **Inicio de sesión, segunda pasada de diseño (móvil, escritorio, claro y oscuro).** Campos con etiqueta flotante y una barra ámbar que se dibuja al enfocar; el botón "Entrar" tiene un brillo que sigue al cursor y muestra "Entrando…". En escritorio, la etiqueta DYMO se inclina con el cursor con un reflejo satinado, hay un foco de luz sobre la mesa de trabajo y una cuadrícula de puntos; cada 9 s se lee una tarjeta distinta (cambian QR, trama y confirmación) y el fondo del formulario respira. Aviso de Bloq Mayús, línea "¿Sin cuenta? Pide acceso a un supervisor", objetivos táctiles de 44 px o más. Todo respeta "reducir movimiento".

## v1.3.26 — 2026-10-02
- **Inicio de sesión animado y con versión.** Secuencia de entrada en orden: el circuito se traza, el logo gira al lugar, la etiqueta DYMO llega y se lee, el titular sube línea por línea y el formulario aparece campo por campo. Después, un ciclo discreto: la etiqueta se vuelve a leer cada 9 s y una señal recorre el circuito. El botón brilla al pasar el cursor y muestra un indicador mientras entra, el error sacude el mensaje y el campo enfocado resalta su etiqueta. Abajo se muestra la versión en uso (la inyecta el servidor) y un punto "Servidor en línea" que consulta `/api/health`. Con "reducir movimiento" activo no hay animaciones.

## v1.3.25 — 2026-10-02
- **Nuevo diseño de la pantalla de inicio de sesión (móvil y escritorio).** En escritorio, una mesa de trabajo con la etiqueta DYMO real (QR y trama de 4 líneas) que se lee una vez al abrir la página, y el formulario plano a la derecha. En móvil, banda compacta con logo y mini etiqueta, y el formulario a la vista sin desplazarse. Campos más grandes, botón "Ver" dentro del campo de contraseña, errores solo cuando hay texto, tema claro/oscuro y sin movimiento si el sistema lo pide. No cambia el flujo de acceso ni el cambio de contraseña.

## v1.3.24 — 2026-10-02
- **Resumen de la consola actualizado.** Nuevo bloque "Producción y entrega" (finalizadas, entregadas, por entregar y etiquetas por imprimir) y dos tarjetas: "Avance de pruebas" (liberadas, en proceso, retrabajo, detenidas, pendientes) y "Etiquetas DYMO" (impresas vs. por imprimir, con la misma regla de firma que el lote de impresión).

## v1.3.23 — 2026-10-02
- **DYMO: lo impreso ahora se guarda en la base de datos.** En v1.3.22 el registro de etiquetas impresas vivía en el navegador, así que no se veía en otros equipos ni incluía lo impreso antes. Ahora es la columna `etiqueta_firma` de la tarjeta (se crea sola al arrancar) y el lote las pinta en azul con "Impresa" desde cualquier equipo.

## v1.3.22 — 2026-10-02
- **DYMO: el lote marca las etiquetas ya impresas.** En la ventana "Imprimir lote en DYMO" las tarjetas ya impresas se pintan en azul con la insignia "Impresa", y el contador indica cuántas van. Se registra al enviar con éxito a la impresora (individual o lote), por navegador. Si después cambia la pareja o se completa la MAC, la tarjeta vuelve a figurar como pendiente para reimprimirla.

## v1.3.21 — 2026-10-02
- **Sonido más confiable al escanear (Consultar, Emparejar, Programar, Recibir).** Si el navegador tenía el audio suspendido, el primer pitido se perdía y, tras suspenderse otra vez (iOS, segundo plano), el desbloqueo ya no se rearmaba. Ahora todos los sonidos esperan al `resume()` y el desbloqueo se rearma solo. En Consultar, las recargas automáticas por cambios de otro equipo ya no hacen sonar el pitido de lectura.

## v1.3.20 — 2026-10-02
- **Consultar (móvil): se puede seguir escaneando tras un resultado.** Antes, con una ficha en pantalla la cámara quedaba en una franja de 60 px sin marco y había que bajar hasta "Nueva consulta". Ahora cámara y buscador quedan fijos arriba (franja de ~130 px con marco) y la ficha se desplaza debajo, de modo que se consulta la siguiente tarjeta sin bajar.

## v1.3.19 — 2026-10-02
- **Al concluir una tarjeta, la consola pide la fecha real de entrega.** Cuando una tarjeta queda con R1, R2, R3 y las MAC de R1 y R2, la base ya sella sola su "Fecha Finalizado" (columna T del Excel); ahora, además, la consola de escritorio abre una hoja con las tarjetas concluidas que no tienen entrega: cada una con su fecha (se propone la proyectada o la de hoy) y su gabinete. "Guardar fechas de entrega" las manda al Excel (Fecha Real Entrega, K); "Más tarde" las pospone en esa pestaña. Se revisa al abrir la consola y con cada cambio de placas, tarjetas o Excel.
- **Excel (auditoría de fechas)**: al importar, una celda de fecha solo se acepta si es fecha de Excel, texto `AAAA-MM-DD` o `dd/mm/aaaa`; antes un texto raro o un número se guardaba truncado como basura. Pendientes conocidos de la auditoría: los cuatro formatos de fecha del libro son distintos, S/T no tienen validación y borrar una fecha en un lado no la borra en el otro.

## v1.3.18 — 2026-10-01
- **Un solo "Cerrar sesión"**: en la consola de escritorio había dos botones; el de texto solo cerraba la sesión de supervisor y mandaba a /admin. Se quitó; el icono de salida ahora cierra también la sesión de supervisor y lleva a /login.

## v1.3.17 — 2026-10-01
- **Pantalla de inicio de sesión rediseñada**: mobile-first (una columna, campos de 48 px y 16 px para que iOS no haga zoom) y vista de escritorio de dos paneles (marca + formulario). Tema **claro y oscuro** con botón sol/luna; recuerda tu elección (`tqt.tema`, el mismo de la app) y, si nunca elegiste, usa el del sistema.

## v1.3.16 — 2026-10-01
- **Inicio de sesión con correo y contraseña en TODA la app.** Sin sesión no abre nada: ni las páginas (redirigen a `/login`), ni la API (401), ni el WebSocket (se rechaza), ni los archivos JS/HTML. Solo son públicos `/login`, `/api/auth/login`, `/api/health` (Docker) y los certificados `/cert` y `/ca` (los celulares los instalan antes de entrar), más CSS, fuentes e iconos.
- Cuentas iniciales: `developer@`, `developer4@`, `developer5@` y `developer6@skyguardian.mx` con la contraseña inicial acordada; la pantalla ofrece cambiarla al entrar y desde el candado de la consola (`/login?cambiar=1`). Mínimo 10 caracteres. Las contraseñas se guardan con PBKDF2-SHA256 (600,000 iteraciones y sal); nunca en claro.
- Sesión: cookie firmada `tqt_sesion` (HttpOnly, Secure, SameSite=Lax, 12 h). Cambiar la contraseña o desactivar la cuenta invalida todas sus sesiones. Límite de intentos por equipo y por correo (5 fallos = 5 min) con retardo uniforme y un solo mensaje para "correo desconocido" y "clave incorrecta". Botón de cerrar sesión en móvil y consola.
- La contraseña de supervisor de `/admin` sigue como segunda capa. `/api/config` ahora exige sesión; el healthcheck de Docker usa `/api/health`.
- Pruebas: 17 nuevas (`test_auth_seguridad.py`: recorren TODAS las rutas del esquema sin sesión, cookies manipuladas o vencidas, WebSocket, bloqueo, cambio de clave, cuenta desactivada) y un e2e en Chrome (`tests/e2e/login_flujo.py`). Los demás scripts de `tests/e2e/` que hablan con la API necesitan iniciar sesión primero.

## v1.2.16 — 2026-10-01
- **Fechas de llegada, finalizado y entrega + gabinete (Quintalock / Translock)** por tarjeta. Llegada y finalizado se llenan solas (disparadores de la base: llegada = recepción confirmada de sus placas; finalizado = el día en que la tarjeta queda con R1+R2+R3 y la MAC de R1 y R2) y todas se pueden corregir a mano. En Tarjetas, el panel de cada tarjeta tiene "Fechas y entrega" con "Marcar entregada hoy"; la tabla muestra Entrega y Gabinete. `PATCH /api/tarjetas/{id}` acepta `fecha_llegada`, `fecha_finalizado`, `fecha_real` (entrega) y `gabinete`.
- **Excel**: exporta Gabinete a Producción!L (la lista Translock/Quintalock de la plantilla), la entrega a K y agrega las columnas "Fecha Llegada" y "Fecha Finalizado" (S y T, con el estilo de las demás) si el libro no las tiene; la importación las lee de vuelta (también de Excel anteriores). Cierra el pendiente "Gabinete no se guardaba".
- Bases anteriores se migran solas (columnas + fechas retroactivas).

## v1.2.15 — 2026-09-30
- **Etiquetas DYMO**: QR de vuelta a 20.8 mm (módulo de 6 puntos) y texto más grande (9.5 pt, antes 8); zona segura 1.5 mm. "Imprimir lote en DYMO…" abre una ventana con una casilla por tarjeta (con buscador, "Marcar todas", "Quitar todas" y "Solo con MAC") para imprimir solo las elegidas.
- **Resumen y estados de tarjetas**: una tarjeta sin R3 ya no esconde el avance de las MAC. Nuevas tarjetas "Con MAC", "Sin MAC" y "Falta placa" (conteos independientes); estado "Sin MAC: R1, R2 · falta R3". "Incompletas" pasa a llamarse "Falta placa". El conteo "Sin MAC (R1/R2)" del Resumen usa la misma regla que Inventario y que MAC y firmware.
- **Datos siempre al día**: todas las pantallas (consola y móviles) se resincronizan al reconectarse el WebSocket, al volver a la pestaña y cada 45 s; Excel muestra el conteo real de tarjetas; importar Excel avisa a las demás pantallas (`EXCEL_IMPORTADO`); Programar y Consultar también reaccionan a placas recibidas y recepciones confirmadas.

## v1.2.14 — 2026-09-30
- **La etiqueta impresa ahora sí crece**: el servicio DLS dibuja el `BarcodeObject` con un tamaño fijo (máx. 16 mm) e ignora la caja del diseño, por eso la zona segura de 1.5 mm no cambiaba nada. El QR se envía como imagen 1 bit a 300 dpi con módulos de 7 puntos exactos (24.3 mm, antes 16); verificado que decodifica igual.
- **Vista previa fiel**: zona segura 1.5 mm, texto Consolas 8.5 pt negrita, 4 líneas seguidas y QR de 7 puntos (antes mostraba 3 mm / 7.5 pt / 20.8 mm).
- **Etiquetas DYMO**: tarjetas ordenadas de menor a mayor y nuevo campo "Buscar pareja" para teclear el número (p. ej. `21` → 0021, 0121…) y encontrar la etiqueta más rápido.
- Dockerfile: el `chown` del toolchain ESP32 se hace antes de copiar la app (capa cacheada); los rebuilds ya no duplican varios GB.

## v1.2.13 — 2026-09-30
- **Corregida la impresión DYMO (error "PrintLabel … Error: 400")**. Causa: la PC tiene **DYMO Label Software v8** (servicio DLS, LabelWriter 450), que solo entiende etiquetas `<DieCutLabel>`; la app mandaba el XML de DYMO Connect (`<DesktopLabel>`) y además el XML v8 propio era inválido (`<Font>` en vez de `<TextFont>` en el código QR, `Id` y orientación distintos a los de las etiquetas reales de DYMO). Ahora el XML v8 replica el de una etiqueta 30334 real (`Small30334`, 3240×1800 twips) y se valida contra `RenderLabel`.
- Imprimir prueba primero el formato v8 y, si el servicio lo rechaza, el de DYMO Connect; sirve con cualquiera de los dos programas. "Abrir en DYMO" y el ZIP descargan `.label` (lo abren DYMO Label y DYMO Connect).
- **Etiqueta más grande**: zona segura de 3 → 1.5 mm (54×29 mm útiles), QR con módulo de 7 puntos (24.3 mm, antes 20.8) y texto a 8.5 pt (antes 8).

## v1.2.12 — 2026-09-29
- **Programar R1/R2 por USB desde la consola de escritorio**: en "MAC y firmware" (`/monitor`), con una placa pendiente, un botón nuevo compila el firmware correcto (backend, `arduino-cli` horneado en la imagen Docker, placa `esp32:esp32:esp32doit-devkit-v1`) y lo flashea directo por USB desde el navegador (Web Serial, sin Arduino IDE ni instalar nada; requiere Chrome/Edge de escritorio). Muestra el registro en vivo para ver cuándo la tarjeta ya está en modo programador y lista para flashear. Al terminar, lee la MAC por el mismo puerto serial y la guarda sola. Reemplaza: editar el `.ino` a mano → compilar/subir con Arduino IDE → abrir el monitor serial → leer la MAC → teclearla.
- El firmware STM32 "R1 Principal" sigue siendo manual con STM32CubeIDE (no está cubierto por esta versión).
- `.ino` de R1 y R2 versionados en `firmware/` dentro del repo (ver `firmware/README.md` para cómo actualizarlos).

## v1.1.12 — 2026-09-25
- **Excel = plantilla de referencia con Botón R3**: la plantilla mensual ahora es `Control_Produccion_TQT_Septiembre.xlsx` tal cual (Producción!H `Botón R3` con lista de disponibles `O3#`, Catálogo PCB K:M con las R3 sin MAC y `O3 = FILTER` de disponibles, Etiquetas!G apunta a Producción!I). Se conservan fórmulas (2,211), tablas, validaciones (incluidas x14 y ANCHORARRAY), formato condicional, `FILTER` dinámico (`cm="1"` + `metadata.xml`) y `fullCalcOnLoad`.
- **Exportar**: escribe la R3 de cada tarjeta en Producción!H y las R3 en Catálogo K/L (sin MAC); los firmwares nuevos van a las listas O/Q. Excel de la versión anterior (sin R3) se sigue exportando en su layout.
- **Importar**: detecta el layout por el encabezado `Botón R3`, valida encabezados exactos (error claro), carga R3 y **reporta conflictos** (R3 repetida, inexistente en el catálogo o con MAC) en vez de ignorarlos. Compatible con Excel anteriores sin R3.
- Pendiente conocido: Gabinete (Producción!L) no se guarda en la BD, por lo que no se importa/exporta.

## v1.1.11 — 2026-09-24
- **Consultar, terminada (celular y PC)**: ahora sí se puede buscar por **número de tarjeta** (`0011`, `11` o `#11`), como prometía la pantalla; antes respondía «No reconozco el código». Si aún no hay tarjeta con ese número, muestra las **placas con esa serie** (R1/R2/R3) con el aviso «Sin tarjeta» y un acceso directo a emparejar. API: `GET /api/consulta?codigo=0011` (`origen: "tarjeta"` o `"serie"`).
- **Celular**: consultas recientes como botones en la pantalla vacía; textos más claros (errores «No encontramos ese código» / «No se reconoce ese código», ayuda con ejemplos).

## v1.1.10 — 2026-09-24
- **Consola de PC > Tarjetas, completa**: con el lote sin tarjetas ya no queda en blanco. Nueva sección **«Por emparejar»** con las placas sueltas y una vista previa de lo que se creará (parejas, impares y R3 según el modo elegido), con «Unir» por pareja y **«Armar a mano (impar)»**. En el detalle de cada tarjeta: **Asignar / Cambiar / Quitar** R1, R2 y R3 desde una lista de placas sueltas con búsqueda.
- **Celular > Emparejar, en orden de avance**: primero las **tarjetas ya emparejadas** (por número), luego las listas para emparejar, las impares y al final las incompletas.

## v1.1.9 — 2026-09-24
- **Cómo emparejar las R3 (elegible)**: **Manual** (por defecto): «Emparejar todas» solo une R1 + R2 y la R3 se asigna a mano en cada tarjeta. **Automático (par e impar)**: la R3 del mismo número, o la siguiente que sobre en las impares, y monta las R3 que llegaron después. Selector en el celular (Emparejar) y en la consola de PC (Tarjetas); se recuerda por equipo. API: `r3: "manual"|"auto"` en `POST /api/emparejar/auto` y `GET /api/emparejar/sugerencias`.

## v1.1.8 — 2026-09-24
- **Emparejar en dos tiempos y en orden numérico**: primero las parejas (R1 + R2 del mismo número, con su R3 si está) y después las **impares** con lo que sobra: la R1 más baja con la R2 más baja (p. ej. R1 0018 + R2 0021; la R3 del mismo número o, si no hay, la siguiente que sobre). Lo que queda sin par se deja suelto. La pantalla Emparejar muestra la sección «Impares» y el botón cuenta todo lo que se va a hacer.
- **R3 que llegan después**: «Emparejar todas» (celular y consola de PC) monta la R3 disponible en la tarjeta del mismo número que aún no la tenía, sin borrar sus pruebas. Antes las tarjetas ya creadas nunca recibían las R3 recibidas más tarde y había que asignarlas una a una.
- **Resumen de la consola**: ya no dice «Todo en orden, todas las tarjetas están completas y con MAC» cuando el lote no tiene tarjetas (con 0 tarjetas todo se cumplía en vacío). Ahora avisa «Todavía no hay tarjetas» y cuántas placas sueltas faltan por emparejar, con un acceso directo.

## v1.1.7 — 2026-09-24
- **Editar una placa ya emparejada**: los botones R2/R3 del tipo estaban bloqueados cuando la placa estaba en una tarjeta. Ahora se puede cambiar el tipo: al guardar la placa sale de su tarjeta y queda suelta con el tipo nuevo (todo o nada; si el nombre nuevo ya existe no se cambia nada).
- **Desemparejar** en masa: `POST /api/tarjetas/disolver` (tarjetas elegidas o `todas` del lote; omite las que tienen pruebas salvo `forzar`). En la consola de PC (Tarjetas): selección múltiple, «Desemparejar», «Desemparejar todas» y «Desemparejar» en el detalle de cada tarjeta. En el celular (Emparejar): «Desemparejar todas» (una a una ya existía en cada tarjeta).
- **Consola de PC**: botón «Emparejar completas» en Tarjetas (antes solo se podía emparejar desde el celular).

## v1.1.6 — 2026-09-24
- **Excel exportado aún más idéntico a la plantilla**: la hoja Pruebas conserva sus 500 fórmulas de matriz dinámica (`cm="1"` + `metadata.xml`); antes Excel las mostraba como fórmulas de matriz heredadas `{=...}`. Se comparó contra `Control_Produccion_TQT_Septiembre.xlsx` (idéntico a la plantilla): mismas 4 hojas, tablas, validaciones, formatos condicionales, anchos, vistas y fórmulas. Lo único que no se copia es el panel de un complemento de Excel (`webextensions`) y los valores en caché (Excel recalcula al abrir).

## v1.1.5 — 2026-09-24
- **Cada persona ve solo su lote de recepción**: antes, con varios celulares escaneando a la vez, todos veían el total combinado y cualquiera podía confirmar el lote de los demás. Ahora cada equipo lleva una marca anónima (sin cuentas ni contraseñas) y su contador, su lista, sus avisos de series faltantes y el botón "Confirmar lote" solo incluyen lo que escaneó ese equipo. Las placas confirmadas siguen siendo comunes (inventario, emparejar, consola). Las que estaban sin confirmar antes de actualizar las ven todos.

## v1.1.4 — 2026-09-24
- **Varias personas a la vez**: verificado con carga real (16 celulares escaneando y programando en paralelo, 5 sesiones de administración simultáneas e independientes) sin errores ni duplicados (`tests/e2e/multisesion.py`).
- **Bloqueo por intentos fallidos por equipo**: dentro de Docker todos los equipos llegan con la misma IP y 5 fallos de una persona bloqueaban el acceso de administración a todos. Ahora cada equipo lleva una marca anónima (cookie `tqt_cid`) y se bloquea solo el que se equivoca; hay un tope global (30 fallos) contra quien intente saltarse el límite.

## v1.1.3 — 2026-09-24
- **Exportar a Excel con la estructura idéntica a `Control_Produccion_TQT_[Mes].xlsx`** en cualquier situación: las tarjetas salen emparejadas o no, con o sin MAC, con o sin R3 (la plantilla no tiene R3, así que no se agregan columnas ni texto), incompletas (solo R1 o solo R2) y todas las **placas R1/R2 del inventario** aparecen en el Catálogo PCB aunque no estén en una tarjeta, no tengan MAC o no estén confirmadas (la fórmula del Excel las marca SUELTA). Mismas 4 hojas, las 2,110 fórmulas, validaciones y formatos; si una tarjeta no tiene R1, la columna B conserva su fórmula. La plantilla admite 100 tarjetas y 100 placas por tipo: si hay más, avisa cuáles no caben (siguen en la base de datos).

## v1.1.2 — 2026-09-24
- **La contraseña ya solo se pide en la zona de administración** (`/admin`, donde se borran tarjetas/PCB, se vacían lotes y se exporta). La consola de PC (`/monitor`), las pantallas del celular y las acciones de lote (usar/crear lote, sincronizar Excel) abren sin contraseña.
- **Cámara**: si la cámara elegida no abre (cámara virtual o infrarroja de una laptop, o una trasera/frontal que el equipo no tiene), el escáner la olvida y vuelve a una que funcione; ya no queda atascado en "La cámara está ocupada".

## v1.1.1 — 2026-09-24
Primera versión versionada en el repositorio. Reúne todo lo construido desde la v1.0.0 (asistente de 4 pasos con MAC escaneada).

### Flujo real de planta
- **Recibir** (celular, cámara): registro automático de cada PCB al pasar por la cámara (QR grabado blanco sobre negro, invertido; contiene `TQT-R3-V30-0084`). Lote de recepción que se confirma, edita o elimina; alta manual de las que no traen QR.
- **Emparejar**: R1+R2+R3 por número, tarjetas "impares", reemplazo de placas falladas.
- **Programar**: MAC de R1 y R2 tecleada (la R3 no lleva MAC ni firmware) y **versión de firmware** con catálogo del Excel (Principal `2, 3.2, 3.3, 4.0, 4.1, 4.2`; Respaldo `2, 2.1`).
- **Consultar**: al escanear la etiqueta DYMO (4 líneas), el QR de una PCB o una MAC, ficha completa: pareja, MAC, *Hardware V30*, *Firmware*.
- El `V30` es la **versión de hardware**; el firmware es aparte.

### Consola de escritorio (PC, sin cámara)
- La PC entra sola a `/monitor`: Resumen, Inventario de PCB, Tarjetas, **MAC y firmware** (captura con teclado, pegado masivo con vista previa, corrección), Consultar, Lotes y Excel. Atajos de teclado, modo claro/oscuro.
- "MAC guardadas hoy" cuenta a **todos los operarios** (sale del servidor).
- Selector de lote en el encabezado móvil y en la consola; cambiar de lote afecta a todos.
- La versión se muestra en el pie (móvil) y en la barra lateral (consola).

### Administración y seguridad
- `/admin` con contraseña (`TQT_ADMIN_PASSWORD`): borrar tarjetas/PCB, vaciar lote, borrado total (con respaldo previo), exportar Excel, cambiar clave.
- **Movimientos**: historial de lo que se hizo (altas, ediciones, eliminaciones, sesiones, Excel); "Borrar TODO" no lo borra.
- La consola y las acciones de supervisor exigen sesión; cookie `tqt_admin` (HttpOnly, Secure, SameSite=Strict).
- Cierre de sesión claro (sin bucle de contraseñas).
- Cabeceras de seguridad, protección contra peticiones de otros orígenes, rutas de archivos restringidas.

### HTTPS sin aviso de "sitio no seguro"
- Autoridad certificadora local (`certs/ca.pem`) que firma el certificado del servidor; se instala una vez por dispositivo (`instalar_certificado.ps1`, ruta `/cert`). Sigue valiendo si cambia la IP.

### Excel y etiquetas
- Sincronización con la plantilla mensual sin romper fórmulas ni validaciones; el firmware llega a `Producción!D/G` y las versiones nuevas a las listas.
- Etiqueta **DYMO 30334** (57×32 mm) con la trama de 4 líneas (nombre R1, MAC, nombre R2, MAC) e impresión con DYMO Connect.

### Despliegue
- Docker (`desplegar.ps1`, `docker-compose.yml`), respaldos (`respaldar.ps1`), guía en `docs/DESPLIEGUE.md`.

### Quitado
- La sección **Pruebas** (páginas, API y enlaces). Se conserva solo la tabla interna y la hoja `Pruebas` de la plantilla Excel.

## v1.0.0
Versión inicial: asistente de escaneo de 4 pasos (R1 → MAC → R2 → MAC), monitor y sincronización básica con Excel.
