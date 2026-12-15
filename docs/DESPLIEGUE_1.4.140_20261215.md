# Despliegue 1.4.140 — 2026-12-15 (America/Mexico_City)

Orange Pi actualizado de `6f47167e2c930583c2aa72a4cd645fe1f13e3716` / 1.4.139 a `d36c0b46e69eccf0cf11bab43f8e4361ac91fca9` / **1.4.140**. Commit publicado en main y etiqueta anotada `v1.4.140`, sin force push. El titular confirmó que había terminado las actualizaciones, que no había pruebas en ejecución y pidió expresamente este despliegue.

## Cambio y verificaciones previas

La vista de programación R1 elige la evidencia STM32 verificada más reciente entre J-Link y OTA, conserva el J-Link anterior como historial y comparte el cálculo de vigencia entre lista y panel. «Actualizada» requiere STM32 y ESP32 vigentes; el panel identifica qué micro falta. Las nuevas confirmaciones OTA STM32 guardan su fecha de verificación en el resultado JSON existente, sin migrar el esquema. No cambian binarios, protocolos, dependencias, configuración de Compose ni el agente Windows; se conservan los cambios Caiquén de 1.4.139.

Antes de publicar: 108 pruebas Python aisladas OK (43.923 s), 17 escenarios Playwright OK (9 estados duales y 8 regresiones), escritorio 1440 y móvil 390, sin errores JS, escrituras de hardware ni desborde móvil. Sintaxis Node y diff sin errores. Detalle en CODEX_ESTADO.md. No se repitieron pruebas de aplicación después de añadir únicamente este registro documental.

## Plan, respaldo y aplicación

`cm deploy run TQT-Web --tag v1.4.140` ejecutado realmente en Mini PC en simulación; resolvió el commit correcto pero proponía el proyecto Compose `cm-tqt-web` de Mini PC. Ese destino no es producción Orange Pi: no se ejecutó `--apply`. Se usó el Compose real existente y revisado del servidor, accediendo mediante SSH con salto por Mini PC.

Preflight: checkout limpio en el commit anterior, Compose válido, 11 GiB disponibles, servicio saludable. El respaldo contiene exclusivamente código versionado del commit anterior: `/backups/code-1.4.140-20261215T175012Z/source-1.4.139.tar.gz`, 25 536 270 bytes, SHA-256 `723ac97644a5b244d435278d8824cbc0cbdff0b44e78944a5ce3caccc82053cc`. Manifest guardado y checksum vuelto a comprobar en el servidor. No se consultó ni copió la DB de producción, no se transfirió el respaldo y no se alteraron sus datos. La restricción de diagnóstico previa se respetó; para disponibilidad se usó la confirmación explícita del titular.

Se comprobaron el HEAD anterior, árbol limpio, main remoto y etiqueta esperados antes del avance fast-forward. Único servicio recreado:

```sh
docker compose -f servidor/compose.yml up -d --no-deps --no-build --force-recreate tqt
```

No se modificaron secretos, puertos, montajes ni Cloudflare. No hubo programación o comandos físicos a tarjetas. El código previo queda respaldado para volver a 1.4.139 sin restaurar la base; no hay cambios de esquema que revertir.

## Evidencia posterior

- Checkout de producción limpio en `d36c0b4`; contenedor `running`, `healthy`.
- Salud interna `http://127.0.0.1:8080/api/health` y pública `https://inventariotqt.site/api/health`: `{"ok":true}`.
- Login público sirve `login.js?v=1.4.140.3abb1759`; configuración cargada del contenedor: `settings.APP_VERSION=1.4.140`.
- SHA-256 del código montado coincide exactamente con los blobs del commit probado (las copias Windows tienen finales de línea distintos):

| Archivo | SHA-256 |
| --- | --- |
| app/config.py | d9a882793ff398c19c6523e405b011d2bb39e794cc0f512c8cd7447090f46502 |
| app/services/stm32_programming.py | d48e38f9cf32f5f0f28181deea7b2cfd2baee6be7052ee65be906d394f4244d1 |
| app/services/esp32_ota.py | 2e7f6c4871855f0e35eb84849f59503fca3c5eb4d90bae8f9f69096c4770714f |
| app/static/js/stm32_programacion.js | 0f1dc5dd2c3307e939a9fcceacc9f14dfce3a8aaf73a8a17fb8c3239a3f32b32 |
| app/static/js/prog_estado.js | 119894f9bdc46aae00612f4e16f29c6d16ef17a08c89ce3db161d5f1ff158e57 |
| app/static/css/sec_programacion.css | 98126155950cb3e30ac49429b9b9293a4c09280d5bdc34513d1992bc4ec17382 |

- Cero coincidencias recientes en el log de tqt para Traceback, SQLite bloqueado, disco lleno o respuestas HTTP 5xx.
- Cloudflared conserva `StartedAt=2026-11-06T18:45:51.970458475Z`: no se reinició.

La presentación del estado se comprobó con datos sintéticos en Playwright. No se leyó la ficha autenticada de la unidad física durante este despliegue; corresponde al titular recargar con Ctrl+F5 y revisar su R1. No hace falta volver a programar tarjetas por este cambio de web.
