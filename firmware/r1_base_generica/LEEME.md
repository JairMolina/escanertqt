# R1 HW 3.0 — base genérica para grabar en serie (v1.4.135)

Igual que la base genérica de la R2: se graba **la misma imagen en todas las R1**, sin elegir la tarjeta.
Después, en la web, cada R1 recibe por Bluetooth su nombre, su clave y la versión vigente, y queda registrada.

| Archivo | Qué es |
|---|---|
| `TQT_R1_ESP32_BASE_GENERICA_HW30.bin` | ESP32 5.0 en modo genérico: nombre `TQT-R1-V30-XXXX`, sin clave |
| `TQT_R1_STM32_BASE_4.9_GENERICA_HW30.hex` | STM32: cargador V1.1 + 4.9 + identidad de relleno `TQT_R1_V30_0000` (R2 `0000`, MAC `02:00:00:00:00:00`) |
| `MANIFIESTO_HW30.json` | SHA-256 de las dos imágenes. Los programas no graban si no coinciden |
| `programar_esp32.ps1` | ESP32 en serie por USB: espera el modo descarga (BOOT+RESET) y graba sola |
| `programar_stm32.cmd` / `.py` | STM32 en serie por J-Link: detecta la tarjeta al conectarla y graba sola |

Las imágenes salen de `tools/r1_base_generica.py`, a partir de los mismos archivos del catálogo de la web. No las edites a mano.

## 1. Grabar en serie (sin la web)

**ESP32** (PowerShell, en esta carpeta):

```powershell
.\programar_esp32.ps1 -Puerto COM5
```

- Conecta una R1 y pulsa BOOT+RESET: graba sola, con borrado completo, y verifica.
- Cambia de tarjeta y repite. Ctrl+C para salir.
- `-Comprobar` revisa los archivos sin abrir el puerto.

**STM32** (doble clic en `programar_stm32.cmd`, o `python programar_stm32.py`):

- Conecta una R1 al J-Link, con alimentación. La detecta por su UID, graba, lee de vuelta, compara y la reinicia.
- Desconéctala y conecta la siguiente. Una tarjeta ya grabada en la sesión (mismo UID) no se repite.
- La configuración guardada en EEPROM no se borra.

El orden de ESP32 y STM32 da igual. Pueden ir al mismo tiempo, en dos puestos.

## 2. En la web (una por una, por Bluetooth)

En **Programación › TQT R1**, elige la tarjeta (QR o número):

1. Pestaña **ESP32**: «Dar de alta ESP32 genérico por Bluetooth». Elige la R1 física que vas a registrar.
   - El nombre anunciado por Bluetooth puede conservar el anterior: el ESP32 acepta el nombre enviado por el STM32 y su configuración EEPROM no se borra. No es obligatorio que termine en `0000` o `XXXX`.
   - El perfil genérico que comprueba la web es `TQT-R1-V30-XXXX`, independiente del nombre anunciado por Bluetooth. No borres la EEPROM para cambiar el nombre visible.
   - La web comprueba la base genérica y la MAC. Si la R1 ya tenía MAC registrada, debe coincidir.
   - Le asigna su nombre y su clave y la registra como ESP32 5.0.
2. Pestaña **STM32**: «Por Bluetooth», 5.0. Graba la versión vigente **con su identidad real**: nombre, ID y MAC de su R2.
   - La R1 necesita su R2 vinculada y con MAC.
3. Queda en verde: «Actualizada».

Mientras no se hace el paso 2, el STM32 trae la identidad de relleno. Por eso la R1 todavía no se enlaza con su R2.

Si después de grabarla la R1 sigue apareciendo como `0000`, falta el `Reset_44` que envía la prueba automática. Guía: `docs/R1_APARECE_0000.md`.

## Cuidados

- Ten **una sola R1 encendida** cerca al darla de alta. Si la R1 no tiene MAC registrada, la web se la asigna a la tarjeta elegida.
- Para el alta hace falta la web **1.4.137 o posterior** (corrige la validación de entrada que solo aceptaba FW 4.0). La versión 1.4.136 publicada para Caiquén no incluye esta corrección.
- Prueba primero con 1 o 2 tarjetas antes de la serie completa.
