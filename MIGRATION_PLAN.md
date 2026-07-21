# Migration Plan

Physical migration is optional and is not part of the judge demo. Every apply step is gated; discovery and backup are safe read-only/default actions.

## Phase 0 — Preconditions

- Keep physical execution disabled.
- Confirm a maintenance window and local access to the ATOL touchscreen and plotter power.
- Confirm the SKR Pico is powered down before moving USB cabling.
- Confirm Orange Pi and ATOL are on a stable LAN and that Orange Pi has a stable address or hostname.

## Phase 1 — Backup, no service changes

1. Run `deployment/atol/backup_atol.sh` on ATOL.
2. Run the Orange Pi install script in detection/dry-run mode.
3. Copy both backup manifests off-device.
4. Verify checksums and free space.

The ATOL backup includes KlipperScreen configuration, printer data config, relevant systemd unit files, current enabled/active states, network state, package/architecture facts, and symlink targets. Backups are never deleted by project scripts.

## Phase 2 — Prepare Orange Pi

1. Install the application into a dedicated directory/virtual environment.
2. Reuse the live Klipper and Moonraker services discovered at `/home/orangepi`.
3. Install `plotter-agent.service` and `plotter-vision.service`; leave them stopped until configuration validates.
4. Configure the camera only after a usable capture device is detected.
5. Apply firewall rules only with explicit `--apply` and preserve an exact rollback manifest.

## Phase 3 — Hardware handoff

1. Stop both Klipper services only during the supervised maintenance window.
2. Move the SKR Pico USB connection to Orange Pi; do not flash it.
3. Verify the existing serial ID appears unchanged.
4. Start Orange Pi Klipper and require Moonraker to report `ready`.
5. Validate status only; do not home or move yet.

## Phase 4 — Remote KlipperScreen

1. Generate a proposed ATOL KlipperScreen entry for Orange Pi.
2. Test TCP and Moonraker API connectivity from ATOL.
3. Apply the KlipperScreen config, restart KlipperScreen only, and verify the remote printer is visible.
4. If the test fails, restore immediately; leave local Klipper/Moonraker untouched.

## Phase 5 — Remove duplicate responsibility

Only after Orange Pi Klipper is ready and ATOL KlipperScreen works remotely:

1. Disable/stop ATOL Klipper, Moonraker, crowsnest, and nginx only through the gated script.
2. Keep KlipperScreen enabled and running.
3. Confirm ATOL reboot persistence and one-command rollback.

## Phase 6 — Supervised physical commissioning

1. Validate emergency stop and cancel without motion.
2. Verify homing and travel limits manually under supervision.
3. Calibrate pen-up/down and canvas transform.
4. Run a tiny pen-up-only path at conservative speed.
5. Run a small drawing with a human at the machine.
6. Enable application physical execution only after all checks pass.

## Acceptance gates

- No step continues on unknown service names, unknown package manager, missing backup, failed checksum, missing MCU, non-ready Klipper, missing camera when required, or failed remote UI.
- Any uncertainty results in no-start or safe pause.
