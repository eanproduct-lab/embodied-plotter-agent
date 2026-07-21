# Embodied Plotter Agent

Natural-language intent becomes a strict `DrawingSpec`, deterministic vector geometry, independently validated Klipper G-code, a simulated or explicitly approved execution, local OpenCV observations, and a final planned-versus-observed report.

The model never emits raw G-code or controls the MCU. Simulation is the default. Physical execution requires all deterministic gates, `PHYSICAL_EXECUTION_ENABLED=true`, an exact per-job approval phrase, an exact execution phrase, ready Moonraker/Klipper, a non-synthetic camera, and a calibrated canvas transform.

Demo video: [Embodied Plotter Agent — GPT-5.6 Plans, Klipper Draws, OpenCV Verifies](https://youtu.be/yBjaAJ7vcw0)

## Judge demo

Linux/macOS/Orange Pi:

```sh
./run_demo.sh
```

Windows PowerShell:

```powershell
.\run_demo.cmd
```

Open `http://127.0.0.1:8000`. The first run creates `.venv` and installs the project. The `.cmd` wrapper bypasses restrictive PowerShell script policy only for this checked-in launcher. With the default `api` planner backend and no `OPENAI_API_KEY`, the planner and report interpretation use conspicuously labeled cached GPT-5.6 fixtures; geometry, validation, G-code, Moonraker simulation, frames, OpenCV, and reporting remain real local execution.

Fast noninteractive proof:

```sh
./run_demo.sh --self-test
```

Expected result: JSON with `"status": "pass"`, safety-valid G-code, detected synthetic canvas, coverage/deviation estimates, and a report directory.

## Live GPT-5.6 mode

```sh
export OPENAI_API_KEY='set-outside-the-repository'
export OPENAI_MODEL='gpt-5.6-sol'
./run_demo.sh
```

The OpenAI Responses API parses directly into Pydantic models with `store=False`. Every run stores the requested model, exact returned model, response ID, purpose, and timestamp. A rejected specification can be repaired through `POST /api/jobs/{job_id}/repair`; the repaired result must pass the same deterministic validators. Final interpretation receives only aggregated plan and vision metrics, never the raw stream.

### Live mode with ChatGPT/Codex login (no Platform API key)

On a trusted private host with Codex CLI installed, authenticate the service user once and select the isolated CLI backend:

```sh
codex login --device-auth
export OPENAI_PLANNER_BACKEND=codex_cli
export OPENAI_MODEL=gpt-5.6-sol
export CODEX_BIN=/usr/local/bin/codex
./run_demo.sh
```

For a headless SSH host when device authentication is unavailable, forward the Codex callback port from the operator machine:

```sh
ssh -o ExitOnForwardFailure=yes -L 1455:127.0.0.1:1455 -t user@host "codex login"
```

This backend invokes `codex exec` ephemerally with strict JSON Schema output. Shell, apps, hooks, subagents, plugins, memories, goals, and web search are disabled; API-key variables are removed from the child environment. Pydantic validation and every deterministic drawing/G-code safety gate still run after model output.

## Demonstration prompts

1. `Draw an elegant harmonic sound-wave ribbon made from twenty-one interlaced continuous curves that converge toward two quiet endpoints and bloom into a layered interference field at the center, fitting inside a 180 by 180 millimeter canvas.`
2. `Draw a radial mechanical flower made from twelve repeated curved blades, a central spiral, and a rectangular signature area, fitting inside a 180 by 180 millimeter canvas.`
3. `Draw three concentric orbital rings around a six-sided hub, with four short alignment ticks, inside a 180 by 180 millimeter canvas.`
4. `Draw a calibration field of seven parallel sine waves with alternating phase, framed by a rectangle, inside a 180 by 180 millimeter canvas.`

## Test suite

```sh
python -m pytest -q
python -m app.demo --self-test
```

The suite covers every primitive, strict schema parsing, deterministic paths, canvas/length/segment/feed/acceleration limits, pen sequencing, draw-profile enforcement, G-code whitelist, mocked Moonraker, simulated execution, ArUco detection, perspective correction, planned/observed comparison, supervisor fail-closed behavior, structured GPT parsing, API flow, and deployment artifacts.

## Physical status

Current commissioning has the SKR Pico connected to the Orange Pi, real Klipper/Moonraker ready, two 1280 × 720 MJPEG camera views, tailnet-only HTTPS access, and remote KlipperScreen on ATOL. Homing, a supervised pen-up center-and-corner traversal, and a complete pen-down artwork passed on July 21, 2026; the physical run is shown in the public demo video above. The calibrated logical-canvas transform swaps and inverts the machine axes; generated G-code is revalidated after transformation. Physical execution is enabled only on the commissioned private host and still requires job-specific approval. Physical fault-injection scenarios are not claimed. See [SYSTEM_INVENTORY.md](SYSTEM_INVENTORY.md), [ORANGEPI_SETUP.md](ORANGEPI_SETUP.md), and [ATOL_MIGRATION.md](ATOL_MIGRATION.md).

## Documentation map

- [ARCHITECTURE.md](ARCHITECTURE.md): trust boundaries and data flow.
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md): sub-three-minute judge walkthrough.
- [SAFETY.md](SAFETY.md): deterministic controls and physical gates.
- [CAMERA_PIPELINE.md](CAMERA_PIPELINE.md): local vision pipeline and limitations.
- [DEPLOYMENT.md](DEPLOYMENT.md): deployment index and exact commands.
- [TESTING.md](TESTING.md): verified test matrix.
- [PROVENANCE.md](PROVENANCE.md): pre-existing versus Build Week work.
- [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md): release and hardware status.

## Project layout

`app/agent` owns structured GPT interactions; `drawing_schema`, `geometry`, `path_planner`, `gcode`, and `safety` form the deterministic planning boundary; `moonraker`, `execution`, `vision`, and `reports` own execution and observations; `app/static` is the dependency-light browser interface; `deployment` contains dry-run-first, backup-backed migration scripts.

License: MIT. No secrets are committed.
