# ATOL Migration

Goal: retain KlipperScreen as the machine-local UI while moving primary Klipper/Moonraker responsibility to Orange Pi. Discovery found Debian 11/arm64, KlipperScreen on X/tty7, configuration under an SD-card-backed symlink, and active duplicate Klipper/Moonraker/crowsnest/nginx. No change has been applied.

## Preconditions

- Orange Pi owns the connected SKR Pico and Moonraker reports Klipper `ready`.
- The Orange Pi address is stable.
- An operator is at the ATOL touchscreen.
- The backup destination has space and is not reused.
- Physical execution remains disabled.

## Exact sequence

```sh
cd /path/to/embodied-plotter-agent

sudo deployment/atol/backup_atol.sh \
  --output /var/backups/embodied-plotter-agent/atol-before-migration

deployment/atol/configure_remote_klipperscreen.sh --host 10.156.148.6

sudo deployment/atol/configure_remote_klipperscreen.sh \
  --host 10.156.148.6 \
  --backup /var/backups/embodied-plotter-agent/atol-before-migration \
  --apply
```

Verify the remote printer visually and exercise only status navigation. If it fails, restore immediately. If it works, run the no-change gate and only then apply:

```sh
sudo deployment/atol/disable_duplicate_services.sh \
  --remote-host 10.156.148.6 \
  --backup /var/backups/embodied-plotter-agent/atol-before-migration

sudo deployment/atol/disable_duplicate_services.sh \
  --remote-host 10.156.148.6 \
  --backup /var/backups/embodied-plotter-agent/atol-before-migration \
  --apply
```

The disable gate requires both remote status endpoints to report ready, the generated KlipperScreen host entry to exist, and KlipperScreen to remain active. Camera/nginx are retained unless `--include-camera-stack` and a working remote camera URL are explicitly supplied.

## Rollback

```sh
sudo deployment/atol/restore_atol.sh \
  --backup /var/backups/embodied-plotter-agent/atol-before-migration \
  --apply
```

The backup contains configuration, unit definitions, unit states, network inventory, architecture/package facts, checksums, and symlink targets. It is never deleted. After restore, confirm touchscreen, network, and service state before reconnecting an MCU or commanding motion.

## Applied recovery status (2026-07-21)

The remote KlipperScreen connection has now been applied and verified on the
live ATOL terminal:

- printer name: `X500 Plotter`;
- Moonraker endpoint: `10.156.148.6:7125` without TLS;
- KlipperScreen service: active with zero service restarts after the change;
- remote websocket: connected;
- remote Klipper state: `ready`;
- post-restart KlipperScreen log: no new connection errors, tracebacks, or the
  former `system_memory['used']` exception;
- captured 1024x600 display: main menu loaded with Move, More, and Gcodes.

The recovery backup is
`/home/user/plotter-backups/20260721T143100+0300_remote_klipperscreen` on ATOL.
To restore the exact preceding KlipperScreen configuration:

```sh
sudo /home/user/plotter-backups/20260721T143100+0300_remote_klipperscreen/rollback.sh
```

Duplicate local Klipper, Moonraker, crowsnest, and nginx services have
deliberately not been disabled yet. Apply that optional migration step only
after the operator confirms normal touchscreen use over a longer session.
