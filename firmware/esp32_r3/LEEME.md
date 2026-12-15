# TQT-R3 TIMER — HW 4.0 / FW 2.0 (ESP32-WROOM-32E-N4)

Sustituye a la R3 STM32 (HW 3.0 / FW 1.1). Nombre BLE: `TQT-R3-V40-XXXX`.

| Función | GPIO |
|---|---|
| SOS (activo en bajo) | 27 |
| Relevador | 25 |
| Bocina (PWM 4 kHz) | 26 |
| LED (activo en bajo) | 32 |

## Comportamiento
- Espera 10 s al energizar; SOS válido: 200 muestras de 10 ms, mínimo 180.
- Ciclo: 3 s ON, 3 s OFF, 180 s ON. Igual por SOS o por BLE.
- Cancelar: SOS sostenido **15 s** (80 %, y presionado al final) o comando BLE.
- Bocina: solo pulsos. SOS presionado: 100/100 ms. Durante todo el proceso (3 s ON, 3 s OFF, 180 s): 200 ms por segundo. Al cancelar con SOS: pulsos rapidos.
- El SOS validado aborta una OTA; nunca se reinicia durante un ciclo o con el SOS presionado.

## Programar (primera vez, por cable)
Conector: 3V3, TX, RX, GND. Unir los pads **BOOT** y **GND** al energizar; **RST** a GND reinicia.
Arduino IDE: DOIT ESP32 DEVKIT V1. `partitions.csv` (2 copias de 1.9 MB) se usa automáticamente.
**La tabla de particiones no se puede cambiar por OTA.**

## Base y unidades
- `BASE_GENERAL_R3_FW_2_0.bin` (0x0): sin número ni clave. El SOS funciona. La activación BLE y la OTA
  quedan **deshabilitadas hasta asignarle identidad** (alta web, aún no disponible para R3).
- Sin la web: `python TQT_R3_V2_0/preparar_local.py --nombre TQT-R3-V40-0001` crea la identidad privada en
  `~/.tqt/R3` y un proyecto listo para compilar. No subir esos JSON a Git ni a Drive.
- `probar_ble.py`: estado, iniciar y cancelar por BLE.

## BLE
- Servicio R3 `d45b0001-…`: estado `…0002` (leer/notificar), comando `…0003`.
- Comando: `op(1) + HMAC-SHA256(clave, "TQT-R3-CMD-v1" + nonce + op + mac)`; op 1 iniciar, 2 cancelar. El nonce es de un uso.
- OTA y alta: mismos UUID y protocolo que la R2, con perfil `TQT_R3_CFG_V1` (una imagen R2 se rechaza).
- `enrollment_trust.h` es la misma clave **pública** de la R2.

## Pendiente de comprobar en hardware
Arranque, relevador, bocina, alcance BLE, consumo y una OTA completa. Nada de esto se ha probado en una tarjeta.

## Cambios tras la simulacion y revision
- HW: supervisor U4 TLV803SDBZR (LCSC C132016) en EN con C31 0.1 uF; C22 (EN) 0.1 uF; C23 (IO0) NO MONTAR; R12 y R17 a 10k.
- HW: C1 (arranque del SY8303A) cambiado de 10 nF a 0.1 uF, 0603, X7R, 16 V o mas (lo pide su hoja de datos).
- U4 mantiene el reset 120-280 ms: al programar, mantener BOOT unido a GND al menos 0.5 s despues de energizar.
- FW: sin carreras BLE/loop en notificaciones, ordenes OTA y alta; restauracion de particion comprobada; tonos con el mismo reloj.
- HW: R18 10k en serie en SOS (R14 reubicada) y TVS1 bidireccional SMBJ15CA (LCSC C78809). Entrada SOS sin pull-up interno.
- FW: SOS, relevador, bocina y LED en tarea propia (OTA, NVS y BLE no la frenan salvo pausas breves de flash); verificacion OTA en tarea aparte; watchdog 15 s; al abortar por SOS la imagen actual queda VALID.
- Validado en QEMU ESP32 con radio simulada: 61 pruebas. Pendiente en tarjeta: BLE real, alcance, consumo y OTA real.
- Limite conocido: una pulsacion que empiece justo durante el reinicio de una OTA debe mantenerse hasta ~2 s despues de que arranque.
