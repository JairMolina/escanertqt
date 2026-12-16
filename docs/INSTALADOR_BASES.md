# Instalador TQT 1.2.0 para Windows x64

Abrir `Instalar_TQT_Bases_1.2.0.exe` y pulsar **Instalar TQT y preparar J-Link**. Incluye Python, esptool y 11 bases; el operador no instala Python. Copia el programa, comprueba su SHA-256 y crea accesos en Inicio y, opcionalmente, en el escritorio. Después se abre el programador y consulta la identidad de la tarjeta por USB; completa tarjeta/HW/micro cuando la respuesta es compatible.

La instalación TQT se realiza por usuario en `%LOCALAPPDATA%\TQT\ProgramadorBases\apps\1.2.0`. Conserva la versión anterior y actualiza el acceso directo. No reemplaza otra compilación diferente de la misma versión. **Preparar laptop** permite volver al asistente desde el programa. Esa opción se deshabilita mientras se programa una tarjeta.

## Progreso y detección 1.2.0

La salida del trabajador se lee incrementalmente durante su ejecución. Se conservan los registros locales y se eliminan secuencias ANSI de la vista; soporta actualizaciones con retorno de carro y UTF-8 entre fragmentos. La barra muestra el porcentaje de escritura reportado por esptool, alternando actividad durante conexión/borrado/verificación. Un hash parcial no se presenta como éxito global. STM32 conserva su grabación/lectura originales y muestra actividad, sin porcentaje estimado.

Al abrir y cambiar los puertos en reposo, prefiere un único adaptador USB; con varios no adivina. Consulta únicamente `INFO\n` a 115200 con DTR/RTS desactivados, según los manejadores originales de R1 ESP32 5.0, R2 4.2 y R3 2.0. No envía comandos de relevadores, reset, escritura, borrado ni eFuses. La consulta termina y cierra el puerto antes de habilitar la programación. Un puerto ocupado indica cerrar el otro monitor. No se consulta mientras se programa.

Solo una respuesta `TQT_INFO` completa, de R1/R2/R3 con HW y variante ESP32 presentes en el catálogo, permite completar los campos. Nombre/perfil de tarjetas contradictorios se rechazan. Se lee el HW declarado por el firmware; no certifica eléctricamente el PCB. Una tarjeta vacía, en BOOT o sin ese comando requiere selección manual según su serigrafía. J-Link/STM32 tampoco identifica el modelo TQT/HW por el UID del micro. El modo serie conserva el modelo/HW elegidos.

Se verifican con proceso real de prueba la entrega de salida antes de terminar (el hijo espera una confirmación del receptor), timeout sin éxito, fragmentos ANSI/UTF-8, selección de puertos, identidades y liberación serial simulada. La GUI se revisa con dependencias simuladas y título QA SIN HARDWARE; esas simulaciones no se incluyen en el instalador. No equivalen a una programación física. El titular confirmó que la grabación ESP32 con 1.1.1 funcionó.

## Corrección serial 1.1.1

En 1.1.0 la identificación leía la MAC, elevaba el baud ROM a 460800 y terminaba con `--after no-reset`. El proceso separado de escritura volvía a sincronizar a 115200: fallaba con `No serial data received` antes de borrar o escribir. Los registros locales aportados de R1 HW 2.0 y 3.0 confirman esa secuencia. La 1.1.1 mantiene **115200 / sin stub** durante la identificación y conserva **460800 / con stub** para grabar. Se conservan BOOT + RESET, el control de identidad, los hashes y el flujo STM32.

