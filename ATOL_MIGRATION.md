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
