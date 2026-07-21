# OpenAI Build Week Submission Draft

## Project name

Embodied Plotter Agent

## Tagline

Natural-language creativity, embodied through deterministic and observable physical drawing.

## Track

Apps for Your Life

## Project description

Embodied Plotter Agent turns a natural-language drawing request into a validated physical artwork. GPT-5.6 interprets creative intent and returns only a strict, typed `DrawingSpec`. It cannot emit Python, shell commands, arbitrary SVG, or raw G-code. Deterministic software then generates vector geometry, optimizes pen travel, simulates the toolpath, validates every motion, and emits a restricted Klipper-compatible G-code subset.

The physical system uses an Orange Pi 5B as the central application, Klipper, Moonraker, camera, and local-vision host. An existing ATOL terminal remains the machine-local KlipperScreen controller. The MCU never receives model-generated commands directly. Physical execution is gated by schema validation, canvas and machine bounds, path and duration limits, feed and acceleration limits, pen-state sequencing, a second G-code whitelist parser, calibrated coordinate transforms, ready Klipper state, and explicit human approval.

Two live cameras show the full canvas and the pen tip. OpenCV runs locally on a reduced analysis stream, rectifies the canvas, compares observed ink with the planned path, and estimates progress, coverage, deviation, missing segments, and out-of-bounds conditions. These are operational estimates, not metrology-grade measurements. GPT-5.6 receives only structured observations or selected snapshots and cannot override deterministic safety decisions.

The project also includes a complete hardware-free judge mode. One command runs real geometry generation, SVG preview, validation, G-code generation and parsing, simulated Moonraker execution, synthetic camera frames, local OpenCV comparison, and final report generation. When live model access is unavailable, only the structured GPT response is replaced by a clearly labeled cached fixture.

## How GPT-5.6 is used

GPT-5.6 translates creative requests into the closed drawing schema, proposes schema-level corrections after deterministic rejection, and interprets aggregated execution observations for the final report. On the commissioned Orange Pi, the exact model is selected through `OPENAI_MODEL` and invoked through an authenticated Codex CLI backend with strict JSON Schema output. Every planning run records whether it was live or cached and the exact model identifier.

## How Codex was used

Codex was the principal engineering collaborator throughout Build Week. In the primary task it inspected the supplied Klipper configurations and both Linux hosts, designed the distributed Orange Pi/ATOL architecture, implemented the strict schema and deterministic geometry/G-code pipeline, added the Moonraker and OpenCV subsystems, built the browser recording interface, diagnosed USB camera throughput and MCU connectivity, recovered remote KlipperScreen, created backup-first deployment and rollback procedures, calibrated the real canvas transform using pen-up motion, and repeatedly ran automated and live integration checks. Key safety decisions remained human-controlled: no MCU reflash, no automatic `printer.cfg` edits, dry-run by default, and no pen-down motion without explicit authorization.

## What existed before Build Week

The physical plotter, SKR Pico firmware, ATOL and Orange Pi hardware, their existing Linux/Klipper installations, KlipperScreen, cameras, and supplied printer configurations were pre-existing. The distributed architecture, agent application, deterministic drawing and safety stack, computer-vision comparison, recording UI, deployment automation, tests, and submission documentation were created during Build Week. `PROVENANCE.md` and the dated commit history provide the detailed separation.

## Testing instructions

Linux, macOS, or Orange Pi:

```sh
./run_demo.sh
```

Windows:

```powershell
.\run_demo.cmd
```

Open `http://127.0.0.1:8000`. Choose a sample prompt, generate the plan, inspect the strict specification and SVG, confirm both validators pass, approve the job, run the simulation, inspect the local vision overlay, and export the final report. A fast noninteractive verification is available with `./run_demo.sh --self-test`.

## Required submission fields still to insert

- Public YouTube URL: `https://youtu.be/yBjaAJ7vcw0`
- Repository URL: `https://github.com/eanproduct-lab/embodied-plotter-agent`
- Primary `/feedback` Codex Session ID: `019f83a5-1148-7403-8594-b0ba947b0bdb`
