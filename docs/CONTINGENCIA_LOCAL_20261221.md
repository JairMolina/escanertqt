# Contingencia: servidor local mientras la Orange Pi no tiene luz

Desde el 2026-12-21. Producción (`https://inventariotqt.site`) no responde y no se puede tocar la Orange Pi. Se trabaja en la PC y, cuando vuelva producción, se le agregan **solo** los cambios hechos aquí, sin pisar los suyos.

**Nunca reemplaces la base de producción con la local.** Se perdería todo lo registrado en producción entre el 18 de diciembre a las 03:00 y el corte.

**Qué ha cambiado en la base desde que empezó la contingencia:** `docs/CONTINGENCIA_CAMBIOS.md` (corte del 2026-12-30 10:45).

## Estado

| Qué | Dónde |
| --- | --- |
| Web local | `https://192.168.3.36:8443`, contenedor `escaner-tqt`, versión 1.4.150 |
| Datos de partida | Respaldo de la Orange Pi del 2026-12-18 03:00 (web 1.4.140), migrado a 1.4.144 |
| Foto base de la fusión | `respaldos/contingencia-20261221/base-fusion-20261218.db`. **No borrarla ni cambiarla**: sin ella no se puede fusionar |
| Base local anterior | `respaldos/contingencia-20261221/base-inicial.db` |
| Extraído del respaldo | `respaldos/contingencia-20261221/orangepi-20261218/` (base, clave de alta, `compose.yml` y `Dockerfile` de producción) |
| Huellas | `respaldos/contingencia-20261221/SHA256.txt` |
| Herramienta | `scripts/fusion_contingencia.py` y `scripts/asegurar_esquema.py` |
| Raspberry | `deploy/raspberry/cambiar_servidor.sh` |

`respaldos/` no se sube a GitHub: contiene datos y claves reales.

## Acceso desde la red local

La web está publicada para toda la red `192.168.3.x` (comprobado el 2026-12-23 16:50).

- **Dirección:** `https://192.168.3.36:8443`, desde cualquier PC o celular en la misma red. Cada persona entra con su cuenta.
- **Aviso de sitio no seguro:** el certificado es propio. En celulares se instala desde `https://192.168.3.36:8443/cert`; en una PC, con `instalar_certificado.ps1`.
- **Firewall:** la regla «Escaner TQT 8443» solo admite la subred local. No se abre a Internet.
- **Si un equipo no entra:** comprobar que tenga una IP `192.168.3.x`; otra red o una WiFi de invitados no llega.
- **La IP viene por DHCP y puede cambiar.** Conviene reservar `192.168.3.36` para esta PC en el módem. Si cambia, dejan de entrar todos, incluida la Raspberry.
- **No ejecutar `desplegar.ps1` durante la contingencia:** reescribe `.env` con solo tres variables y borra `TQT_PUBLIC_URL` y el acceso a Skytec. Para volver a levantar la web: `docker compose up -d --no-build`.

## Varias sesiones trabajando a la vez

Aplica a toda persona o sesión de IA que haga movimientos en la base de contingencia.

1. **Una sola base:** la del contenedor `escaner-tqt` (`/data/db/tqt_produccion.db`). No levantar otra copia para capturar: la fusión solo exporta esta.
2. **Los movimientos se hacen desde la web o su API,** nunca con SQL directo. Para consultar, abrir la base en solo lectura (`file:…?mode=ro`).
3. **No repartir la misma tarjeta** entre dos sesiones: en datos de tarjeta queda lo último que se guarde.
4. **Antes de reiniciar o actualizar el contenedor,** comprobar que no haya pruebas, campañas ni grabaciones Bluetooth activas y avisar a las demás sesiones.
5. **Respaldar** con `respaldar.ps1` al terminar el día y antes de instalar una versión.
6. **Anotar en la Bitácora** fecha, hora, qué se hizo y si viaja en la fusión. Hacer `git pull` antes de editarla y commit y push al terminar, para no pisar la anotación de otra sesión.
7. **Crear candados** desde aquí los crea de verdad en Skytec.
8. **No tocar** `respaldos/contingencia-20261221/`: sin la foto base no hay fusión.

