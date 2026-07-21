# Three-Minute Demo Script

## Before judges enter

```sh
./run_demo.sh
```

Open `http://127.0.0.1:8000`, keep `PHYSICAL LOCKED` visible, and select the mechanical-flower prompt. Without an API key the page explicitly says cached GPT-5.6 output. For competition mode set `OPENAI_API_KEY` before launch and point out the exact returned model.

## 0:00–0:25 — intent and boundary

Say: “This system turns drawing intent into physical action without letting the model touch motors. GPT-5.6 can return only this strict drawing schema; every later stage is deterministic.”

Click **Generate validated plan**.

## 0:25–0:55 — real geometry and safety

Show the specification and mechanical-flower SVG. Point out 12 repeated restricted blades, spiral, signature rectangle, path length, segment count, duration, and `PASS`.

Say: “Unknown fields, outside-canvas geometry, excessive path/feed/acceleration, and unsafe pen sequencing are rejected before upload.”

## 0:55–1:20 — generated G-code and simulation

Open G-code. Show `G90`, safe-up, `DRAW_MODE_ON`, safe travel, `M3` drawing, `M5` travel, park, and final safe-up. Replay the toolpath.

Say: “A second parser accepts only the configured whitelist. Model-provided G-code never enters this path.”

## 1:20–1:45 — explicit authorization

Check the review box, click **Approve exact plan**, then **Execute in simulation** and confirm.

Say: “Planning is not authorization. Approval and execution are separate exact job-bound confirmations. Physical mode also needs an environment gate, real ready Klipper, camera, and calibrated canvas.”

## 1:45–2:25 — embodied observation

Show the synthetic camera playback and planned/observed overlay.

Say: “These are generated camera frames, but the OpenCV work is real: ArUco canvas detection, perspective correction, background difference, path raster comparison, coverage, deviation, missing-line, and out-of-bounds estimates. Raw frames stay local.”

## 2:25–2:50 — report and architecture

Download/show the report. Point out exact planner model, cached/live flag, G-code hash, planned metrics, observed estimates, supervisor decisions, limitations, and structured high-level interpretation.

Say: “The final interpretation sees aggregated observations only, and cannot override safety.”

## 2:50–3:00 — physical readiness truth

Say: “The hardware migration is intentionally not claimed complete: discovery found no MCU serial device and no Orange Pi V4L2 camera node. Backup/rollback scripts exist, ATOL remains untouched, and physical execution stays locked until commissioning.”

## Backup proof if UI is unavailable

```sh
./run_demo.sh --self-test
```

The JSON result demonstrates the same real deterministic pipeline without a browser.
