# Implementation Plan

Implementation status: submission-blocking demo work is complete and automated tests pass. Physical deployment remains optional and hardware-gated as described below.

## Submission-blocking work

1. Define a strict Pydantic drawing schema with a closed primitive vocabulary and no raw code fields.
2. Add a GPT-5.6 Responses API planner that returns only that schema and records the exact returned model; use an explicitly labeled cached result without an API key.
3. Generate vector paths deterministically, simplify them, optimize pen-up travel, validate all limits, and generate/parse a small Klipper G-code whitelist.
4. Simulate the path, synthetic camera stream, rectification, planned/observed comparison, progress, and final report.
5. Expose the flow through FastAPI and a dependency-light browser UI.
6. Require an execution token, `PHYSICAL_EXECUTION_ENABLED=true`, a second explicit confirmation, a ready Moonraker/Klipper connection, and a fresh valid camera observation for physical start.
7. Supply a one-command demo and automated tests.

## Demo-mode work

- Real schema parsing, geometry, path optimization, validation, G-code, simulation, OpenCV analysis, and reports.
- Simulated Moonraker state and upload/start lifecycle.
- Synthetic frames with four ArUco markers when `opencv-contrib` is available; a deterministic corner-marker fallback keeps the demo runnable on minimal OpenCV builds.
- Cached mechanical-flower planner output when `OPENAI_API_KEY` is absent, visibly labeled in the UI and report.
- Three or more deterministic sample prompts.

## Optional physical deployment

- Install the application beside the existing Orange Pi Klipper stack; do not reinstall Klipper or Moonraker.
- Configure systemd units and environment files only after backups.
- Generate, but never apply automatically, any proposed Klipper macro/config fragment.
- Repoint ATOL KlipperScreen only after confirming Orange Pi Moonraker reachability.
- Disable duplicate ATOL Klipper/Moonraker/crowsnest only after a successful remote UI test and preserve rollback.

## Hardware-dependent tasks

- Move/connect the SKR Pico USB cable to Orange Pi and verify the stable `/dev/serial/by-id` path.
- Resolve the Orange Pi camera driver/device issue and choose a stable `/dev/v4l/by-id` capture node.
- Calibrate logical canvas origin and scale within machine coordinates.
- Validate M3/M4/M5 Z heights with the actual pen and material.
- Verify homing, park, pause, cancel, and emergency-stop behavior under supervision.
- Capture camera intrinsics/extrinsics and quantify expected error for the installed geometry.

## Main risks and controls

- **Wrong host owns MCU:** physical start is blocked until only the intended Orange Pi Klipper is ready.
- **Camera absent or stale:** default response is do not start; during a job the supervisor requests pause/cancel according to policy.
- **Generated unsafe motion:** model output cannot contain raw G-code; geometry and emitted G-code are independently validated.
- **Macro mismatch:** configuration explicitly names approved pen macros; unknown macros are rejected.
- **ATOL regression:** timestamped backups, remote-connectivity gate, service-state manifest, and restore script.
- **Orange Pi package drift:** detect OS, architecture, Python, package manager, paths, and existing units before applying changes.
- **Model/API unavailable:** cached output enables the demo but is never presented as a live GPT run.
- **Vision overclaim:** metrics are estimates and are not metrology-grade.

## Milestones

1. Plans and inventory.
2. Deterministic planning/drawing/G-code core.
3. Moonraker, vision, execution, reports, and API/UI.
4. Deployment/rollback artifacts and complete documentation.
5. Test and clean-release verification.
