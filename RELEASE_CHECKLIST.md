# Release Checklist

## Submission-blocking software

- [x] One-command judge demo launcher.
- [x] Strict GPT drawing schema and explicit cached fallback.
- [x] Deterministic geometry for all supported primitives.
- [x] Deterministic path simplification and ordering.
- [x] SVG preview and toolpath animation.
- [x] Drawing safety validation and unsafe-spec rejection.
- [x] Klipper-compatible G-code generation.
- [x] Independent G-code whitelist and sequencing validation.
- [x] Simulated Moonraker upload/start/progress.
- [x] Synthetic camera, ArUco, rectification, and path comparison.
- [x] Fail-closed supervisor and report export.
- [x] Live GPT-5.6 structured mode plus recorded exact model.
- [x] ATOL backup/migration/restore scripts.
- [x] Orange Pi install/service/camera/firewall/rollback scripts.
- [x] No committed secrets.
- [x] Pre-existing and new work separated.
- [x] Sub-three-minute demo script.

## Verification required for every release

- [x] Python compile check.
- [x] Full pytest suite.
- [x] Demo self-test.
- [x] Shell syntax check.
- [x] Browser end-to-end smoke.
- [x] Clean-environment install/test from `git archive` with a new virtual environment.
- [x] Final Git status clean and final commit hash recorded at handoff.

## Hardware-dependent and intentionally incomplete

- [x] SKR Pico visible and owned by Orange Pi.
- [x] Orange Pi Klipper `ready` with the real MCU.
- [x] Two usable camera streams exposed through the Orange Pi application.
- [x] Canvas-to-machine transform calibrated by supervised pen-up center/corner traversal.
- [ ] Real ArUco accuracy characterization.
- [x] Homing and transformed drawing bounds verified under supervision.
- [ ] M3/M4/M5 and draw-profile behavior verified with the actual pen.
- [ ] Pause, cancel, emergency stop, camera-loss, and network-loss tested physically.
- [x] ATOL remote KlipperScreen tested on its touchscreen.
- [ ] ATOL migration/restore apply tested.
- [ ] Orange Pi deployment/rollback/firewall apply tested.
- [ ] Complete physical artwork executed and visually verified.

These unchecked items are not release claims and must remain unchecked until tested on the actual system.
