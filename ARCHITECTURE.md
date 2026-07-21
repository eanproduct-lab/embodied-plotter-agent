# Architecture

## Deployment split

```text
Browser / operator
        |
        v
Orange Pi 5B: FastAPI + GPT planner + deterministic pipeline + Moonraker + OpenCV
        | validated G-code only                 ^ camera frames / MJPEG
        v                                       |
Klipper host ------------------------------ toolhead camera
        |
        v
SKR Pico MCU: motion execution only

ATOL terminal: KlipperScreen -> Orange Pi Moonraker
```

ATOL remains the local touchscreen. It runs no model, planner, primary Klipper, Moonraker, or video-analysis workload after the optional migration. Orange Pi owns application data, Moonraker, Klipper host duties, model calls, deterministic planning, camera streaming/analysis, supervision, and reports. The MCU is not reachable by the model.

## Trust boundaries

1. **Untrusted intent:** free text enters `DrawingPlanner`.
2. **Typed model boundary:** Responses API output is parsed into the closed Pydantic `DrawingSpec`; unknown fields and arbitrary code are rejected.
3. **Deterministic planning:** the geometry engine supports only enumerated primitives and restricted library curves. Path simplification and nearest-neighbor ordering are deterministic.
4. **Independent drawing safety:** bounds, objects, segments, length, feed, acceleration, duration, parks, macros, and pen transitions are checked before generation.
5. **Independent G-code safety:** generated text is parsed again. Only configured `G0`, `G1`, `G4`, `G90`, `G91`, `M400`, and approved no-argument macros are accepted. `DRAW_MODE_ON` must precede movement.
6. **Human boundary:** planning and validation do not authorize execution. Approval and execution require different exact job-bound phrases.
7. **Physical boundary:** environment gate, real Moonraker, camera, canvas calibration, ready Klipper, and supervisor preflight are mandatory.
8. **Observation boundary:** OpenCV processes every analysis frame locally. GPT may receive aggregated metrics only.

## Request lifecycle

```text
Prompt -> DrawingSpec -> geometry -> simplify/order -> safety validation
       -> SVG + simulation -> G-code -> parse/whitelist -> human approval
       -> simulated/real Moonraker -> local OpenCV -> supervisor -> report
```

On deterministic rejection, an optional structured repair request can produce a new `DrawingSpec`. It creates a new job and never modifies or overrides the rejected validator result.

## Data storage

`PLOTTER_DATA_DIR/runs/<job-id>/` contains `drawing_spec.json`, preview SVG, validated G-code, camera/overlay snapshots, vision metrics, job state, and final JSON/Markdown reports. Writes use temporary files plus atomic replace. API keys remain in process environment or a mode-0600 systemd environment file.

## Runtime components

- `plotter-agent.service`: FastAPI, UI, planner, deterministic pipeline, Moonraker client, reports.
- `plotter-vision.service`: local camera health/analysis worker.
- `plotter-camera.service`: optional ustreamer wrapper; do not enable when existing crowsnest owns the port/device.
- Existing Orange Pi Klipper/Moonraker/Fluidd: reused, not reinstalled.

The smallest stack is Python, FastAPI, Pydantic, OpenAI Responses API, NumPy/OpenCV, HTTP/WebSocket Moonraker integration, and plain browser assets.
