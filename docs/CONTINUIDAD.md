# Continuidad — TQT-Web

Último cierre: **20261210T001947Z-laptop-trabajo** (2026-12-10T00:19:47.643798+00:00, desde `laptop-trabajo`).
Este archivo se regenera en cada cierre; el historial completo está en `docs/continuidad/handoffs/`.

- Rama de trabajo: `fw-multihw-estado-1.4.130` · publicada en `pendiente`
- Trabajo parcial: no

## Líneas de trabajo
Sin líneas declaradas en el manifiesto (solo la rama de trabajo).

## Siguiente paso exacto
Hacer la prueba física de la base genérica con 4 R1 según firmware/r1_base_generica/LEEME.md. Si sale bien, armar el .exe «Programador en masa» (1.4.136) con R1, R2 y R3 y el botón de descarga en Programación.

## Tareas incompletas
- Prueba física de la base genérica con unas 4 R1: STM32 por J-Link y ESP32 por USB con los scripts, luego en la web el alta ESP32 por BLE y el STM32 5.0 por BLE
- Revisar en el navegador el indicador del ESP32 de la R1 (1.4.134) y el botón de alta genérica (1.4.135)
- .exe «Programador en masa» (1.4.136): R1, R2 y R3 (HW 3.0 = STM32; HW 4.0 = ESP32 base + OTA BLE en la web, que aún no existe), con botón de descarga en Programación
- Opcional: Monitor · Tarjetas (fw_vigencia) todavía mira solo el STM32 de la R1

## Problemas abiertos
- La base genérica de la R1 no está probada en físico
- Las R1 sin MAC registrada (31) quedan asignadas a la tarjeta que se elija en la web al darlas de alta
- Carpeta .git/worktrees/web_base bloqueada por Google Drive (inofensiva)

## Decisiones pendientes
- Confirmar si el ESP32 5.0 sirve para la R1 HW 2.0 (hoy hw_compat lo incluye por lo que anunciaba la pantalla)

Para retomar: decir «Continuar donde quedamos» (habilidad `cm-reanudar`) o ejecutar `cm-continuidad reanudar`.
