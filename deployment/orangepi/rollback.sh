#!/usr/bin/env sh
set -eu

usage() { echo "Usage: $0 --manifest PATH [--apply]"; }
MANIFEST=""
APPLY=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --manifest) MANIFEST=${2:?missing manifest}; shift 2 ;;
    --apply) APPLY=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done
[ -f "$MANIFEST" ] || { usage >&2; exit 2; }
BACKUP=$(CDPATH= cd -- "$(dirname -- "$MANIFEST")" && pwd)
manifest_value() { sed -n "s/^$1=//p" "$MANIFEST" | head -1; }
[ "$(manifest_value BACKUP_ROLE)" = "orangepi" ] || { echo "Not an Orange Pi manifest" >&2; exit 1; }
PREFIX=$(manifest_value PREFIX)
case "$PREFIX" in /opt/*|/srv/*|/home/*) : ;; *) echo "Unsafe prefix in manifest" >&2; exit 1 ;; esac

echo "Will stop/disable only plotter-agent, plotter-vision, and plotter-camera."
echo "Will restore recorded project files from $BACKUP and leave Klipper/Moonraker untouched."
if [ "$APPLY" != true ]; then echo "DRY RUN — no rollback changes"; exit 0; fi
[ "$(id -u)" -eq 0 ] || { echo "--apply requires root" >&2; exit 1; }

for unit in plotter-agent.service plotter-vision.service plotter-camera.service; do
  systemctl disable --now "$unit" >/dev/null 2>&1 || true
  [ -f "$BACKUP/files/$unit" ] && cp -a "$BACKUP/files/$unit" "/etc/systemd/system/$unit" || true
done
[ -f "$BACKUP/files/embodied-plotter-agent.env" ] && cp -a "$BACKUP/files/embodied-plotter-agent.env" /etc/embodied-plotter-agent.env || true
[ -f "$BACKUP/files/camera.yaml" ] && cp -a "$BACKUP/files/camera.yaml" "$PREFIX/config/camera.yaml" || true
if [ -f "$BACKUP/files/crowsnest.conf" ]; then
  current=$(find /home -maxdepth 4 -type f -path '*/printer_data/config/crowsnest.conf' 2>/dev/null | head -1)
  [ -n "$current" ] && cp -a "$BACKUP/files/crowsnest.conf" "$current" && systemctl restart crowsnest.service || true
fi
if [ -d "$BACKUP/files/previous-prefix" ]; then
  cp -a "$BACKUP/files/previous-prefix/." "$PREFIX/"
fi
[ -x "$BACKUP/firewall-rollback.sh" ] && "$BACKUP/firewall-rollback.sh"
systemctl daemon-reload
echo "Orange Pi project rollback completed. Backup retained: $BACKUP"