### Pendientes al 2026-12-30 10:45

- **Tarjetas por revisar** (entregas sin capturar y fechas): ver «Por revisar» en `docs/CONTINGENCIA_CAMBIOS.md`.

- **Respaldo diario:** el último es `respaldos/tqt_20261230_1045.db`. Está en esta misma PC y no hay tarea programada.
- **R1 0103:** el inventario ya dice FW 5.0 (30 de diciembre, a petición del usuario), la versión que respondió al aprobar el 21 de diciembre. Su OTA del STM32 nunca se confirmó en la web.
- **Fechas de 0074, 0076, 0098, 0103, 0123 y 0125:** entregadas el 22 de diciembre y finalizadas el 23. Confirmar si el orden es correcto.
- **Firmware de 0018, 0036 y 0083:** la R1 reportó otra versión en su última prueba (4.2, 4.3 y 4.4; el inventario dice 4.3, 4.2 y 5.0). Ya estaba así antes de la contingencia. Puede que se hayan reprogramado después de esa prueba.
- **R1 0050:** revisar si trae la base genérica (`docs/R1_APARECE_0000.md`).
- **R1 0123 y 0098:** vigilarlas por sus pruebas fallidas del 21 de diciembre. Ya están finalizadas.
- **Fecha de la 0064:** se capturó 2026-12-22, pero la app la finalizó con 2026-11-12 (ver Bitácora). Corregirla en la web si no es la real. La 0128 quedó con 2026-12-23.
- **Candados de Skytec:** faltan los de 16 tarjetas: 0046, 0047, 0050, 0054, 0059, 0065, 0066, 0068, 0083, 0086, 0099, 0101, 0107, 0119, 0121 y 0122. La 9999 tampoco tiene.
- **`main` ya incluye la 1.4.148 y la 1.4.149** (29 de diciembre, avance directo), **pero no la 1.4.150**. Si esta rama recibe más cambios, hay que volver a llevarla a `main` antes de fusionar, porque el prompt de fusión despliega `main`.
- **«database is locked»** al imprimir solo el cable R3 (22 de diciembre, dos veces): causa sin investigar. No aparece en el registro del 23 de diciembre, de 09:04 a 16:51. Vigilarlo ahora que habrá más sesiones.

## Reglas mientras se trabaja en local

1. Entra siempre por `https://192.168.3.36:8443`, no por `localhost`: los instaladores de agentes toman la dirección del navegador.
2. La PC debe seguir encendida, con Docker abierto y con la misma IP. Si la IP cambia, hay que actualizar `TQT_HOST_IP` en `.env` y repetir el cambio de la Raspberry.
3. Las contraseñas son las que había el 18 de diciembre. Las cuentas creadas en local **no** se copian a producción.
4. Lo que producción registró del 18 de diciembre a las 03:00 al corte no se ve aquí. Si una placa no aparece, puede darse de alta: al fusionar se reconoce por su MAC, nombre o serie y no se duplica.
5. En tarjetas, activos, parejas AntiJammer y series `X…` de Caiquén, el mismo número puede haberse usado en producción para otra cosa. Esos casos no se fusionan solos: salen en el reporte.
6. El alta de R1 y R2 con base genérica usa en local la misma clave que producción. La clave coincide con las bases del repositorio; se probó con la R1 0128 el 2026-12-21.
7. Sin correo, salvo que se configure en `.env`. Skytec sí está conectado desde el 2026-12-22 (ver Bitácora): lo que se cree ahí es real, no es una copia de pruebas.
8. No actualices ni restaures la base local a mano. Si hubiera que hacerlo, la foto base deja de servir.

Respaldo diario de lo capturado: `powershell -ExecutionPolicy Bypass -File .\respaldar.ps1`.

## Raspberry del banco

**Ya está en modo local desde el 2026-12-21.** El script queda en la carpeta personal de `devsky`. Estos son los comandos para repetirlo:

Desde PowerShell en la PC. Pide la contraseña de la Raspberry (la escribes tú):

