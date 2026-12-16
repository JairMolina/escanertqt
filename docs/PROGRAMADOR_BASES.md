# Programador de bases TQT 1.2.0 — Windows

Un solo ejecutable, sin instalar Python, Arduino ni esptool. Incluye las bases, sus SHA-256, esptool 5.1.0 y la interfaz. El instalador 1.1.0 prepara los accesos y revisa J-Link. Existe una compilación normal con descarga oficial y una copia privada con el instalador original SEGGER incluido, solicitada para uso personal. La copia privada queda fuera de Git, Docker y de la descarga web. Para ESP32 necesita el controlador de su adaptador USB/serial. Detalles en [INSTALADOR_BASES.md](INSTALADOR_BASES.md).

## Operación

1. Abrir el ejecutable con el USB conectado. Se elige el adaptador único y se consulta **INFO**: si el firmware informa una identidad compatible, se completan tarjeta, HW y ESP32. También detecta cambios de puertos mientras está inactivo. Si falta identidad, hay varios adaptadores, la tarjeta está vacía/en BOOT o se usa J-Link, el mensaje indica completar manualmente **R1, R2 o R3**, **HW impreso en la tarjeta** y parte a grabar. No se deduce el modelo de PCB/HW a partir del chip o adaptador USB. R1 necesita ambas partes: STM32 y ESP32.
2. ESP32: cerrar Termite u otro monitor que tenga ocupado el puerto y elegir el COM. Marcar «Preparar ESP32 como nuevo» reconoce que se borran la configuración y la identidad anteriores. STM32: conectar J-Link con alimentación estable; se conserva la EEPROM.
3. Elegir si se trabajará en serie y pulsar **Iniciar programación**. ESP32 espera un mensaje ROM nuevo de **BOOT + RESET**, libera el puerto, lee la MAC a 115200 y graba a 460800 después de reconectar. STM32 detecta el UID y graba por SWD a 1 MHz. Una identidad ya verificada no se repite durante esa sesión.
4. La trama ESP32 aparece durante el proceso, con porcentaje de escritura y fases de borrado/verificación. En STM32 se indica actividad de J-Link sin inventar un porcentaje. Esperar **BASE GRABADA Y VERIFICADA**. STM32 compara por lectura los bytes escritos y reinicia; esptool verifica los datos ESP32 con su hash. En ESP32 hay que **soltar BOOT y reiniciar manualmente** antes de usar Bluetooth. El modo serie conserva el mismo modelo y HW; si cambian, terminar la sesión y detectarlos/seleccionarlos antes de continuar.
5. **Terminar sesión** deja finalizar la tarjeta actual y detiene la espera de la siguiente. Cerrar durante una grabación solicita lo mismo; no corta el proceso de escritura.

No iniciar simultáneamente otra programación desde la web o CubeIDE usando la misma sonda/puerto. El ejecutable evita abrir dos ventanas propias simultáneas. Si J-Link deja de responder por USB, terminar el intento y reconectar su USB antes de repetir. Diagnóstico local en `%LOCALAPPDATA%\TQT\ProgramadorBases\logs`; no se envía al servidor.

## Bases incluidas

La interfaz las llama **FW base**. Conservan versiones internas numéricas porque el perfil, la imagen y el protocolo de alta/OTA las comprueban; no se cambia el número por el texto «base» ni se omiten verificaciones.

| Tarjeta | HW | Parte | Versión interna | Continuación |
| --- | --- | --- | --- | --- |
| R1 | 2.0, 3.0, 4.0 | STM32 | 4.9 + cargador V1.1 | OTA STM32 desde la web después del alta ESP32 |
| R1 | 2.0, 3.0, 4.0 | ESP32 | 5.0 genérica | Alta BLE: nombre, MAC y credencial; después OTA correspondiente |
| R2 | 2.0 | ESP32 | 4.0 genérica específica HW 2.0 | Alta y OTA del HW 2.0 |
| R2 | 3.0 | ESP32 | 4.0 genérica específica HW 3.0 | Alta y OTA del HW 3.0 |
| R3 | 2.0 | STM32 | 1.1 | Esta variante deriva del catálogo HW 2.0, con prueba física pendiente |
| R3 | 3.0 | STM32 | 1.0 | Base fija del catálogo aprobado; después actualizaciones por J-Link |
| R3 | 4.0 | ESP32 | 2.0 genérica | Alta y OTA BLE; primera validación física pendiente |

