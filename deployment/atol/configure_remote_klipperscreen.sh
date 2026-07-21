#!/usr/bin/env sh
set -eu

usage() {
  echo "Usage: $0 --host HOST [--port 7125] [--name NAME] [--backup DIR] [--apply]"
}

HOST=""
PORT=7125
NAME="Orange Pi 5B"
BACKUP=""
APPLY=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --host) HOST=${2:?missing host}; shift 2 ;;
    --port) PORT=${2:?missing port}; shift 2 ;;
    --name) NAME=${2:?missing name}; shift 2 ;;
    --backup) BACKUP=${2:?missing backup}; shift 2 ;;
    --apply) APPLY=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[ -n "$HOST" ] || { usage >&2; exit 2; }
case "$HOST" in *[!A-Za-z0-9._:-]*) echo "Invalid host" >&2; exit 2 ;; esac
case "$PORT" in *[!0-9]*) echo "Invalid port" >&2; exit 2 ;; esac

config=""
for candidate in \
  "$HOME/printer_data/config/KlipperScreen.conf" \
  "$HOME/.config/KlipperScreen/KlipperScreen.conf" \
  "$HOME/KlipperScreen.conf"; do
  if [ -f "$candidate" ]; then config=$candidate; break; fi
done
[ -n "$config" ] || { echo "KlipperScreen.conf was not found; refusing to guess a path" >&2; exit 1; }

probe_url="http://$HOST:$PORT/server/info"
probe=""
if command -v curl >/dev/null 2>&1; then probe=$(curl -fsS --max-time 5 "$probe_url" || true)
elif command -v wget >/dev/null 2>&1; then probe=$(wget -qO- -T 5 "$probe_url" || true)
else echo "curl or wget is required for the remote connectivity gate" >&2; exit 1
fi
printf '%s' "$probe" | grep -q 'klippy_connected' || { echo "Remote Moonraker connectivity test failed: $probe_url" >&2; exit 1; }

fragment=$(cat <<EOF

# BEGIN EMBODIED PLOTTER AGENT — generated remote printer entry
[printer $NAME]
moonraker_host: $HOST
moonraker_port: $PORT
moonraker_ssl: False
# END EMBODIED PLOTTER AGENT
EOF
)

if [ "$APPLY" != true ]; then
  echo "DRY RUN — verified $probe_url; proposed append to $config:"
  printf '%s\n' "$fragment"
  exit 0
fi
[ -n "$BACKUP" ] && [ -f "$BACKUP/manifest.env" ] || { echo "--apply requires a verified --backup directory" >&2; exit 1; }
if grep -q '^# BEGIN EMBODIED PLOTTER AGENT' "$config"; then
  echo "Managed KlipperScreen entry already exists; refusing to duplicate it" >&2
  exit 1
fi
printf '%s\n' "$fragment" >> "$config"
unit=$(systemctl list-unit-files --no-legend 2>/dev/null | awk 'tolower($1)=="klipperscreen.service" {print $1; exit}')
[ -n "$unit" ] || { echo "KlipperScreen service name was not detected" >&2; exit 1; }
systemctl restart "$unit"
systemctl is-active --quiet "$unit" || { echo "KlipperScreen did not restart; run restore_atol.sh" >&2; exit 1; }
echo "KlipperScreen now contains the verified remote Moonraker entry. Do not disable local services until the touchscreen is checked."

