# Orange Pi Setup

Discovery found Ubuntu 22.04/arm64, Python 3.10.12, existing Klipper/Moonraker/Fluidd, sufficient storage, no MCU serial device, and a USB camera visible on USB but without a usable V4L2 capture node. The procedure therefore stops before physical commissioning until those devices exist.

## Detection and install

```sh
cd /path/to/embodied-plotter-agent
deployment/orangepi/install.sh
sudo deployment/orangepi/install.sh --apply
```

Record the printed backup directory, then configure only project services:

```sh
sudo deployment/orangepi/configure_services.sh \
  --prefix /opt/embodied-plotter-agent \
  --user orangepi \
  --backup /var/backups/embodied-plotter-agent/orangepi-YYYYMMDDTHHMMSSZ \
  --apply
```

The scripts detect OS, architecture, package manager, Python, user/group, and service state. They do not reinstall or alter Klipper/Moonraker.

Edit `/etc/embodied-plotter-agent.env` manually, retain mode 0600, and add `OPENAI_API_KEY` outside source control. Leave `PHYSICAL_EXECUTION_ENABLED=false`.

## Camera

Resolve the driver/device issue until a stable `/dev/v4l/by-id/...` node passes `v4l2-ctl --all`. Then:

```sh
deployment/orangepi/configure_camera.sh --device /dev/v4l/by-id/REPLACE_ME

sudo deployment/orangepi/configure_camera.sh \
  --device /dev/v4l/by-id/REPLACE_ME \
  --prefix /opt/embodied-plotter-agent \
  --backup /var/backups/embodied-plotter-agent/orangepi-YYYYMMDDTHHMMSSZ \
  --configure-crowsnest \
  --apply

sudo deployment/orangepi/configure_services.sh \
  --prefix /opt/embodied-plotter-agent \
  --user orangepi \
  --backup /var/backups/embodied-plotter-agent/orangepi-YYYYMMDDTHHMMSSZ \
  --enable-vision \
  --apply
```

With crowsnest enabled, OpenCV reads its loopback MJPEG stream rather than opening the device a second time. The optional project camera service is mutually exclusive with crowsnest on the same port.

## Firewall

```sh
deployment/orangepi/configure_firewall.sh \
  --lan-cidr 10.156.148.0/24 \
  --backup /var/backups/embodied-plotter-agent/orangepi-YYYYMMDDTHHMMSSZ

sudo deployment/orangepi/configure_firewall.sh \
  --lan-cidr 10.156.148.0/24 \
  --backup /var/backups/embodied-plotter-agent/orangepi-YYYYMMDDTHHMMSSZ \
  --camera-port 8080 \
  --apply
```

Automation supports existing `ufw` only and never globally enables/disables it.

## MCU and calibration

Power down before moving USB. Do not flash the MCU. Confirm the unchanged serial ID `/dev/serial/by-id/usb-Klipper_rp2040_45503571278F3238-if00`, then start existing Klipper and require `ready`. Under human supervision verify emergency stop, homing, M3/M4/M5 heights, `DRAW_MODE_ON`, parks, 180×180 mm canvas offset, and ArUco perspective. Only after recording the correct offsets set `canvas_transform_calibrated: true` in the deployed `config/plotter.yaml`.

Finally change `config/moonraker.yaml` to `simulated: false`, verify camera source is not synthetic, and set `PHYSICAL_EXECUTION_ENABLED=true` only for an attended run. Return it to false after commissioning.

## Rollback

```sh
sudo deployment/orangepi/rollback.sh \
  --manifest /var/backups/embodied-plotter-agent/orangepi-YYYYMMDDTHHMMSSZ/manifest.env \
  --apply
```
