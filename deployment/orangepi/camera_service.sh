#!/usr/bin/env sh
set -eu

DEVICE=${PLOTTER_CAMERA_DEVICE:-/dev/video0}
PORT=${PLOTTER_CAMERA_PORT:-8080}
RESOLUTION=${PLOTTER_CAMERA_RESOLUTION:-1280x720}
FPS=${PLOTTER_CAMERA_FPS:-15}
[ -e "$DEVICE" ] || { echo "Camera device missing: $DEVICE" >&2; exit 1; }
command -v ustreamer >/dev/null 2>&1 || { echo "ustreamer is not installed; reuse crowsnest or install ustreamer explicitly" >&2; exit 1; }
exec ustreamer --host 127.0.0.1 --port "$PORT" --device "$DEVICE" --resolution "$RESOLUTION" --desired-fps "$FPS"

