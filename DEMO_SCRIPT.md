# Three-Minute Submission Recording

The dedicated 16:9 page is `/recording`. On the commissioned Orange Pi tailnet it is:

```text
https://embodied-plotter-orangepi.tailcff473.ts.net/recording
```

The URL is tailnet-only. Do not publish it as a judge demo URL unless access is intentionally arranged.

## Submission constraints

The OpenAI Build Week demo must be no longer than three minutes, uploaded to YouTube, show a working project, and include English audio explaining the project plus specific uses of Codex and GPT-5.6. Public visibility is the safest interpretation of the FAQ; verify the final link from a signed-out/private window.

## Capture setup

- Record at 1920×1080, 30 fps, with the browser at 100% zoom and `/recording` full-screen.
- Capture system audio only if useful; clear English narration is mandatory.
- Keep the canvas camera as the dominant panel, the 180-degree-corrected nozzle camera immediately beside it, the planned SVG at upper right, and safety/vision telemetry visible.
- Use the harmonic sound-wave ribbon prompt already loaded in the page.
- For the final competition take, confirm the badge says `LIVE GPT-5.6`; a `CACHED GPT-5.6 FIXTURE` badge must be described honestly and should be reserved for judge/offline fallback.
- Before recording, home and calibrate under supervision, start with the pen up, clean the selected 180×180 mm region, focus both cameras, and perform a five-second test capture.

## Timed English narration

### 0:00–0:20 — problem and architecture

Show the two live cameras and blank plan.

> This is Embodied Plotter Agent. A natural-language idea becomes a validated physical drawing, while the model is isolated from motors. The Orange Pi hosts GPT planning, deterministic geometry, Klipper, Moonraker, both camera streams, local vision, and reporting. The ATOL terminal remains the local KlipperScreen controller.

### 0:20–0:45 — GPT-5.6 intent planning

Click **Generate validated plan**.

> GPT-5.6 interprets creative intent and returns only a strict drawing specification. Here it selects a restricted resonance-ribbon primitive: twenty-one deterministic flow lines shaped by a harmonic interference field. It cannot return Python, shell commands, or unrestricted G-code. The exact model used is recorded with the run.

### 0:45–1:05 — deterministic safety boundary

Point to the SVG, path length, segment count, duration, whitelist result, and `SAFETY PASS`.

> Deterministic code contours the acoustic nodal equation, optimizes pen travel, simulates the toolpath, and independently checks bounds, tool clearance, feed, acceleration, duration, path length, pen sequencing, and a strict Klipper G-code whitelist. Planning is not authorization.

### 1:05–2:25 — physical drawing

Enter the exact job-bound approval and execution phrases. Start the approved physical run. Keep the drawing and nozzle views unobstructed.

> The approved file is uploaded through Moonraker. Klipper alone commands the MCU. The large view shows the sound-field ribbon building strand by strand; the nozzle view shows each continuous curve being placed. Raw video stays on the Orange Pi. OpenCV analyzes a reduced-rate stream and the supervisor can pause or cancel on deterministic safety violations.

During visually repetitive sections, briefly point to progress, coverage, deviation, missing-segment, camera-confidence, Klipper, and physical-state indicators. Do not claim these estimates are metrology-grade.

### 2:25–2:48 — observed result and report

Show the planned-versus-observed overlay and completed report.

> The final report compares the planned vector paths with locally observed ink. GPT-5.6 receives only aggregated observations or selected snapshots, then produces a concise interpretation without authority to override safety.

### 2:48–2:58 — Codex evidence and close

Briefly show the primary Codex task or a commit/provenance panel while keeping narration continuous.

> Codex was the principal engineering partner: it inspected both computers, preserved rollback paths, migrated the architecture, diagnosed USB cameras and KlipperScreen, built and tested the agent, and added fail-closed physical gates. This is creative AI embodied through deterministic control.

End before 3:00.

## Required preflight before the final take

- `PHYSICAL_EXECUTION_ENABLED=true` only for the supervised recording window.
- Dashboard reports real Moonraker, ready Klipper, and homed required axes.
- Exact 180×180 mm machine-to-camera mapping is calibrated and `canvas_transform_calibrated=true` only after verification.
- Live canvas detection succeeds; background reference is captured before the pen touches paper.
- Both MJPEG viewing streams remain at approximately 24 fps or higher during a four-second measurement.
- The exact generated job passes drawing and G-code validation and is reviewed before approval.
- Pause, cancel, ATOL control, and emergency-stop access are within reach.
- Final YouTube link is viewable in a private browser session.

## Judge fallback

For hardware-free judging:

```sh
./run_demo.sh
```

or:

```sh
./run_demo.sh --self-test
```

The cached planner output is explicitly labeled. Geometry, validation, G-code, Moonraker simulation, synthetic frames, OpenCV comparison, and reporting still run locally.