```powershell
scp deploy/raspberry/cambiar_servidor.sh devsky@192.168.3.244:
ssh -t devsky@192.168.3.244 "sh cambiar_servidor.sh local https://192.168.3.36:8443 CE:91:30:0E:30:DE:BE:2B:14:09:D3:F4:0A:D1:6F:1D:B3:8C:4F:B8:8C:D4:26:33:EC:92:E1:09:A4:A3:DE:6D"
```

El script comprueba la huella del certificado, aparta la configuración y la cola pendiente de producción, cambia la dirección y reinicia el agente. El agente puede tardar un par de minutos en igualar su versión a la del servidor.

Si `agent.log` muestra 401 o 410, el identificador del agente cambió después del 18 de diciembre. En ese caso, con el certificado ya instalado, usa «Generar comando de instalación» en Pruebas automáticas de la web local. La configuración de producción seguirá apartada.

De regreso, con producción ya respondiendo:

```powershell
ssh -t devsky@192.168.3.244 "sh cambiar_servidor.sh produccion"
```

La **DYMO compartida** es otro servicio de la Raspberry (`tqt-print`, en `/opt/tqt-print`). El mismo script le cambia la dirección con un ajuste aparte de systemd, sin tocar su token ni su código, y «produccion» lo quita. Para cambiar solo la DYMO: `sh cambiar_servidor.sh dymo https://192.168.3.36:8443`.

## Cuando vuelva producción

La Orange Pi arranca sola al volver la luz y puede empezar a recibir capturas. No es problema: la fusión respeta lo que se capture ahí.

### Lista de control

1. Llevar la última versión de esta rama a `main` (hoy falta la 1.4.150).
2. Cerrar lo local, respaldar y regresar la Raspberry a producción.
3. Exportar una sola vez `cambios.db` **desde la base activa de ese momento**. Los paquetes de los ensayos no sirven: se borran.
4. Anotar el ID y el SHA-256 y copiar el paquete directo a la Orange Pi.
5. Completar y entregar `docs/PROMPT_FUSION_PRODUCCION.txt`.
6. Revisar `reporte.md`. Lo capturado en producción desde el 18 de diciembre a las 03:00 no se ha podido ensayar, así que ahí sí pueden salir casos.
7. Comprobar en producción contra las tablas de `docs/CONTINGENCIA_CAMBIOS.md`: por ejemplo, 0019, 0029, 0048 y 0049 finalizadas y entregadas, y la 0103 en FW 5.0. Los totales pueden ser mayores si producción registró algo más.
8. Reservar la foto base, el último respaldo local y el de producción hasta confirmar que todo quedó bien. Quitar del `.env` local el acceso temporal a Skytec.

### 1. Cerrar lo local

Antes, comprueba que `main` tenga la última versión de esta rama: es lo que despliega el prompt de fusión.

Termina o detén campañas, pruebas y programaciones, y deja de capturar en local. Regresa la Raspberry a producción. Después, en Git Bash:

```sh
export MSYS_NO_PATHCONV=1
K=/backups/contingencia-20261221
docker exec -i escaner-tqt python - exportar --base $K/base-fusion-20261218.db --local /data/db/tqt_produccion.db --paquete $K/cambios.db < scripts/fusion_contingencia.py
```

Anota el `id` y el `sha256` que imprime. `cambios.db` lleva **solo** lo agregado, editado o borrado aquí. Contiene claves de placas: cópialo directo al servidor, nunca por GitHub, correo ni chat.

Haz una sola exportación final. Si después se captura algo más en local, vuelve a exportar **antes** de aplicar; no apliques dos paquetes de la misma foto base.

### 2. Aplicar en producción

Copia `cambios.db` a `/home/orangepi/fusion/cambios.db` y entrega a la IA del servidor el prompt `docs/PROMPT_FUSION_PRODUCCION.txt`, con el SHA-256 anotado. Hace, en este orden: despliegue de la versión con la herramienta, esquema completo, ensayo en una copia, respaldo, fusión con la web detenida, verificación y arranque.

Los candados de Skytec creados en local ya existen en Skytec. La fusión solo lleva a producción la marca de que están creados.

### 3. Revisar el reporte