La prueba `tests/test_base_serial_transport.py` usa el CLI real esptool 5.1.0 con una ROM simulada que conserva su baud entre procesos. Reproduce el fallo anterior antes de escribir y comprueba la identificación seguida de grabación sin reset intermedio con la corrección. Solo el transporte/hardware se simula; no se declara programación física por esa prueba. Contrato de conexión inicial y transferencia: [Espressif, Basic Options](https://docs.espressif.com/projects/esptool/en/latest/esp32/esptool/basic-options.html).

## J-Link

- Busca J-Link en PATH, SEGGER, STM32CubeIDE y la instalación SEGGER del usuario. Si existe, lo conserva y no ejecuta otro instalador.
- Si falta, utiliza el instalador original incluido en la copia privada, uno seleccionado por el operador, uno junto al ejecutable o la copia local guardada anteriormente.
- Si no hay instalador disponible, descarga por HTTPS desde [SEGGER](https://www.segger.com/downloads/jlink/JLink_Windows_x86_64.exe), después de marcar la aceptación de sus términos. Solo admite redirecciones HTTPS a dominios SEGGER.
- Antes de usarlo exige archivo ejecutable, tamaño válido y firma Authenticode con estado **Valid** y editor SEGGER Microcontroller GmbH. No ejecuta HTML ni archivos con firma inválida.
- Abre el instalador original interactivo: el operador completa la licencia y los permisos de Windows. Sin instalación silenciosa, cambios de políticas de seguridad ni actualización automática de DLL de otros programas. Al terminar vuelve a buscar J-Link; informa si falta o requiere reiniciar.

**Guardar J-Link para uso sin Internet** descarga y verifica el instalador sin instalarlo. La caché se guarda en `%LOCALAPPDATA%\TQT\ProgramadorBases\installers`. La validación de confianza de Windows puede necesitar conectividad en una laptop nueva; no se omite si Windows no puede confirmar la firma. El asistente enumera puertos USB/serial, pero no puede certificar un controlador sin el adaptador conectado ni instala indiscriminadamente controladores seriales.

Opciones documentadas por [SEGGER J-Link Installer](https://kb.segger.com/J-Link_Installer): `-InstUSBDriver=1`, `-StartDLLUpdater=0`, `-UpdateExisting=0`. Los derechos de uso de SEGGER y los permisos administrativos de Windows se conservan; el uso personal no los elimina.

## Compilaciones

```powershell
# Normal: descarga oficial cuando falta J-Link.
.\station\base_programmer\build.ps1 -Python C:\ruta\venv\Scripts\python.exe

# Copia privada: incluye el instalador original previamente descargado.
.\station\base_programmer\build.ps1 -Python C:\ruta\venv\Scripts\python.exe -JLinkInstaller C:\ruta\JLink_Windows_x86_64.exe
```

La normal queda en `dist`; la privada en `private-dist` con `private_payload=true` en `release.json`. `vendor` y `private-dist` están excluidos de Git/Docker. La API web rechaza manifiestos privados y entrega la normal con nombre `Instalar_TQT_Bases.exe`, que abre el asistente. Con nombre `TQT_Programador_Bases.exe` abre directamente el programador; también acepta `--setup`.

El instalador SEGGER se descargó de su página oficial el 2026-12-15, sin modificarlo: 90 121 520 bytes, SHA-256 `2d409cbb2c7ff994f81164c9df13e67e9319ea8579fbca1d282ba9d6bc22cd41`, Authenticode **Valid / SEGGER Microcontroller GmbH**. No se incorpora al repositorio ni a la publicación web.

## Verificación y límites

Pruebas aisladas de aceptación antes de descargar, dominios/HTTPS, rechazo de HTML y firmas inválidas, caché, copia idempotente, detección por usuario y ejecución interactiva. Pruebas HTTP de autenticación, checksum, manifiesto inválido, rechazo de paquete privado y nombre del instalador. Autocomprobación de los ejecutables compilados con 11 bases y cero escrituras; GUI real del asistente y detección del J-Link de CubeIDE verificadas en esta laptop. Copia instalada en carpeta de QA comprobada como ejecutable independiente.

Se probó la descarga oficial y su firma real; no se reinstaló SEGGER porque esta laptop ya lo tiene. Quedan pendientes la instalación SEGGER completa en una laptop limpia, su controlador USB y la primera programación física con este instalador. No se declara certificada una laptop sin realizar esas comprobaciones. La web preparada 1.4.141 no se despliega por crear este instalador.