Son **11 imágenes**, contando cada combinación de HW y micro. No se ofrece una R2 HW 4.0 porque no hay una base original de esa variante en el proyecto. Las R3 anteriores con STM32 **no tienen OTA**: usan J-Link también para actualizar desde la web.

R1: después del alta genérica, la OTA del STM32 escribe su identidad real y los datos de la R2 asociada. La EEPROM puede conservar el nombre BLE previo hasta ese proceso; no se borra para forzar `0000`. R2/R3: asignar identidad a la base no certifica una instalación final; solo se registran MAC/FW después de autenticar el arranque de la imagen OTA personalizada en la otra partición.

## R3 HW 4.0

Fuentes y BIN copiados sin cambios de `PCB_TQT_R3_TIMER_HW-V4.0_FW-V2.0`; trazabilidad en `firmware/esp32_r3/ORIGEN.json`. La clave de confianza es pública y coincide con la de R2; no se incluyeron identidades ni claves de unidades. El original fuera del repositorio permanece intacto.

La web 1.4.141 añade la pestaña **R3 → ESP32 · HW 4.0 · Bluetooth**, catálogo propio, alta cifrada y OTA con las particiones originales `0x10000` / `0x1F0000`. Una imagen R1/R2 o un HW distinto se rechaza. El botón de la R3 STM32 no permite grabar una HW 4.0. La R3 ESP32 sí guarda su MAC; se conserva la restricción de las R3 STM32.

La versión 2.0 se usa tanto en la base como en la primera imagen personalizada: el cambio de perfil, clave y hash y la nueva partición permiten verificar la transición sin inventar una 2.1. Las futuras actualizaciones se seleccionan en su catálogo según HW. La interfaz identifica la validación física pendiente. Las simulaciones no acreditan relevador, SOS, bocina, alcance o consumo reales.

## Compilación y distribución

Entorno Windows aislado, Python 3.12 y `station/base_programmer/requirements-build.txt`. El generador reutiliza los originales y comprueba los perfiles genéricos antes de empaquetar:

```powershell
.\station\base_programmer\build.ps1 -Python C:\ruta\venv\Scripts\python.exe
```

Produce `station/base_programmer/dist/TQT_Programador_Bases.exe`, `self-test.json` y `release.json`. La autocomprobación valida todas las imágenes y dependencias sin abrir puertos, J-Link ni hardware. El hash del ejecutable se guarda en release.json. Recursos generados y directorios de build quedan fuera de Git; el `.exe` se distribuye como artefacto. Docker conserva el código/firmware y puede incluir `dist`, excluyendo build y recursos intermedios.

La web muestra **Descargar Programador de bases · Windows** solo si el ejecutable y `release.json` están presentes y coinciden en tamaño y SHA-256. Descarga autenticada en `/api/esp32/base-programmer/download`; sin publicación íntegra devuelve 503. Ubicación predeterminada: `station/base_programmer/dist/TQT_Programador_Bases.exe`; opcional `TQT_BASE_PROGRAMMER_FILE` para almacenamiento externo. No depende de la DB para construir el ejecutable ni contiene accesos de estación.

Antes de producción: transferir ambos artefactos al servidor, desplegar 1.4.141 solo con petición expresa y comprobar la descarga y el flujo. Antes de una serie: probar una unidad física de cada combinación que vaya a utilizarse. No se grabó hardware al desarrollar o comprobar este programa.
