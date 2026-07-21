# Deployment

The judge demo needs no hardware and must be run first. Physical migration is a separate maintenance procedure.

## Judge demo

```sh
git clone <submission-repository>
cd embodied-plotter-agent
./run_demo.sh
```

Open `http://127.0.0.1:8000` locally. Use `.\run_demo.cmd` on Windows.
`PHYSICAL_EXECUTION_ENABLED=false` is forced by both launchers. The Orange Pi
systemd deployment also binds to loopback by default; use private Tailscale
Serve access instead of opening port 8000 publicly.

## Orange Pi application

Run detection first:

```sh
deployment/orangepi/install.sh
```

Then, in a maintenance window, use the exact install and service commands from [ORANGEPI_SETUP.md](ORANGEPI_SETUP.md). The installer reuses existing Klipper/Moonraker, records the environment and service state, and creates a timestamped backup before writing. Camera and firewall configuration are separate explicit steps.

## ATOL touchscreen

Only after Orange Pi Klipper reports `ready`, follow [ATOL_MIGRATION.md](ATOL_MIGRATION.md). The sequence is backup, verified remote KlipperScreen entry, human touchscreen check, then optional duplicate-service disable. Local services are never disabled merely because the remote port answers.

## Configuration

- `.env`: secrets/runtime toggles; never commit it.
- `config/plotter.yaml`: canvas-to-machine mapping, motion, macro allowlist, parks.
- `config/safety.yaml`: all deterministic limits and camera policy.
- `config/camera.yaml`: synthetic/live/video/RTSP/MJPEG acquisition and OpenCV thresholds.
- `config/moonraker.yaml`: endpoints, timeout, API-key environment name, simulated flag.

The discovered `printer.cfg` already defines `M3`, `M4`, `M5`, and `DRAW_MODE_ON`. Therefore this release proposes no `printer.cfg` edit. If a different machine lacks equivalent macros, physical mode must remain disabled until a reviewed fragment is created and installed manually.

## Rollback

ATOL:

```sh
sudo deployment/atol/restore_atol.sh --backup /var/backups/embodied-plotter-agent/atol-before-migration --apply
```

Orange Pi:

```sh
sudo deployment/orangepi/rollback.sh --manifest /var/backups/embodied-plotter-agent/orangepi-YYYYMMDDTHHMMSSZ/manifest.env --apply
```

Rollback moves newly installed project files into the backup instead of deleting them, restores recorded files and service states, and leaves backups intact.
