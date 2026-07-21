# Rollback Plan

## ATOL one-command rollback

Run the generated command recorded by `deployment/atol/backup_atol.sh`, normally:

```sh
sudo deployment/atol/restore_atol.sh --backup /var/backups/embodied-plotter-agent/<timestamp> --apply
```

The restore procedure reinstates backed-up KlipperScreen/printer configuration and unit files, reloads systemd, restores enabled/disabled states, and restarts only services that were active in the manifest. It never deletes the backup.

## Orange Pi rollback

Run:

```sh
sudo deployment/orangepi/rollback.sh --manifest /var/backups/embodied-plotter-agent/<timestamp>/manifest.env --apply
```

This stops/disables only project-owned units, restores files the installer replaced from timestamped backups, restores firewall state when a recorded supported backend is available, reloads systemd, and leaves pre-existing Klipper/Moonraker files and repositories intact.

## Immediate operational fallback

If Orange Pi fails after MCU handoff:

1. Cancel/stop motion with the hardware emergency control or Moonraker emergency stop as appropriate.
2. Power down the plotter before moving USB.
3. Restore ATOL service/config state.
4. Move the MCU USB cable back to ATOL only while powered down.
5. Start ATOL Klipper/Moonraker and verify status before any motion.

## Rollback triggers

- Backup verification failure.
- Orange Pi Klipper not `ready` after the expected serial device appears.
- Remote KlipperScreen cannot connect reliably.
- Camera loss when the chosen policy requires camera monitoring.
- Any unexpected unit, path, package manager, architecture, display-server, or network configuration.
- Safety validator mismatch with actual machine bounds or pen macros.

Rollback scripts require explicit `--apply`; otherwise they print the proposed actions and exit without mutation.
