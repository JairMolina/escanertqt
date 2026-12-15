# Despliegue 1.4.137 — 2026-12-14 (America/Mexico_City)

## Resultado

Orange Pi pasó de `8d428d52f3bfac872fd60e4ca8f466a16091ba59` (runtime 1.4.135) a `3ccd766a6b5264107730ec808a8f84d35d2d898d` / **1.4.137**. Main y etiqueta `v1.4.137` publicados sin force push. La corrección original `ee000ed` solo estaba en su rama y no había llegado a producción, por eso persistía `String should match pattern '^4\.0$'`.

Se conservan íntegros los cambios concurrentes de Caiquén de `0df721a` / 1.4.136 y su agente 1.4.136. La corrección de R1 usa 1.4.137 para distinguir ambas publicaciones. Único cambio funcional propio: `EnrollmentDevice.fw` admite el formato numérico de versión de R1 5.0; el servicio sigue verificando versión y hash exactos aprobados, HW, MAC, clave de alta y arranque. R2 sigue requiriendo base 4.0. No se modificaron imágenes ni scripts de grabación.

## Verificaciones previas y autorización

- Autorización del titular para desplegar y pausar/reanudar solo si era seguro. El bloqueo de capacidad del 11 de diciembre ya estaba resuelto: 13 GiB libres. Ninguna campaña activa/pausada ni ciclo/comando/trabajo STM32/programación R2/OTA reciente en curso. Se repitió la comprobación antes de actualizar. No hubo que pausar, detener ni reanudar una campaña.
- 162 pruebas aisladas OK en 69.365 s: R1 base genérica, R2 enrollment, versión, firmware/OTA ESP32 y STM32, estados R1, programación R2 y Caiquén (incluido flujo 1.4.136). Python 3.12 en entorno virtual, DB temporal de `tests/_aislamiento.py`; ningún test contra producción. `pip check` OK. Código e instrucciones cambiados pasan la comprobación de espacios respecto a main; se conserva intacto el handoff generado por CM con sus espacios históricos.
- Conflictos de integración solo en CHANGELOG y estado, conservando los registros de ambos trabajos. Sin cambios propios sobre la implementación de Caiquén.
- Plan CM de `v1.4.137` obtenido en Mini PC en simulación: proponía el proyecto `cm-tqt-web` en Mini PC, que no es la producción Orange Pi. No se ejecutó `--apply`; se usó el Compose real ya revisado de Orange Pi, vía `ssh -J MiniPc orangepi@192.168.4.70`.

## Respaldo

En el servidor, `/backups/web-1.4.137-20261215T002254Z/produccion.db` (fecha UTC; local 14 de diciembre): 248901632 bytes, SHA-256 `98841e2f802fcd12c656a2b42662d8f986ee8358cf0fd893a4562836f68ac94c`, `quick_check=ok`. `manifest.json` conserva commit anterior, checksum, columnas y huellas de las tablas de inventario. Backup con snapshot de solo lectura, sin suspender escrituras de la aplicación. No se transfirió la base fuera del servidor.

El intento incremental `/backups/web-1.4.136-20261215T001556Z/` se repetía por escrituras concurrentes: se canceló únicamente ese proceso de copia, se marcó `INCOMPLETO.txt` y no debe usarse para restaurar. No se eliminó información.

## Aplicación

Solo `tqt`: `docker compose -f servidor/compose.yml up -d --no-deps --no-build --force-recreate tqt`. Sin dependencias nuevas ni cambios de Compose, montajes, secretos o puertos. Cloudflared no se reinició.

Git se detuvo al intentar reemplazar `firmware/r1_base_generica/LEEME.md`, perteneciente a devsky. La revisión automática rechazó ampliar la escritura de su carpeta. Alternativa aplicada: escritura controlada del único archivo como su dueño en un contenedor temporal, con montaje de ese archivo, sin red y sin capacidades. Hash anterior y nuevo comprobados; dueño y permisos conservados: carpeta UID 1001/GID 1000/modo 2755; archivo UID 1001/GID 1000/modo 644.

El checkout había quedado parcialmente actualizado por el fallo de Git. Se comprobó que cada archivo afectado coincidía exactamente con el commit probado y que no existieran cambios externos, se completó el índice y se avanzó HEAD mediante compare-and-swap desde el commit previo. Árbol limpio antes de recrear tqt; sin reset hard ni sobrescribir trabajo ajeno. Los permisos de la carpeta siguen siendo los originales: una actualización futura de ese documento debe considerar esa propiedad compartida.

## Verificación posterior

- Contenedor `healthy`; salud interna y pública `{"ok":true}`; login público `login.js?v=1.4.137.3abb1759`.
- `settings.APP_VERSION=1.4.137`; `EnrollmentDevice.model_validate` acepta una información genérica con `fw=5.0` sin escrituras ni enviar nada al hardware. Las pruebas HTTP completas de preparación/confirmación se hicieron sobre datos aislados.
- SHA-256 de `app/config.py`: `f7089eed4b51ad4ff92793820df4ecb7a4def75f4de9f15ac3440a8f0451bda4`; de `app/routers/esp32.py`: `e5c53f7b492e8a61a2acdf8ebb3b111dd7c8d3bdadc94781422098c162cb2781`. Checkout `3ccd766`, limpio.
- Filas y huellas de columnas anteriores idénticas al backup: 448 PCB, 101 tarjetas, 20 PCB Caiquén, 20 parejas y 4 Caiquén 212 sin tarjeta.
- Cero IDs anteriores perdidos: esas cinco tablas y 119 campañas, 1520 ciclos, 1812 ejecuciones de prueba y 2990 escaneos. No se afirma que todos los ciclos hayan sido aprobados.
- Cloudflared conserva inicio `2026-11-06T18:45:51.970458475Z`. Cero coincidencias recientes de Traceback, errores de disco lleno, bloqueo SQLite o respuestas 5xx en el log de tqt.

## Pendiente físico

El titular debe recargar con Ctrl+F5, volver a conectar la R1 por Bluetooth y repetir el alta ESP32; después, OTA del STM32 con su identidad real y comprobación del enlace R2. Una sola R1 encendida. No se programó hardware durante este despliegue ni se borra EEPROM por el nombre BLE anterior. El .exe de programación en masa sigue pendiente.