`reporte.md` lista los casos «por revisar». En todos, producción quedó como estaba; decide cada uno y captúralo a mano si procede. Los marcados **CRÍTICO** son claves OTA distintas en cada lado: vale la que tenga grabada la placa, así que no hagas OTA a esa placa hasta resolverlo.

## Cómo decide la fusión

Compara tres versiones de cada registro: la foto base, la local y la de producción.

| Caso | Resultado |
| --- | --- |
| Nuevo en local | Se agrega. Los ID locales empiezan en 5 000 001 y no chocan |
| Editado solo en local | Se aplica |
| Editado solo en producción | No se toca |
| Editado en ambos, datos distintos | Se conservan los dos y se informa como «combinada» |
| Editado en ambos, el mismo dato | **Gana producción**; va al reporte |
| Borrado en local | Se borra solo si producción no lo cambió ni lo usa |
| Borrado en producción y editado en local | Sigue borrado; va al reporte |
| Misma placa dada de alta en ambos | Una sola, con los datos de producción; el historial local se le agrega |
| Mismo número para cosas distintas | Queda la de producción; la local y lo que depende de ella van al reporte |
| Placa y tarjeta, o Caiquén 212 y pareja | Entran juntas o no entra ninguna |

No viajan cuentas, contraseñas, ajustes, agentes, comandos ni la cola de la DYMO. El inventario de materiales se conserva y la web lo concilia sola al abrirlo.

Protecciones: simula por defecto; todo ocurre en una transacción; exige un respaldo nuevo antes de escribir; no se aplica dos veces; se detiene si faltan columnas, si quedarían referencias rotas o si un conteo no cuadra. `verificar` es una comprobación aparte que compara el respaldo con el resultado.

## Bitácora

Se agrega aquí todo cambio que afecte a la base local, la Raspberry o la fusión.

