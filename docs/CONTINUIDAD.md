# Continuidad — TQT-Web

Último cierre: **20261205T002602Z-laptop-trabajo** (2026-12-05T00:26:02.619103+00:00, desde `laptop-trabajo`).
Este archivo se regenera en cada cierre; el historial completo está en `docs/continuidad/handoffs/`.

- Rama de trabajo: `r1-multihw-1.4.121` · publicada en `pendiente`
- Trabajo parcial: no

## Líneas de trabajo
Sin líneas declaradas en el manifiesto (solo la rama de trabajo).

## Siguiente paso exacto
Si el titular lo autoriza, desplegar la 1.4.121 (main 3781374) en la Orange Pi y avisar a las estaciones J-Link que descarguen de nuevo el agente; luego la prueba física 4.9→5.0 según docs/R1_MULTIHW.md

## Tareas incompletas
- Desplegar la 1.4.121 en producción (Orange Pi vía MiniPc, usuario devsky), solo con confirmación del titular
- Tras desplegar: las estaciones J-Link deben volver a descargar el agente para grabar la 4.9
- Prueba física: 4.9 por J-Link en HW 2.0 y 3.0 → OTA a 5.0 con laptop/actualizar_r1.py → aprobar la beta
- OTA de la R1 por Web Bluetooth
- Confirmar IO27 en HW 2.0
- Carpeta sobrante .git/worktrees/web_base bloqueada por Google Drive (inofensiva; git worktree prune cuando se libere)

## Problemas abiertos
- La compilación real de R2 en Arduino supera 240 s en esta laptop con caché fría (prueba test_firmware_build)

## Decisiones pendientes
- Autorizar el despliegue de la 1.4.121
- Aprobar la beta R1 multi-HW FW 4.9 tras la prueba física

Para retomar: decir «Continuar donde quedamos» (habilidad `cm-reanudar`) o ejecutar `cm-continuidad reanudar`.
