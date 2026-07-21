#!/usr/bin/env sh
set -eu

usage() { echo "Usage: $0 [--prefix DIR] [--device /dev/v4l/by-id/...] [--backup DIR] [--configure-crowsnest] [--apply]"; }
PREFIX=/opt/embodied-plotter-agent
DEVICE=""
BACKUP=""
CONFIGURE_CROWSNEST=false
APPLY=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --prefix) PREFIX=${2:?missing prefix}; shift 2 ;;
    --device) DEVICE=${2:?missing device}; shift 2 ;;
    --backup) BACKUP=${2:?missing backup}; shift 2 ;;
    --configure-crowsnest) CONFIGURE_CROWSNEST=true; shift ;;
    --apply) APPLY=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

echo "USB camera inventory:"
lsusb 2>/dev/null || true
echo "V4L2 devices:"
if command -v v4l2-ctl >/dev/null 2>&1; then v4l2-ctl --list-devices 2>/dev/null || true; fi
ls -l /dev/video* /dev/v4l/by-id/* 2>/dev/null || true
systemctl status --no-pager crowsnest.service 2>/dev/null | sed -n '1,18p' || true

if [ -z "$DEVICE" ]; then
  DEVICE=$(find /dev/v4l/by-id -maxdepth 1 -type l 2>/dev/null | head -1 || true)
fi
[ -n "$DEVICE" ] || { echo "No stable V4L2 capture device detected. Refusing camera configuration." >&2; exit 1; }
case "$DEVICE" in /dev/video[0-9]*|/dev/v4l/by-id/*) : ;; *) echo "Unsafe camera device path" >&2; exit 1 ;; esac
[ -e "$DEVICE" ] || { echo "Camera device does not exist: $DEVICE" >&2; exit 1; }
if command -v v4l2-ctl >/dev/null 2>&1; then
  v4l2-ctl --all -d "$DEVICE" >/dev/null 2>&1 || { echo "Device is not a usable V4L2 capture source: $DEVICE" >&2; exit 1; }
fi

echo "Verified capture device: $DEVICE"
echo "Proposed analysis rate: 5 FPS"
if [ "$CONFIGURE_CROWSNEST" = true ]; then
  echo "Existing crowsnest will be backed up and configured for 1280x720 MJPEG at 15 FPS"
  echo "The analysis worker will read the loopback MJPEG stream instead of opening the camera twice"
else
  echo "The analysis worker will open the verified V4L2 device directly"
fi
if [ "$APPLY" != true ]; then echo "DRY RUN — no camera configuration changed"; exit 0; fi
[ "$(id -u)" -eq 0 ] || { echo "--apply requires root" >&2; exit 1; }
[ -n "$BACKUP" ] && [ -f "$BACKUP/manifest.env" ] || { echo "--apply requires --backup" >&2; exit 1; }
[ -f "$PREFIX/config/camera.yaml" ] || { echo "Application camera config missing" >&2; exit 1; }
cp -a "$PREFIX/config/camera.yaml" "$BACKUP/files/camera.yaml" 2>/dev/null || true
if [ "$CONFIGURE_CROWSNEST" = true ]; then
  crowsnest_config=$(systemctl cat crowsnest.service 2>/dev/null | sed -n 's|^EnvironmentFile=||p' | head -1)
  if [ -n "$crowsnest_config" ] && [ -f "$crowsnest_config" ]; then
    args=$(sed -n 's/^CROWSNEST_ARGS=//p' "$crowsnest_config" | tr -d '"')
    crowsnest_config=$(printf '%s\n' "$args" | sed -n 's/.*-c[[:space:]]\([^[:space:]]*\).*/\1/p')
  fi
  if [ -z "${crowsnest_config:-}" ] || [ ! -f "$crowsnest_config" ]; then
    crowsnest_user=$(systemctl show -p User --value crowsnest.service 2>/dev/null || true)
    crowsnest_home=$(getent passwd "$crowsnest_user" 2>/dev/null | cut -d: -f6)
    crowsnest_config="${crowsnest_home:-/nonexistent}/printer_data/config/crowsnest.conf"
  fi
  [ -f "$crowsnest_config" ] || { echo "crowsnest config not detected; application config was updated only" >&2; exit 1; }
  cp -a "$crowsnest_config" "$BACKUP/files/crowsnest.conf"
  printf '%s\n' "$crowsnest_config" > "$BACKUP/inventory/crowsnest-config-path.txt"
  cat > "$crowsnest_config" <<EOF
[crowsnest]
log_level: verbose
rollover_on_start: false
no_proxy: false

[cam 1]
mode: ustreamer
port: 8080
device: $DEVICE
resolution: 1280x720
max_fps: 15
EOF
  systemctl restart crowsnest.service
  systemctl is-active --quiet crowsnest.service || { echo "crowsnest restart failed; restore $BACKUP/files/crowsnest.conf" >&2; exit 1; }
fi
temporary="$PREFIX/config/camera.yaml.tmp"
if [ "$CONFIGURE_CROWSNEST" = true ]; then
  sed -e 's|^source:.*|source: mjpeg|' -e "s|^device:.*|device: $DEVICE|" \
    -e 's|^stream_url:.*|stream_url: http://127.0.0.1:8080/?action=stream|' "$PREFIX/config/camera.yaml" > "$temporary"
else
  sed -e 's|^source:.*|source: live|' -e "s|^device:.*|device: $DEVICE|" "$PREFIX/config/camera.yaml" > "$temporary"
fi
mv "$temporary" "$PREFIX/config/camera.yaml"
echo "Camera configuration applied. Run a snapshot/stream check before enabling plotter-vision."