| Fecha | Qué se hizo |
| --- | --- |
| 2026-12-21 10:00 | Copia de la base local anterior (datos del 8 de diciembre): `base-inicial.db` |
| 2026-12-21 10:06 | Se carga la copia de producción del 14 de diciembre, hallada en la papelera. Foto base de ese momento: hoy `base-fusion-OBSOLETA-20261214.db`, **no usarla** |
| 2026-12-21 10:16 | `TQT_PUBLIC_URL=https://inventariotqt.site` en el `.env` local, para que los QR impresos sigan sirviendo |
| 2026-12-21 10:23 | Raspberry al servidor local: agente de pruebas y, después, DYMO compartida |
| 2026-12-21 | Se carga el respaldo del 18 de diciembre, `tqt-20261218T090003589272Z.tar.gz` (SHA-256 `31fc6c1a…14b5`, coincide con su archivo). Antes de reemplazar se comprobó, con la web detenida, que había **0 cambios locales**. Nueva foto base: `base-fusion-20261218.db` |
| 2026-12-21 | Se copia al volumen local la clave de alta de placas (`r2_enrollment_signing.pem`) del mismo respaldo. No viaja en la fusión: la Orange Pi ya la tiene |
| 2026-12-21 10:50–11:04 | Pruebas automáticas bloqueadas por «Identidad/MAC no coincide»: las R1 0076 y 0128 traían la base genérica (`ID 0000`, sin MAC de su R2). No es una falla del servidor local |
| 2026-12-21 11:15–11:17 | R1 0128 (MAC `8C:8C:29:C3:F7:12`): alta del ESP32 por Bluetooth y STM32 a FW 5.0 desde la web. La placa ya reporta `ID 0128`, R2 `0115` y la MAC de esa R2. Primera alta con la clave del respaldo. **Viaja en la fusión.** Pendiente: prueba automática completa, y la 0076 |
| 2026-12-21 11:22–11:27 | Primera prueba de la 0128: «S29 sin MAC», una sola vez (el ESP32 se reinicia al recibir el nombre nuevo). La segunda pasó identidad y primer movimiento, y se trabó por un error del agente con la trama `S38` del FW 5.0 |
| 2026-12-21 | Web y agente 1.4.145 en local: corrige ese error. **Producción necesita 1.4.145 o posterior** para probar R1 en FW 5.0 |
| 2026-12-21 11:40 | Con la 1.4.145, la 0128 (R1 en FW 5.0, R2 0115) **aprobó las 14 etapas**. `Reset_44`, que envía cada prueba, repuso el nombre de la EEPROM: la Raspberry y la laptop la ven por Bluetooth como `TQT_R1_V30_0128`. Pendiente: la 0076. Guía para otros casos: `docs/R1_APARECE_0000.md` |
| 2026-12-21 | Web 1.4.146 en local: al grabar el STM32 de una R1 por Bluetooth se lee y corrige el nombre que anuncia la placa. **Sin confirmar en una placa real:** la 0064 y la 0098 se grabaron después, pero el navegador no había recargado la página y no hay registro de que corriera la corrección |
| 2026-12-21 | Web 1.4.147: se quita el botón manual que traía la 1.4.146; queda solo la corrección automática. La R1 0058 aprobó tres ciclos en FW 5.0. Validación: suite completa de 1331 pruebas sin fallos, 11 de JavaScript y tres agentes (lógica, interfaz y documentación) sin errores. Riesgo aceptado: si no se puede leer el nombre y Windows recuerda la placa como `0000`, se restablece y pierde sus ajustes personalizados |
| 2026-12-21 11:52–12:37 | Parejas 0076 y 0058: R2 a FW 4.2, alta del ESP32 de la R1 y STM32 de 4.9 a 5.0. La 0076 aprobó a las 12:00. La 0058 falló a las 12:16 (sensores `ON=0 OFF=0`) y a las 12:23 (no llegó el S29 final), tuvo tres pruebas no verificadas por un reintento serial, y aprobó cinco ciclos entre las 12:24 y las 12:35. **Viaja en la fusión** |
| 2026-12-21 12:39 | Instalada la web 1.4.147. El agente de la Raspberry se actualizó solo |
| 2026-12-21 12:41–12:50 | Pareja 0064: el inventario decía FW 5.0 (OTA del 15 de diciembre), pero la placa respondió `ID 0000` con FW 4.9. R2 a 4.2, alta y STM32 a 5.0; aprobó a las 12:48. **El FW del inventario no garantiza lo que trae la placa.** **Viaja en la fusión** |
| 2026-12-21 12:57–13:19 | Pareja 0098: R2 a 4.2, alta y STM32 a 5.0. Tres fallos «R1 informó error motor 4» (13:09–13:10), una prueba sin respuesta y otra en la que el perno asentó al segundo intento; aprobó a las 13:17. Vigilar su motor. **Viaja en la fusión** |
| 2026-12-21 13:26–13:28 | Pareja 0103: la R1 responde `ID 0000`, FW 4.9. OTA de la R2 iniciada, **sin terminar** a las 13:31. Pendiente: R2, alta y STM32 de la R1 |
| 2026-12-21 | La DYMO compartida imprimió 8 etiquetas desde el servidor local: aprobadas 0128, 0076, 0058, 0064 y 0098; cable 0128, 0058 y 0103. La cola no viaja en la fusión |
| 2026-12-21 13:33–13:37 | R1 0103: alta 13:33 y OTA del STM32 iniciada 13:35, **sin confirmar**; la prueba arrancó a los pocos segundos. Aprobó a las 13:37. El inventario sigue en 4.4: hay que volver a grabarla. **Viaja en la fusión** |
| 2026-12-21 14:07–14:36 | Pareja 0074: la OTA pendiente de la 0103 bloqueaba el Bluetooth de las demás placas en la pestaña (corregido en 1.4.148). R2 a 4.2, alta y STM32 a 5.0 a las 14:35; aprobó a las 14:36. **Viaja en la fusión** |
| 2026-12-21 17:33–17:43 | R1 0125 con R2 0109: R2 a 4.2, alta y STM32 a 5.0 a las 17:41; aprobó a las 17:43. **Viaja en la fusión** |
| 2026-12-21 17:58–18:18 | R1 0123 con R2 0108: R2 a 4.2, alta y STM32 a 5.0 a las 18:04. Nueve pruebas en total: tres aprobadas (18:08, 18:15 y 18:18), dos fallidas (18:05 y 18:17) y cuatro no verificadas. La última aprobó, pero conviene vigilarla. **Viaja en la fusión** |
| 2026-12-22 | Skytec conectado en local con una cuenta temporal, solo en `.env`. Comparación sin escribir: 99 tarjetas, las 148 marcas locales coinciden con Skytec y faltan los candados de 25 tarjetas. No se creó ninguno. **Al volver producción:** quitar `TQT_SKYTEC_USER` y `TQT_SKYTEC_PASSWORD` del `.env` local |
| 2026-12-22 10:58 | Instalada la web 1.4.148. Los conteos de placas, tarjetas, pruebas, candados y claves no cambiaron; `quick_check` ok. El agente de la Raspberry se actualizó solo. Falta probarla con una placa física |
| 2026-12-21 13:43 | R1 0085 con FW 5.0: prueba aprobada. Etiqueta «Aprobada» impresa a las 13:46. **Viaja en la fusión** |
| 2026-12-21 15:17–17:01 | La DYMO compartida imprime 4 etiquetas libres y 3 de SpeedLocker (0025, 0032 y 0035). La cola no viaja en la fusión |
| 2026-12-22 10:00–10:12 | R3 asignadas: 0123 → R3 0040, 0125 → 0100, 0074 → 0107, 0098 → 0057, 0103 → 0046 y 0076 → 0029. Cada una imprimió sola su etiqueta de cable. A las 10:27 se completan los datos de la 0085. **Viaja en la fusión** |
| 2026-12-22 17:09–17:14 | Tarjeta 0058: candados R1 y R2 creados en Skytec, R3 0066 asignada, gabinete Quintalock y finalizada el 22 de diciembre; su fecha de producción quedó vacía. La etiqueta de cable falló a las 17:10 y a las 17:11 por «database is locked», y salió a las 17:11:19. **Viaja en la fusión** |
| 2026-12-22 17:31 | Prueba de la 0058 detenida a mano: «no verificado». Sus aprobadas del 21 de diciembre siguen registradas |
| 2026-12-23 09:04 | El contenedor local volvió a arrancar, con la misma 1.4.148. No se investigó la causa; `quick_check` ok después |
| 2026-12-23 09:10–09:12 | Tarjetas 0125, 0123, 0103, 0098, 0076 y 0074: candados R1 y R2 creados en Skytec (12) y finalizadas con gabinete Quintalock. Con la 0058 son 14 candados de 7 tarjetas, **reales en Skytec**. **Viaja en la fusión** |
| 2026-12-23 11:19–11:24 | Tarjeta 0128: candados R1 y R2 creados en Skytec (reales), gabinete Quintalock y R3 0079. Tarjeta 0064: gabinete Quintalock y R3 0085. Las dos quedan finalizadas e imprimieron su etiqueta de cable. Se les había capturado 2026-12-22 como fecha de finalizado antes de tener R3; la app borra esa fecha mientras la tarjeta no está finalizada y después pone una automática. **Viaja en la fusión** |
| 2026-12-23 15:59–16:02 | La DYMO compartida imprime 10 etiquetas de tarjeta: 0099, 0122, 0065, 0101, 0121, 0119, 0068, 0066, 0050 y 0107. La cola no viaja en la fusión |
| 2026-12-23 16:50 | **R1 en `0000` corregidas:** las nueve que lo reportaron (0058, 0064, 0074, 0076, 0098, 0103, 0123, 0125 y 0128) responden con su propio número en su última prueba. La 0050 no tiene pruebas en esta base y no se puede confirmar. El arreglo definitivo en el firmware del STM32 sigue pendiente |
| 2026-12-23 16:50 | Acceso por la red local comprobado con la 1.4.148. No hizo falta reinstalar ni reiniciar |
| 2026-12-23 16:51 | Respaldo `respaldos/tqt_20261223_1651.db`, `integrity_check` ok (SHA-256 `dfd7f50a…1779`). La huella de la foto base no cambió |
| 2026-12-23 17:31–17:37 | 20 R3 marcadas como aprobadas. **Viaja en la fusión** |
| 2026-12-23 17:48 – 2026-12-28 15:42 | Pruebas y campañas de las tarjetas 0029, 0048, 0049, 0052 y 0056: 218 pruebas. **Viaja en la fusión** |
| 2026-12-28 16:27–16:46 | R3 asignadas: 0104 → R3 0090, 0048 → 0024, 0029 → 0065 y 0052 → 0055, con su etiqueta de cable. La 0104 y la 0052 quedan finalizadas; la 0029 y la 0048 no, porque les faltan candados. **Viaja en la fusión** |
| 2026-12-29 15:43–15:46 | Se imprimieron 13 etiquetas R3 en la DYMO compartida, antes de instalar la 1.4.149. Solo constan en la cola, que **no viaja** en la fusión: en producción saldrán como pendientes de imprimir |
| 2026-12-29 15:53 | Respaldo `respaldos/tqt_20261229_1547.db` (íntegro) e instalación de la web 1.4.149. Mismos conteos antes y después; `quick_check` ok. Desde aquí las R3 impresas quedan en `dymo_r3_impresas`, que sí viaja |
| 2026-12-29 17:58 | Revisión completa contra la foto base, respaldo `respaldos/tqt_20261229_1758.db` (íntegro) y sexto ensayo de fusión OK. Detalle en `docs/CONTINGENCIA_CAMBIOS.md` |
| 2026-12-30 09:37–09:53 | Tarjetas 0029 y 0048: candados creados en Skytec (4, reales), finalizadas y entregadas. 0052 y 0104 entregadas; la 0104 con gabinete Translock. **Viaja en la fusión** |
| 2026-12-30 09:52–10:00 | Tarjeta 0019: prueba aprobada, que cierra su devolución del 7 de diciembre. Tarjeta 0056: aprobada con advertencias. **Viaja en la fusión** |
| 2026-12-30 10:00 | Respaldo `respaldos/tqt_20261230_1000.db` (íntegro). Con las funciones de la app: R1 0103 a FW 5.0 y 0019 finalizada y entregada el 2026-12-30. **Viaja en la fusión** |
| 2026-12-30 10:12 | Respaldo `respaldos/tqt_20261230_1011.db` (íntegro) e instalación de la web 1.4.150. Mismos conteos antes y después; `quick_check` ok |
| 2026-12-30 10:14–10:32 | Tarjetas 0056 → R3 0076 y 0049 → R3 0097, con su etiqueta de cable y gabinete Translock. Las dos quedan finalizadas; la 0049, además, entregada. **Viaja en la fusión** |
| 2026-12-30 10:45 | Respaldo `respaldos/tqt_20261230_1045.db` (íntegro) y séptimo ensayo de fusión OK. La huella de la foto base no cambió |

