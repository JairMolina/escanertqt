# Contingencia: servidor local mientras la Orange Pi no tiene luz

Desde el 2026-12-21. Producción (`https://inventariotqt.site`) no responde y no se puede tocar la Orange Pi. Se trabaja en la PC y, cuando vuelva producción, se le agregan **solo** los cambios hechos aquí, sin pisar los suyos.

**Nunca reemplaces la base de producción con la local.** Se perdería todo lo registrado en producción entre el 14 de diciembre y el corte.

## Estado

| Qué | Dónde |
| --- | --- |
| Web local | `https://192.168.3.36:8443`, contenedor `escaner-tqt`, versión 1.4.144 |
| Datos de partida | Copia de producción del 2026-12-14 17:17 |
| Foto base de la fusión | `respaldos/contingencia-20261221/base-fusion.db`. **No borrarla ni cambiarla**: sin ella no se puede fusionar |
| Base local anterior | `respaldos/contingencia-20261221/base-inicial.db` |
| Huellas | `respaldos/contingencia-20261221/SHA256.txt` |
| Herramienta | `scripts/fusion_contingencia.py` y `scripts/asegurar_esquema.py` |
| Raspberry | `deploy/raspberry/cambiar_servidor.sh` |

`respaldos/` no se sube a GitHub: contiene datos y claves reales.

## Reglas mientras se trabaja en local

1. Entra siempre por `https://192.168.3.36:8443`, no por `localhost`: los instaladores de agentes toman la dirección del navegador.
2. La PC debe seguir encendida, con Docker abierto y con la misma IP. Si la IP cambia, hay que actualizar `TQT_HOST_IP` en `.env` y repetir el cambio de la Raspberry.
3. Las contraseñas son las que había el 14 de diciembre. Las cuentas creadas en local **no** se copian a producción.
4. Lo que producción registró del 14 de diciembre al corte no se ve aquí. Si una placa no aparece, puede darse de alta: al fusionar se reconoce por su MAC, nombre o serie y no se duplica.
5. En tarjetas, activos, parejas AntiJammer y series `X…` de Caiquén, el mismo número puede haberse usado en producción para otra cosa. Esos casos no se fusionan solos: salen en el reporte.
6. **No funciona en local el alta de R1 y R2 con base genérica**: necesita una clave privada que solo tiene la Orange Pi. La web la rechaza con «de otro servidor». Las demás OTA y la programación por J-Link usan claves y firmwares que sí están en la base.
7. Sin correo ni alta automática en Skytec, salvo que se configuren sus variables en `.env`.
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

Si `agent.log` muestra 401 o 410, el identificador del agente cambió después del 14 de diciembre. En ese caso, con el certificado ya instalado, usa «Generar comando de instalación» en Pruebas automáticas de la web local. La configuración de producción seguirá apartada.

De regreso, con producción ya respondiendo:

```powershell
ssh -t devsky@192.168.3.244 "sh cambiar_servidor.sh produccion"
```

La **DYMO compartida** es otro servicio de la Raspberry (`tqt-print`, en `/opt/tqt-print`). El mismo script le cambia la dirección con un ajuste aparte de systemd, sin tocar su token ni su código, y «produccion» lo quita. Para cambiar solo la DYMO: `sh cambiar_servidor.sh dymo https://192.168.3.36:8443`.

## Cuando vuelva producción

La Orange Pi arranca sola al volver la luz y puede empezar a recibir capturas. No es problema: la fusión respeta lo que se capture ahí.

### 1. Cerrar lo local

Termina o detén campañas, pruebas y programaciones, y deja de capturar en local. Regresa la Raspberry a producción. Después, en Git Bash:

```sh
export MSYS_NO_PATHCONV=1
K=/backups/contingencia-20261221
docker exec -i escaner-tqt python - exportar --base $K/base-fusion.db --local /data/db/tqt_produccion.db --paquete $K/cambios.db < scripts/fusion_contingencia.py
```

Anota el `id` y el `sha256` que imprime. `cambios.db` lleva **solo** lo agregado, editado o borrado aquí. Contiene claves de placas: cópialo directo al servidor, nunca por GitHub, correo ni chat.

Haz una sola exportación final. Si después se captura algo más en local, vuelve a exportar **antes** de aplicar; no apliques dos paquetes de la misma foto base.

### 2. Aplicar en producción

Copia `cambios.db` a `/home/orangepi/fusion/cambios.db` y entrega a la IA del servidor el prompt `C:\Users\SKYGUARDIAN\Desktop\prompt_fusion_produccion.txt` (copia en `docs/PROMPT_FUSION_PRODUCCION.txt`), con el SHA-256 anotado. Hace, en este orden: despliegue de la versión con la herramienta, esquema completo, ensayo en una copia, respaldo, fusión con la web detenida, verificación y arranque.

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

## Evidencia (2026-12-21)

- `tests/test_fusion_contingencia.py`: 21 pruebas con datos sintéticos, OK. Una exige que toda tabla nueva de la web tenga regla de fusión.
- Ensayo a escala real en copias desechables: 78 908 cambios (los del 8 al 14 de diciembre) aplicados sobre la base del 8. Resultado igual a la del 14 en todas las tablas que se fusionan, sin casos por revisar y con `verificar` OK.
- Exportación contra el servidor local recién preparado: 0 cambios.
- Script de la Raspberry en Debian 13 con Python 3.13 y un agente simulado, contra el servidor local real: ida, regreso, huella incorrecta y producción caída, OK.
- Los comandos del prompt, de principio a fin, en un Compose desechable con una copia de la base del 8: `VERIFICACIÓN OK` en el ensayo y en la fusión final, web sana al arrancar y segundo intento rechazado.

- Raspberry física cambiada al servidor local el 2026-12-21: agente de pruebas 1.4.144 con el puerto serie conectado y servicio de la DYMO conectado; ambos reciben 200 del servidor local.

Sin probar todavía: una prueba con tarjeta y una etiqueta en papel desde el servidor local, el regreso de la Raspberry física a producción y la fusión en la Orange Pi.
