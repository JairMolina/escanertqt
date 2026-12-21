#!/bin/sh
# Raspberry del banco: apunta el agente de Pruebas automáticas al servidor local de contingencia y lo regresa a producción.
#   sh cambiar_servidor.sh estado
#   sh cambiar_servidor.sh local https://192.168.3.36:8443 <huella SHA-256 de la CA local>
#   sh cambiar_servidor.sh produccion
# La configuración y la cola pendiente (evidence/outbox.db) de producción se apartan y se restauran intactas. Pide sudo solo para
# instalar o quitar el certificado local. No imprime tokens. Guía: docs/CONTINGENCIA_LOCAL_20261221.md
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
estado() {
  echo "Servidor actual: $(servidor "$D/config.json")"
  if corriendo; then echo "Agente: en marcha"; else echo "Agente: detenido"; fi
  if [ -f "$D/config.json.produccion" ]; then echo "Configuración de producción apartada: sí"; else echo "Configuración de producción apartada: no"; fi
  echo "Últimas líneas del agente:"; tail -n 6 "$D/agent.log" 2>/dev/null || true
  echo "Posible agente de la DYMO (solo se listan, no se tocan):"
  { systemctl list-units --all --no-legend 2>/dev/null | grep -i dymo; crontab -l 2>/dev/null | grep -i dymo
    pgrep -af dymo 2>/dev/null | grep -v cambiar_servidor; ls -d "$HOME"/*[Dd][Yy][Mm][Oo]* 2>/dev/null; } || true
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
  arrancar; estado
  echo "LISTO: la Raspberry usa el servidor local." ;;
produccion)
  [ -f "$D/config.json.produccion" ] || morir "no hay configuración de producción apartada; ya está en producción"
  URL=$(servidor "$D/config.json.produccion")
  curl -fSs -m 20 -o /dev/null "$URL/api/health" || morir "producción todavía no responde ($URL); no se cambió nada"
  parar
  mv "$D/config.json.produccion" "$D/config.json"
  if [ -d "$D/evidence" ]; then mv "$D/evidence" "$D/evidence.local-$(date +%Y%m%d-%H%M%S)"; fi
  if [ -d "$D/evidence.produccion" ]; then mv "$D/evidence.produccion" "$D/evidence"; fi
  $SUDO rm -f "$CA"; $SUDO update-ca-certificates --fresh >/dev/null 2>&1
  arrancar; estado
  echo "LISTO: la Raspberry volvió a producción." ;;
*) sed -n '2,7p' "$0"; exit 2 ;;
esac