### Qué tenía la base local el 2026-12-23 a las 16:50

Corte anterior, se conserva como historial. El vigente está en `docs/CONTINGENCIA_CAMBIOS.md`.

Comparación de la base local, en solo lectura, con `base-fusion-20261218.db`; `quick_check` ok. La huella de la foto base sigue siendo la de `SHA256.txt`.

| Dato | Cambio |
| --- | --- |
| Pruebas TQT | 69 nuevas (1831 → 1900): 16 aprobadas, 23 fallidas y 30 no verificadas; 9733 eventos |
| Campañas y ciclos | 9 y 32 nuevos |
| Programación por Bluetooth | 20 trabajos (19 verificados y el STM32 de la 0103 sin confirmar), 9 altas de R1 y 8 claves OTA nuevas |
| Firmware en inventario | 7 R1 pasan de 4.4 a 5.0: 0058, 0074, 0076, 0098, 0123, 0125 y 0128 |
| R3 asignadas | 9: 0029, 0040, 0046, 0057, 0066, 0079, 0085, 0100 y 0107 |
| Tarjetas | 10 actualizadas: 0058, 0064, 0074, 0076, 0085, 0098, 0103, 0123, 0125 y 0128. De ellas, 9 finalizadas en local (todas menos la 0085) |
| Candados de Skytec | 16 nuevos (148 → 164), de 8 tarjetas |
| Etiquetas de cable R3 hechas | 9 nuevas |
| Consumo de materiales | 198 renglones nuevos: 22 por cada tarjeta finalizada en local |
| Movimientos | 89 nuevos |
| No viajan | Cola de la DYMO (39 etiquetas), agentes, estaciones, comandos y último acceso de usuarios |

