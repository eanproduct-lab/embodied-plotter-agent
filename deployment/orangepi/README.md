# Orange Pi 5B deployment

Discovery found Ubuntu 22.04/arm64, Python 3.10.12, working Klipper/Moonraker/Fluidd, about 47 GiB free, and failed crowsnest because the USB camera has no V4L2 capture node. The deployment reuses Klipper and Moonraker and never reflashes the SKR Pico.

## Install and configure services

```sh
cd /path/to/embodied-plotter-agent

# Detection only.
deployment/orangepi/install.sh

# Install the application; record the printed backup path.
sudo deployment/orangepi/install.sh --apply

# Example with the path printed by install.sh.
sudo deployment/orangepi/configure_services.sh \
  --prefix /opt/embodied-plotter-agent \
  --user orangepi \
  --backup /var/backups/embodied-plotter-agent/orangepi-YYYYMMDDTHHMMSSZ \
  --apply
```

Add `OPENAI_API_KEY` manually to `/etc/embodied-plotter-agent.env` with mode 0600. Keep `OPENAI_MODEL=gpt-5.6-sol` (or another available GPT-5.6 model). `PHYSICAL_EXECUTION_ENABLED=false` remains the default.

The agent binds to `127.0.0.1:8000` by default. For remote browser access,
keep that loopback binding and expose it only inside a private tailnet with
Tailscale Serve. Do not open port 8000 on the public network.

## Private browser access with Tailscale

Install Tailscale from its official repository for the detected OS release,
join the Orange Pi to the operator's tailnet, and keep DNS/route acceptance
disabled unless those features are independently required:

```sh
sudo tailscale up \
  --hostname=embodied-plotter-orangepi \
  --accept-dns=false \
  --accept-routes=false

sudo tailscale serve --bg --yes http://127.0.0.1:8000
tailscale serve status
```

Tailscale Serve might require one-time enablement by a tailnet administrator.
Install Tailscale on the Windows or Linux operator device, sign in to the same
tailnet, and open the HTTPS URL printed by `tailscale serve status`. Do not use
Tailscale Funnel for this application.

To remove only the proxy configuration:

```sh
sudo tailscale serve reset
```

## Camera

The current discovered USB device is not a usable V4L2 source, so the apply command must fail until the driver/device problem is fixed. After `/dev/v4l/by-id/...` exists:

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

The project prefers the existing crowsnest service. `plotter-camera.service` is optional and must not be enabled alongside crowsnest on the same port.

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

Only `ufw` apply is automated; other backends are reported for manual configuration. The script never enables or disables the firewall globally.

## MCU and Klipper configuration

Do not flash the MCU. Power down before moving its USB cable to Orange Pi, verify `/dev/serial/by-id/usb-Klipper_rp2040_45503571278F3238-if00`, then start the existing Orange Pi Klipper. The live Orange Pi `printer.cfg` already contains the verified `M3` (down), `M5` (up), and `M4` (safe up) macros used by this project. No automatic `printer.cfg` change or additional fragment is required.

## Rollback

```sh
sudo deployment/orangepi/rollback.sh \
  --manifest /var/backups/embodied-plotter-agent/orangepi-YYYYMMDDTHHMMSSZ/manifest.env \
  --apply
```
