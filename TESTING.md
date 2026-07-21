# Testing

## Commands

```sh
python -m pytest -q
python -m app.demo --self-test
```

Deployment shell syntax:

```sh
find deployment -name '*.sh' -print0 | xargs -0 -n1 sh -n
```

## Automated coverage

- Strict `DrawingSpec`: unknown fields and duplicate IDs rejected.
- Geometry: line, polyline, rectangle, circle, arc, ellipse, polygon, regular polygon, spiral, sine wave, radial repetition, linear repetition, and all three restricted parametric curves.
- Path planning: simplification and nearest-neighbor/reversal determinism.
- Safety: canvas/machine bounds, path/segment/feed/acceleration/macro limits.
- G-code: safe generated order, draw profile before movement, pen sequencing, whitelist, bounds, feed, macro arguments, final pen state, unknown command rejection.
- Moonraker: status, list, upload, start, pause, resume, cancel, and emergency-stop routes against an `httpx.MockTransport` server.
- Execution isolation: `physical=false` always selects the simulated Moonraker,
  including when a real Moonraker client is configured.
- Execution: approval gate, simulated upload/playback, camera frames, final report, physical default lock.
- Vision: synthetic ArUco detection, homography/rectification, planned mask, coverage/deviation/missing/out-of-bounds estimates.
- Supervisor: do-not-start, pause, and cancel fail-closed cases.
- GPT integration: Responses `parse`, Pydantic output classes, `store=False`, reasoning configuration, exact returned model recording, repair lineage, and cached labels.
- API: complete plan/approve/execute/report flow, images, schema/sample routes, and request extra-field rejection.
- Deployment: configuration parsing, systemd hardening/placeholders, dry-run/apply gates, rollback artifacts, and credential scan.

## Manual browser verification

The full UI was exercised in the in-app browser: plan, SVG preview, 694-line G-code view at that milestone, safety pass, exact approval, simulated upload/execution, synthetic camera and overlay, 97.1% estimated progress, final report, physical button disabled, and no browser console errors. Subsequent draw-profile/report additions are covered by API and self-test; the final release test repeats browser smoke if UI assets change.

## Not tested on hardware

MCU ownership, firmware communication, homing, any motion, pen contact/heights, actual acceleration, parks, physical pause/cancel/emergency stop, camera driver, live stream, real perspective/calibration accuracy, ATOL remote touchscreen, reboots, firewall apply, and migration/rollback apply. Scripts were syntax-checked but not executed in apply mode.

No item in that list is claimed working.
