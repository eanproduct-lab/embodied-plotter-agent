# ATOL migration

The discovered ATOL is Debian 11/arm64 with KlipperScreen on X/tty7, live printer configuration on an SD-card symlink, working `/dev/video0`, and duplicate Klipper/Moonraker. These scripts do not assume those facts on another machine; they detect paths and service state before apply.

## Safe sequence

```sh
cd /path/to/embodied-plotter-agent

# 1. Creates a real backup but changes no services.
sudo deployment/atol/backup_atol.sh --output /var/backups/embodied-plotter-agent/atol-before-migration

# 2. Dry-run and then apply the remote KlipperScreen entry.
deployment/atol/configure_remote_klipperscreen.sh --host 10.156.148.6
sudo deployment/atol/configure_remote_klipperscreen.sh \
  --host 10.156.148.6 \
  --backup /var/backups/embodied-plotter-agent/atol-before-migration \
  --apply

# 3. Check the touchscreen manually. This dry-run requires remote Klipper READY.
sudo deployment/atol/disable_duplicate_services.sh \
  --remote-host 10.156.148.6 \
  --backup /var/backups/embodied-plotter-agent/atol-before-migration

# 4. Apply only after the touchscreen and Orange Pi are verified.
sudo deployment/atol/disable_duplicate_services.sh \
  --remote-host 10.156.148.6 \
  --backup /var/backups/embodied-plotter-agent/atol-before-migration \
  --apply
```

To disable the ATOL camera/nginx stack too, add `--include-camera-stack --remote-camera-url http://10.156.148.6:8080/?action=snapshot`; the script refuses without a working remote camera response.

## Rollback

```sh
sudo deployment/atol/restore_atol.sh \
  --backup /var/backups/embodied-plotter-agent/atol-before-migration \
  --apply
```

Backups are never deleted by these scripts. No script flashes the MCU or edits `printer.cfg`.

