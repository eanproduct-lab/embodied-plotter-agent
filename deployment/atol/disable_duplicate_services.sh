#!/usr/bin/env sh
set -eu

usage() {
  echo "Usage: $0 --remote-host HOST [--port 7125] --backup DIR [--remote-camera-url URL --include-camera-stack] [--apply]"
}

HOST=""
PORT=7125
BACKUP=""
CAMERA_URL=""
INCLUDE_CAMERA=false
APPLY=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --remote-host) HOST=${2:?missing host}; shift 2 ;;
    --port) PORT=${2:?missing port}; shift 2 ;;
    --backup) BACKUP=${2:?missing backup}; shift 2 ;;
    --remote-camera-url) CAMERA_URL=${2:?missing URL}; shift 2 ;;
    --include-camera-stack) INCLUDE_CAMERA=true; shift ;;
    --apply) APPLY=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[ -n "$HOST" ] && [ -n "$BACKUP" ] || { usage >&2; exit 2; }
[ -f "$BACKUP/manifest.env" ] || { echo "Backup manifest missing" >&2; exit 1; }

server_url="http://$HOST:$PORT/server/info"
printer_url="http://$HOST:$PORT/printer/info"
fetch() { if command -v curl >/dev/null 2>&1; then curl -fsS --max-time 5 "$1"; else wget -qO- -T 5 "$1"; fi; }
server=$(fetch "$server_url" || true)
printer=$(fetch "$printer_url" || true)
printf '%s' "$server" | grep -q '"klippy_state"[[:space:]]*:[[:space:]]*"ready"' || { echo "Remote Moonraker/Klipper is not ready" >&2; exit 1; }
printf '%s' "$printer" | grep -q '"state"[[:space:]]*:[[:space:]]*"ready"' || { echo "Remote printer state is not ready" >&2; exit 1; }

ks_config=$(find -L "$HOME/printer_data/config" "$HOME/.config" -maxdepth 3 -type f -iname 'KlipperScreen.conf' 2>/dev/null | head -1)
[ -n "$ks_config" ] && grep -q "moonraker_host:[[:space:]]*$HOST" "$ks_config" || { echo "KlipperScreen remote host is not configured" >&2; exit 1; }
systemctl is-active --quiet KlipperScreen.service || { echo "KlipperScreen is not active" >&2; exit 1; }

units="klipper.service moonraker.service"
if [ "$INCLUDE_CAMERA" = true ]; then
  [ -n "$CAMERA_URL" ] || { echo "camera-stack disable requires --remote-camera-url" >&2; exit 1; }
  fetch "$CAMERA_URL" >/dev/null 2>&1 || { echo "Remote camera test failed" >&2; exit 1; }
  units="$units crowsnest.service nginx.service"
fi

echo "Validated remote Klipper, Moonraker, KlipperScreen configuration, and requested service gates."
echo "Services selected for stop/disable: $units"
if [ "$APPLY" != true ]; then echo "DRY RUN — no services changed"; exit 0; fi
for unit in $units; do
  if systemctl list-unit-files "$unit" --no-legend 2>/dev/null | grep -q "$unit"; then
    systemctl disable --now "$unit"
  fi
done
systemctl is-active --quiet KlipperScreen.service || { echo "KlipperScreen stopped unexpectedly; run rollback" >&2; exit 1; }
echo "Duplicate ATOL services disabled. Backup retained at $BACKUP"

