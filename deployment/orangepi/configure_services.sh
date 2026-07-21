#!/usr/bin/env sh
set -eu

usage() { echo "Usage: $0 [--prefix DIR] [--user USER] --backup DIR [--enable-vision] [--enable-camera] [--apply]"; }
PREFIX=/opt/embodied-plotter-agent
SERVICE_USER=""
BACKUP=""
ENABLE_VISION=false
ENABLE_CAMERA=false
APPLY=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --prefix) PREFIX=${2:?missing prefix}; shift 2 ;;
    --user) SERVICE_USER=${2:?missing user}; shift 2 ;;
    --backup) BACKUP=${2:?missing backup}; shift 2 ;;
    --enable-vision) ENABLE_VISION=true; shift ;;
    --enable-camera) ENABLE_CAMERA=true; shift ;;
    --apply) APPLY=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done
[ -n "$BACKUP" ] && [ -f "$BACKUP/manifest.env" ] || { usage >&2; exit 2; }
[ -f "$PREFIX/app/main.py" ] || { echo "Application is not installed at $PREFIX" >&2; exit 1; }
[ -n "$SERVICE_USER" ] || SERVICE_USER=$(systemctl show -p User --value klipper.service 2>/dev/null || true)
[ -n "$SERVICE_USER" ] || { echo "Unable to detect service user; pass --user" >&2; exit 1; }
SERVICE_GROUP=$(id -gn "$SERVICE_USER" 2>/dev/null || true)
[ -n "$SERVICE_GROUP" ] || { echo "Unable to detect primary group for $SERVICE_USER" >&2; exit 1; }

echo "Will install project units for user $SERVICE_USER and group $SERVICE_GROUP at $PREFIX"
echo "plotter-agent: enable; plotter-vision: $ENABLE_VISION; plotter-camera: $ENABLE_CAMERA"
if [ "$APPLY" != true ]; then echo "DRY RUN — no systemd changes"; exit 0; fi
[ "$(id -u)" -eq 0 ] || { echo "--apply requires root" >&2; exit 1; }

for unit in plotter-agent.service plotter-vision.service plotter-camera.service; do
  target="/etc/systemd/system/$unit"
  [ -f "$target" ] && [ ! -f "$BACKUP/files/$unit" ] && cp -a "$target" "$BACKUP/files/$unit" || true
  sed -e "s|@PREFIX@|$PREFIX|g" -e "s|@USER@|$SERVICE_USER|g" -e "s|@GROUP@|$SERVICE_GROUP|g" "$PREFIX/deployment/systemd/$unit" > "$target"
done

env_file=/etc/embodied-plotter-agent.env
if [ -f "$env_file" ]; then
  [ -f "$BACKUP/files/embodied-plotter-agent.env" ] || cp -a "$env_file" "$BACKUP/files/embodied-plotter-agent.env"
else
  cat > "$env_file" <<EOF
OPENAI_MODEL=gpt-5.6-sol
OPENAI_REASONING_EFFORT=low
PHYSICAL_EXECUTION_ENABLED=false
PLOTTER_CONFIG_DIR=$PREFIX/config
PLOTTER_DATA_DIR=$PREFIX/data
HOST=127.0.0.1
PORT=8000
EOF
  chmod 600 "$env_file"
fi

systemctl daemon-reload
systemctl enable --now plotter-agent.service
if [ "$ENABLE_VISION" = true ]; then systemctl enable --now plotter-vision.service; else systemctl disable --now plotter-vision.service >/dev/null 2>&1 || true; fi
if [ "$ENABLE_CAMERA" = true ]; then systemctl enable --now plotter-camera.service; else systemctl disable --now plotter-camera.service >/dev/null 2>&1 || true; fi
systemctl is-active --quiet plotter-agent.service || { echo "plotter-agent failed to start; run rollback" >&2; exit 1; }
echo "Project services configured. Klipper and Moonraker were not modified."
