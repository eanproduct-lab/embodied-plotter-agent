# Submission Draft

## Embodied Plotter Agent

Embodied Plotter Agent turns a natural-language drawing request into a typed plan, deterministic vector paths, independently validated Klipper G-code, supervised execution, local visual observations, and a final report.

The central design decision is a hard boundary between creative reasoning and physical control. GPT-5.6 interprets intent and returns a strict `DrawingSpec`; it cannot write raw G-code, Python, shell, SVG script, or Klipper configuration. A small deterministic engine owns geometry, path ordering, motion limits, pen state, duration, simulation, G-code generation, and a second whitelist parse. Physical execution requires two explicit job-specific human confirmations plus environment, Moonraker/Klipper, camera, and calibration gates.

The judge demo needs no plotter. It performs real vector generation, SVG preview, safety validation, G-code generation/parsing, simulated Moonraker upload/playback, synthetic ArUco camera generation, real local OpenCV rectification and path comparison, supervisor decisions, and report export. Without an API key only the structured planning/interpretation fixtures are cached and visibly labeled. With an API key the OpenAI Responses API parses GPT-5.6 directly into Pydantic models and records the exact returned model.

For the physical architecture, Orange Pi 5B becomes the Klipper/application/vision host while the lower-power ATOL retains KlipperScreen as the local touchscreen. Migration is optional, dry-run-first, backup-gated, and reversible. Existing Klipper/Moonraker are reused; no MCU reflash or automatic `printer.cfg` edit occurs.

Read-only discovery identified two honest hardware blockers: the SKR Pico serial device was absent and the Orange Pi USB camera had no usable V4L2 node. Accordingly, no physical motion or host mutation is claimed. The submission distinguishes the pre-existing plotter/installations from all new Build Week software in `PROVENANCE.md`.

Run: `./run_demo.sh`, open `http://127.0.0.1:8000`, and complete the visible seven-stage flow in under three minutes.
