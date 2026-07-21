# Devpost Submission Fields

## Project name

Embodied Plotter Agent

## Tagline

Natural-language creativity, embodied through deterministic and observable physical drawing.

## Track

Apps for Your Life

## Elevator pitch

Embodied Plotter Agent turns a creative prompt into a strict GPT-5.6 drawing plan, deterministic and safety-validated Klipper G-code, an explicitly approved physical artwork, and a local OpenCV planned-versus-observed report. The model is isolated from the motors and cannot emit arbitrary commands or bypass safety.

## Inspiration

Generative systems can propose compelling visual ideas, while plotters can execute precise motion, but connecting them directly creates an unacceptable control boundary. The project asks a practical question: can an AI interpret artistic intent while deterministic software retains complete authority over physical execution?

## What it does

A user enters a natural-language drawing request. GPT-5.6 returns only a typed specification made from a restricted primitive library. Deterministic code generates and optimizes vector paths, renders an SVG preview, simulates motion, enforces geometric and operational limits, emits Klipper G-code, and validates that G-code again with a whitelist parser. After explicit human approval, Moonraker uploads the file and Klipper executes it. Two Orange Pi camera streams show the canvas and pen tip, while local OpenCV estimates drawing progress and compares observed ink with the planned path. A final structured report records the plan, validation, execution, and vision estimates.

## How we built it

Python, FastAPI, Pydantic, NumPy, OpenCV, httpx/websockets, plain HTML/CSS/JavaScript, Klipper, Moonraker, and systemd run across an Orange Pi 5B and an ATOL touchscreen terminal. GPT-5.6 is invoked through a configurable planner backend with strict JSON Schema output. Geometry, safety, G-code, physical authorization, and execution remain deterministic. The repository includes a real hardware mode and a one-command hardware-free mode using simulated Moonraker and synthetic fiducial camera frames.

## How Codex helped

Codex served as the principal engineering collaborator in the primary build task. It inspected two existing Linux/Klipper installations and supplied configuration files, designed the distributed architecture, created migration and rollback plans before mutations, implemented the strict schema and deterministic drawing pipeline, built Moonraker and OpenCV integrations, added the recording UI and test suite, diagnosed USB camera throughput and MCU reconnects, recovered KlipperScreen, and calibrated the canvas transform with supervised pen-up motion. The dated commit history and `BUILD_WEEK_CHANGES.md` show the implementation milestones; `PROVENANCE.md` separates the pre-existing plotter from new Build Week work.

## How GPT-5.6 is used

GPT-5.6 performs the part that benefits from creative reasoning: interpreting intent, selecting deterministic primitives, producing the strict drawing specification, proposing schema-level repairs after rejected plans, and interpreting aggregated final observations. It never controls the MCU, writes raw G-code, runs shell commands, changes Klipper configuration, or overrides safety. The exact model and whether a response was live or cached are recorded with each run.

## Challenges

The hardest work was at the boundary between a creative model and physical safety: making every model output closed and typed, transforming logical art coordinates into a verified real-machine frame, preserving a working legacy touchscreen, maintaining two low-latency camera streams, and ensuring stale generated files cannot survive a calibration change. We solved these with independent validation, job-bound approvals, a second G-code parser, fail-closed execution gates, backup-first deployment, and deterministic pen-up calibration.

## Accomplishments

- A real prompt-to-Klipper pipeline where GPT-5.6 never emits G-code.
- Deterministic geometry, travel optimization, simulation, and two-stage safety validation.
- Real Orange Pi/ATOL/Klipper/Moonraker integration with two live camera views.
- Local OpenCV perspective and planned-versus-observed analysis.
- Reversible deployment and migration with no MCU reflash or automatic printer configuration changes.
- A one-command hardware-free judge demo and automated test suite.

## What we learned

Embodied agents are most convincing when intelligence and authority are deliberately separated. The language model is valuable for intent and interpretation; deterministic software is better for geometry, policy enforcement, and physical control. Operational details such as USB topology, stale job integrity, camera latency, and rollback design matter as much as model quality when software touches a real machine.

## What's next

Improve calibrated ArUco accuracy, add controlled recovery from temporary camera loss, characterize line-width and pen-position uncertainty, expand the safe parametric library, and package the system for other Klipper-based drawing machines.

## Links to insert

- Public YouTube video: `https://youtu.be/yBjaAJ7vcw0`
- Repository: `https://github.com/eanproduct-lab/embodied-plotter-agent`
- Primary Codex Session ID: `019f83a5-1148-7403-8594-b0ba947b0bdb`

## Testing instructions

Run `./run_demo.sh` on Linux/macOS/Orange Pi or `.\run_demo.cmd` on Windows, open `http://127.0.0.1:8000`, and follow the visible prompt-to-report flow. `./run_demo.sh --self-test` provides a fast noninteractive proof. No plotter, camera, API key, or account is required for judge mode; cached GPT output is explicitly labeled while all deterministic and OpenCV stages run locally.
