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
- [ ] Clean-environment install/test — complete only after the final commit candidate is archived and retested.
- [ ] Final Git status clean and final commit hash recorded — complete at handoff.

## Hardware-dependent and intentionally incomplete

- [ ] SKR Pico visible and owned by Orange Pi.
- [ ] Orange Pi Klipper `ready` with the real MCU.
- [ ] Usable stable V4L2 camera source.
- [ ] Real ArUco/canvas calibration and accuracy characterization.
- [ ] Homing and bounds verified under supervision.
- [ ] M3/M4/M5 and draw-profile behavior verified with the actual pen.
- [ ] Pause, cancel, emergency stop, camera-loss, and network-loss tested physically.
- [ ] ATOL remote KlipperScreen tested on its touchscreen.
- [ ] ATOL migration/restore apply tested.
- [ ] Orange Pi deployment/rollback/firewall apply tested.
- [ ] Any physical drawing executed.

These unchecked items are not release claims and must remain unchecked until tested on the actual system.
