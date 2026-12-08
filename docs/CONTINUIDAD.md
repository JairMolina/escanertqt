# Continuidad — TQT-Web

Último cierre: **20261208T002835Z-laptop-trabajo** (2026-12-08T00:28:35.595464+00:00, desde `laptop-trabajo`).
Este archivo se regenera en cada cierre; el historial completo está en `docs/continuidad/handoffs/`.

- Rama de trabajo: `r1-ota-web-1.4.122` · publicada en `pendiente`
- Trabajo parcial: sí

## Líneas de trabajo
Sin líneas declaradas en el manifiesto (solo la rama de trabajo).

## Siguiente paso exacto
Con la 0085 conectada (COM7 GPS, COM3 ESP32): el titular hace la OTA STM32 por Bluetooth con la opción '0e' desde la web; después correr en el scratchpad python con r1ser.R1('COM7').cmd('$SMSG=Status') y validar S38/CRC, seguir con AMP/MSREF y la prueba de frenado.

## Tareas incompletas
- OTA de la R1 0085 al FW S38 desde la web: Programación > TQT R1 > STM32 > Por Bluetooth, la opción cuya huella termina en '0e' (a28f540e). La MAC BLE de la 0085 es 8c:8c:29:c3:f7:02.
- Verificar por COM7 (57600, puerto GPS de la 0085):
-   - trama S38 y su CRC, y el largo real de la trama;
-   - AMP:?, AMP:2.4, un valor no válido (err 24) y regresar a AMP:0;
-   - MSREF:? y algunos movimientos con DIR, CAUSA, MS y SAL;
-   - el corte frenando a mano al abrir y al cerrar (debe ser simétrico).
-   - El script scratchpad r1ser.py ya acepta S38.
- La web y el agente aún leen S29/S30: actualizar el contrato a S38 (campos nuevos), el catálogo de errores (24 = valor fuera de rango AMP/MSREF) y comandos_r1.json (AMP:n, AMP:?, MSREF:0, MSREF:?). Además, Pruebas TQT debe mandar MSREF:0 al terminar la prueba de banco.
- Confirmar que el rastreador acepta un AT$POST de hasta ~345 caracteres.
- Pendientes anteriores: aprobar las betas 4.9/5.0; las estaciones deben volver a descargar el agente 1.4.126.

## Problemas abiertos
- La tarjeta 34 (FW 4.2, instalada en un carro) reporta err 25 con TQT 5 sin pasar por 1/3, y el perno se queda a medio camino. Sin su binario no se puede saber la causa exacta; no hay acceso físico.
- La EEPROM de la R1 es genérica en el esquemático: no se conoce el tamaño de página. Por eso los datos nuevos van en un bloque aparte de 8 bytes.

## Decisiones pendientes
- Si se actualizan la web y el agente a S38 (despliegue nuevo).
- Qué AMP:n usar por defecto en campo: la 0085 llega a 4.9 A frenada a fondo.

Para retomar: decir «Continuar donde quedamos» (habilidad `cm-reanudar`) o ejecutar `cm-continuidad reanudar`.