No se borró ni se dio de alta ninguna placa o tarjeta en el inventario.

Del respaldo **no** se usaron las contraseñas de correo y Skytec ni el token de Cloudflare. No arrancar `cloudflared` en la PC: habría dos servidores atendiendo el mismo dominio. El `.tar.gz` contiene todas esas claves; guárdalo en privado.

## Evidencia (2026-12-21)

- `tests/test_fusion_contingencia.py`: 21 pruebas con datos sintéticos, OK. Una exige que toda tabla nueva de la web tenga regla de fusión.
- Ensayo a escala real en copias desechables: 78 908 cambios (los del 8 al 14 de diciembre) aplicados sobre la base del 8. Resultado igual a la del 14 en todas las tablas que se fusionan, sin casos por revisar y con `verificar` OK.
- Segundo ensayo con los datos del 14 al 18 de diciembre: 8 186 cambios, con altas, ediciones y borrados. Resultado igual a la base del 18 en todas las tablas que se fusionan, sin casos por revisar y con `verificar` OK.
- Tercer ensayo, con lo registrado en local hasta las 13:30 del 21 de diciembre, aplicado sobre una copia de la foto base: `verificar` OK. El paquete fue solo de ensayo; la exportación final se hace cuando vuelva producción.
- Cuarto ensayo, con lo registrado hasta las 09:25 del 23 de diciembre, aplicado sobre una copia de la foto base: `verificar` OK, 0 casos por revisar y 0 combinadas. No incluye lo que producción haya registrado después del 18 de diciembre. El paquete era de ensayo y se borró.
- Quinto ensayo, con el respaldo de las 16:51 del 23 de diciembre (mismos conteos que la base activa al revisarla): 10 236 cambios sobre una copia de la foto base, `verificar` OK, 0 casos por revisar y 0 incongruencias. Resultado igual a la base local en 56 de las 57 tablas que se fusionan; en `pcb_inventario` solo falta la fecha de actualización de 11 placas, que no viaja sola. Tampoco incluye lo que producción haya registrado después del 18 de diciembre.
- Sexto ensayo, con el respaldo de las 17:58 del 29 de diciembre: 58 705 cambios sobre una copia de la foto base, `verificar` OK, 0 casos por revisar y 0 incongruencias. Al conciliar después fechas y materiales con el código de la web 1.4.149, no cambió nada. Tampoco incluye lo que producción haya registrado después del 18 de diciembre.
- Séptimo ensayo, con el respaldo de las 10:45 del 30 de diciembre y la web 1.4.150: 59 654 cambios sobre una copia de la foto base, `verificar` OK, 0 casos por revisar y 0 incongruencias. Resultado igual a la base local en todas las tablas que se fusionan, también tras conciliar fechas y materiales. Tampoco incluye lo que producción haya registrado después del 18 de diciembre. El paquete era de ensayo y se borró.
- Revisión de la base activa el 23 de diciembre por la tarde: `integrity_check` ok, sin referencias rotas, MAC repetidas, placas en dos tarjetas ni registros borrados desde la foto base.
- Exportación contra el servidor local recién preparado: 0 cambios.
- Script de la Raspberry en Debian 13 con Python 3.13 y un agente simulado, contra el servidor local real: ida, regreso, huella incorrecta y producción caída, OK.
- Los comandos del prompt, de principio a fin, en un Compose desechable con una copia de la base del 8: `VERIFICACIÓN OK` en el ensayo y en la fusión final, web sana al arrancar y segundo intento rechazado.

- Raspberry física cambiada al servidor local el 2026-12-21: agente de pruebas 1.4.144 con el puerto serie conectado y servicio de la DYMO conectado; ambos reciben 200 del servidor local.

Sin probar todavía: la corrección automática del nombre `0000` en una placa real, el regreso de la Raspberry física a producción y la fusión en la Orange Pi.
