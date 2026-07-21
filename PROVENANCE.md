# Provenance

## PRE-EXISTING WORK

- Physical Cartesian plotter and mechanical assembly.
- SKR Pico MCU and its existing Klipper firmware.
- Existing ATOL terminal, Linux installation, Klipper, Moonraker, KlipperScreen, crowsnest/nginx, themes, and configuration.
- Existing Orange Pi 5B hardware, Linux installation, Klipper, Moonraker, Fluidd/nginx, crowsnest configuration, and camera hardware.
- Supplied ATOL and Orange Pi `printer.cfg` snapshots, including machine pins, dimensions, homing, motor profiles, `M3`, `M4`, `M5`, `DRAW_MODE_ON`, and other macros.
- Any physical plotter tests performed before this repository.

None of those are represented as new Build Week work.

## NEW BUILD WEEK WORK CREATED WITH CODEX

- Distributed ATOL/Orange Pi architecture and read-only system inventory.
- Backup-first migration, deployment, service, firewall, camera, and rollback scripts.
- GPT-5.6 structured drawing planner, validation-repair flow, and structured observation interpretation.
- Strict drawing schema and cached demo fixtures.
- Deterministic vector generator, restricted curve library, path simplification/optimization, SVG preview, and simulator.
- Deterministic drawing safety validator, G-code generator, independent parser/whitelist, and draw-profile enforcement.
- Moonraker HTTP/WebSocket client and simulated Moonraker.
- Synthetic/live camera abstraction, ArUco rectification, difference analysis, planned-versus-observed comparison, and supervisor.
- Browser agent interface, structured storage, JSON/Markdown reports, tests, and submission documentation.

## External projects and research

- OpenAI Python SDK and Responses API are runtime dependencies for live structured planning. Official documentation informed typed parsing and exact model recording.
- FastAPI, Pydantic, NumPy, OpenCV, httpx, websockets, Uvicorn, PyYAML, and pytest are declared third-party dependencies under their respective licenses.
- `plottertools/vpype-gcode` was reviewed as an MIT profile-driven plotter exporter. It was not copied or used at runtime because profiles may emit arbitrary ASCII and its compatibility policy does not fit the closed safety boundary.
- IceSL and OrcaSlicer were reviewed as 3D-slicer ecosystems. Neither was copied or used; their scope and dependency footprint are unnecessary for a deterministic 2D pen plotter.

All application code, tests, deployment assets, and documents in this repository were created during this build. No image-generation API or raster-image generation is used.
