#!/bin/sh
# Raspberry del banco: apunta el agente de Pruebas automáticas al servidor local de contingencia y lo regresa a producción.
#   sh cambiar_servidor.sh estado
#   sh cambiar_servidor.sh local https://192.168.3.36:8443 <huella SHA-256 de la CA local>
#   sh cambiar_servidor.sh dymo https://192.168.3.36:8443      (solo la DYMO compartida; «local» ya la incluye)
#   sh cambiar_servidor.sh produccion
# La configuración y la cola pendiente (evidence/outbox.db) de producción se apartan y se restauran intactas. Pide sudo solo para
# el certificado local y el servicio de la DYMO (tqt-print). No imprime tokens. Guía: docs/CONTINGENCIA_LOCAL_20261221.md
set -eu
umask 077
D="${TQT_DEST:-$HOME/tqt-pruebas}"
CA=/usr/local/share/ca-certificates/tqt-contingencia.crt
SUDO=sudo; [ "$(id -u)" = 0 ] && SUDO=""
morir() { echo "ERROR: $1" >&2; exit 1; }
[ -f "$D/config.json" ] || morir "no está $D/config.json"

servidor() { python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["server"])' "$1"; }
corriendo() { pgrep -f "[a]gent.py --config $D/" >/dev/null 2>&1; }
parar() {
  corriendo || return 0
  pkill -f "[a]gent.py --config $D/" || true
  i=0; while corriendo && [ $i -lt 15 ]; do sleep 1; i=$((i + 1)); done
  ! corriendo || morir "el agente no se detuvo; no se cambió nada"
}
arrancar() {
  sh "$D/iniciar.sh" >/dev/null || morir "el agente no arrancó; revisa $D/agent.log"
  sleep 8
  corriendo || morir "el agente no quedó en marcha; revisa $D/agent.log"
}
# La DYMO compartida es otro servicio (tqt-print): un ajuste aparte cambia su dirección sin tocar su token ni su código, y usa otra
# carpeta de estado para que lo pendiente de reportar a producción no se envíe al servidor local.
AJUSTE=/etc/systemd/system/tqt-print.service.d/contingencia.conf
DENV=/etc/tqt-print/contingencia.env
dymo_local() {
  [ -d /etc/tqt-print ] || { echo "Sin servicio de la DYMO en este equipo."; return 0; }
  printf 'TQT_URL=%s\nTQT_ESTADO=/var/lib/tqt-print/local\n' "$1" | $SUDO tee "$DENV" >/dev/null
  $SUDO mkdir -p "${AJUSTE%/*}"; $SUDO chmod 755 "${AJUSTE%/*}"
  printf '[Service]\nEnvironmentFile=%s\n' "$DENV" | $SUDO tee "$AJUSTE" >/dev/null
  $SUDO chmod 644 "$AJUSTE"; $SUDO chmod 600 "$DENV"
  $SUDO systemctl daemon-reload; $SUDO systemctl restart tqt-print
  sleep 4; systemctl is-active --quiet tqt-print || morir "el servicio de la DYMO no arrancó"
  echo "DYMO compartida: servidor local."
}
dymo_produccion() {
  [ -f "$AJUSTE" ] || return 0
  $SUDO rm -f "$AJUSTE" "$DENV"; $SUDO rmdir "${AJUSTE%/*}" 2>/dev/null || true
  $SUDO systemctl daemon-reload; $SUDO systemctl restart tqt-print
  echo "DYMO compartida: producción."
}
estado() {
  echo "Servidor actual: $(servidor "$D/config.json")"
  if corriendo; then echo "Agente: en marcha"; else echo "Agente: detenido"; fi
  if [ -f "$D/config.json.produccion" ]; then echo "Configuración de producción apartada: sí"; else echo "Configuración de producción apartada: no"; fi
  echo "Últimas líneas del agente:"; tail -n 6 "$D/agent.log" 2>/dev/null || true
  if [ -f "$AJUSTE" ]; then echo "DYMO compartida: servidor local"; elif [ -d /etc/tqt-print ]; then echo "DYMO compartida: producción"; fi
}

case "${1:-}" in
estado) estado ;;
local)
  URL="${2:-}"; HUELLA=$(printf '%s' "${3:-}" | tr -d ':' | tr 'A-F' 'a-f')
  case "$URL" in https://*) ;; *) morir "falta la dirección https del servidor local" ;; esac
  [ ${#HUELLA} = 64 ] || morir "falta la huella SHA-256 de la CA local"
  [ ! -f "$D/config.json.produccion" ] || morir "ya está en modo local; usa «produccion» para regresar"
  T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
  # La primera descarga no puede validar el certificado: se acepta solo si la huella coincide con la que dio la PC.
  curl -fkSs -m 15 -o "$T/ca.crt" "$URL/ca" || morir "no hay conexión con $URL"
  H=$(openssl x509 -in "$T/ca.crt" -noout -fingerprint -sha256 | sed 's/.*=//; s/://g' | tr 'A-F' 'a-f')
  [ "$H" = "$HUELLA" ] || morir "la huella del certificado no coincide; no se cambió nada"
  $SUDO install -D -m 644 "$T/ca.crt" "$CA"
  $SUDO update-ca-certificates >/dev/null 2>&1
  curl -fSs -m 15 -o /dev/null "$URL/api/health" || morir "el certificado local no quedó aceptado; no se cambió la configuración"
  parar
  cp -p "$D/config.json" "$D/config.json.produccion"
  if [ -d "$D/evidence" ]; then mv "$D/evidence" "$D/evidence.produccion"; fi
  python3 - "$D/config.json" "$URL" <<'PY'
import json, os, sys
p, url = sys.argv[1:]
c = json.load(open(p, encoding="utf-8"))
c["server"] = url.rstrip("/")
with open(p + ".nuevo", "w", encoding="utf-8") as f:
    json.dump(c, f, indent=1)
os.replace(p + ".nuevo", p)
PY
  arrancar; dymo_local "${URL%/}"; estado
  echo "LISTO: la Raspberry usa el servidor local." ;;
dymo)
  case "${2:-}" in https://*) ;; *) morir "falta la dirección https del servidor local" ;; esac
  curl -fSs -m 15 -o /dev/null "$2/api/health" || morir "el servidor local no responde o falta su certificado; usa «local» primero"
  dymo_local "${2%/}" ;;
produccion)
  [ -f "$D/config.json.produccion" ] || morir "no hay configuración de producción apartada; ya está en producción"
  URL=$(servidor "$D/config.json.produccion")
  curl -fSs -m 20 -o /dev/null "$URL/api/health" || morir "producción todavía no responde ($URL); no se cambió nada"
  parar
  mv "$D/config.json.produccion" "$D/config.json"
  if [ -d "$D/evidence" ]; then mv "$D/evidence" "$D/evidence.local-$(date +%Y%m%d-%H%M%S)"; fi
  if [ -d "$D/evidence.produccion" ]; then mv "$D/evidence.produccion" "$D/evidence"; fi
  dymo_produccion
  $SUDO rm -f "$CA"; $SUDO update-ca-certificates --fresh >/dev/null 2>&1
  arrancar; estado
  echo "LISTO: la Raspberry volvió a producción." ;;
*) sed -n '2,8p' "$0"; exit 2 ;;
esac
