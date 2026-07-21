# Build Week Changes

## Milestone 1 — discovery and plans

- Read-only inventory of supplied configs and both Linux hosts.
- Confirmed machine bounds, SKR Pico serial ID, active pen macros, service duplication, camera state, and hardware blockers.
- Added implementation, migration, and rollback plans.

## Milestone 2 — deterministic drawing core

- Closed Pydantic drawing schema.
- Deterministic primitives, restricted curves, repetitions, resolution control, simplification, and path ordering.
- Safety validator, SVG/simulation generation, G-code generator, and independent whitelist parser.
- GPT-5.6 Responses structured planner with explicit cached demo fixture.

## Milestone 3 — embodied demo

- Simulated and real Moonraker clients.
- OpenCV ArUco/perspective/difference/coverage/deviation pipeline.
- Fail-closed execution supervisor and structured final reports.
- FastAPI and plain browser UI covering the complete judge flow.

## Milestone 4 — deployment and hardening

- ATOL backup, remote KlipperScreen configuration, gated duplicate-service disable, and restore.
- Orange Pi detection/install, systemd, camera, firewall, and rollback scripts.
- `DRAW_MODE_ON` enforcement before every generated movement and physical canvas-calibration gate.

## Milestone 5 — verification and release

- Automated test matrix across schema, every primitive, G-code, Moonraker, execution, vision, GPT parsing, API, and deployment.
- Structured GPT repair endpoint and aggregated-observation interpretation without video transfer.
- Complete operational, safety, provenance, demonstration, and submission documentation.

Commit history preserves each working milestone.
