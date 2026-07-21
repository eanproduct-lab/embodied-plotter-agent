# System Inventory

Discovery performed read-only on 2026-07-21. No remote files, services, firmware, firewall rules, or printer state were changed. Credentials are intentionally not recorded.

## Repository

- The supplied workspace was empty except for generated `work/` and `outputs/` directories.
- It was not a Git repository before this build.
- `OPENAI_API_KEY` and `OPENAI_MODEL` were not set on the development workstation.

## Supplied Klipper configurations

Both supplied snapshots describe the same Cartesian SKR Pico machine:

- MCU: RP2040 at `/dev/serial/by-id/usb-Klipper_rp2040_45503571278F3238-if00`.
- X: 0–500 mm; Y: 0–480 mm; Z: -1–20 mm.
- Firmware limits: 420 mm/s velocity and 5000 mm/s² acceleration.
- Active pen controls: `M3` lowers Z (default 11 mm), `M5` raises to Z=13 mm, and `M4` raises to Z=18 mm.
- Active support macros include `PAUSE`, `RESUME`, `CANCEL_PRINT`, `MOTOR_PROFILE`, `DRAW_MODE_ON`, and `DRAW_MODE_OFF`.
- ATOL virtual SD path: `/home/user/printer_data/gcodes`.
- Orange Pi virtual SD path: `/home/orangepi/printer_data/gcodes`.
- Orange Pi snapshot SHA-256 matches its live `printer.cfg`: `38c5c339bf7324406e80bf7349491c6b3f784513229032076eeb2e180613434f`.

The application uses a conservative 180×180 mm logical canvas by default and does not change either `printer.cfg` automatically.

## ATOL POS terminal

- Address observed: `10.156.148.233/24` on Wi-Fi.
- Hostname: `atol`.
- OS: Debian GNU/Linux 11; kernel 3.10.102; arm64.
- Python: 3.9.2.
- Storage: 7.1 GiB root filesystem, 81% used; about 1.4 GiB free.
- RAM: about 1.9 GiB; no swap.
- Active services: KlipperScreen, Klipper, Moonraker, crowsnest, nginx.
- KlipperScreen runs as `user` on X/tty7 and is the established local touchscreen UI.
- Live printer data uses SD-card symlinks, including `/home/user/printer_data/config -> /mnt/sdcard/config`.
- KlipperScreen config exists at `/home/user/printer_data/config/KlipperScreen.conf`; it contains only generated theme/language state and no explicit remote printer entry.
- Camera: `/dev/video0`; crowsnest/ustreamer is active at 640×480, 30 fps on local port 8080.
- MCU serial path is absent. Klipper is running but reports `mcu 'mcu': Unable to connect`.
- Moonraker: active on port 7125, version observed as `v0.10.0-20-g9008485`.
- Klipper: `v0.13.0-656-g4cc47cf5-dirty`.

## Orange Pi 5B

- Address observed: `10.156.148.6/24` on Wi-Fi.
- Hostname: `orangepi5b`.
- OS: Ubuntu 22.04.5 LTS; kernel 5.10.110-rockchip-rk3588; arm64.
- CPU: eight cores reported by Klipper; RAM about 3.6 GiB; swap about 1.8 GiB.
- Storage: 57 GiB root filesystem with about 47 GiB free.
- Python: 3.10.12.
- Active services: Klipper, Moonraker, nginx/Fluidd. crowsnest is enabled but failed.
- Moonraker: active on `0.0.0.0:7125`, version `v0.10.0-20-g9008485`.
- Klipper: `v0.13.0-646-g02cfc65eb-dirty`.
- MCU serial path is absent. Klipper reports `mcu 'mcu': Unable to connect`.
- Camera configuration requests `ustreamer`, `/dev/video0`, 3840×2160 at 30 fps, port 8080, with RTSP enabled.
- USB enumeration sees `0547:3018 Anchor Chips, Inc. USB3.0 Camera`, but no usable V4L2 capture node is present. Only Rockchip codec nodes `/dev/video-dec0` and `/dev/video-enc0` exist.
- crowsnest fails deterministically with `No usable Devices Found`.

## Network/API observations

- SSH port 22 and Moonraker port 7125 were reachable on both hosts during discovery.
- Both Moonraker instances trust the local RFC1918 network and answered read-only status calls.
- Both Klipper instances were in error because the configured MCU device did not exist.
- Duplicate Klipper and Moonraker services are currently enabled on ATOL and Orange Pi. They must not be disabled until the MCU is physically connected to Orange Pi, Orange Pi Klipper reaches `ready`, and remote KlipperScreen connectivity is proven.

## Confirmed blockers for physical mode

1. The SKR Pico is not currently visible on either host.
2. Orange Pi has no usable V4L2 camera device despite seeing a USB camera on the bus.
3. ATOL KlipperScreen has not yet been configured or tested against Orange Pi Moonraker.
4. No physical homing, pen-height, canvas-origin, emergency-stop, or camera calibration was authorized or tested.

These blockers do not prevent the deterministic judge demo.
