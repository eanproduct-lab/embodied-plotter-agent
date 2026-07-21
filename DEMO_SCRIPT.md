# Three-Minute Submission Recording

Record the dedicated 16:9 dashboard at `/recording`. The commissioned Orange Pi tailnet URL is private and must not be presented as a public judge URL.

## Capture setup

- Record 1920 x 1080 at 30 fps; keep the final export at or below 2:58.
- Use the harmonic resonance-ribbon prompt already loaded on the recording page.
- Keep both live cameras, the planned SVG, safety state, progress, and vision metrics readable.
- Use only the original plotter sound under the narration. Do not add copyrighted music.
- The planning badge must say `LIVE GPT-5.6`; if it says `CACHED GPT-5.6 FIXTURE`, disclose that fact.
- Start with the pen up, the machine homed, the paper fixed, and both emergency controls reachable.

## English narration and screen direction

### 0:00-0:18 — problem and product

Show the complete dashboard and both cameras.

> Physical plotters are precise, but they do not understand creative intent, and a language model should never control motors directly. Embodied Plotter Agent connects those worlds safely: one natural-language request becomes a planned, validated, observable physical drawing.

### 0:18-0:39 — embodied architecture

Show the machine state and camera panels.

> The Orange Pi is the central host for the application, Klipper, Moonraker, GPT planning, two camera streams, local computer vision, and reporting. The ATOL touchscreen remains the local KlipperScreen controller. The SKR Pico MCU receives commands only from Klipper, never directly from the model.

### 0:39-1:01 — GPT-5.6 planning

Click **Generate validated plan** and show the structured specification.

> I enter a visual idea inspired by harmonic resonance. GPT-5.6 converts it into a strict drawing specification using only approved deterministic primitives. It cannot return Python, shell commands, arbitrary SVG, or raw G-code. The exact model and planning response are recorded for every run.

### 1:01-1:25 — deterministic safety boundary

Show SVG, path metrics, simulation, `SAFETY PASS`, and G-code whitelist status.

> Deterministic code generates the vector field, simplifies and orders the paths, simulates the toolpath, and validates canvas bounds, calibrated machine coordinates, feed rate, acceleration, duration, path length, pen sequencing, safe start and park positions, and a strict G-code whitelist. A valid plan is still not permission to move.

### 1:25-2:15 — physical execution

Approve and start the physical job. Keep the canvas and nozzle views visible.

> After explicit human approval, the validated file is uploaded through Moonraker and Klipper executes it. The canvas view shows the complete composition emerging, while the nozzle camera reveals each continuous harmonic curve. The model cannot bypass validation, modify Klipper, or disable safety checks during the run.

### 2:15-2:37 — local vision and report

Show progress metrics, rectified overlay, and report.

> Raw video stays on the Orange Pi. OpenCV analyzes a reduced stream, rectifies the paper, and estimates progress, planned-path coverage, deviation, missing lines, and out-of-bounds conditions. These are practical safety estimates, not metrology. Deterministic violations can pause or cancel execution.

### 2:37-2:56 — Codex evidence and close

Briefly show commit history, provenance, or the primary Codex task.

> Codex was my principal engineering partner. In one build task it inspected both computers, designed the distributed architecture, built and tested the agent, diagnosed cameras and MCU connectivity, restored KlipperScreen, created rollback paths, and calibrated the real canvas transform. Embodied Plotter Agent turns creative AI into physical work without giving up deterministic control.

End before 3:00.

## Hardware-free judge path

```sh
./run_demo.sh
./run_demo.sh --self-test
```

This path runs real geometry, validation, G-code, Moonraker simulation, synthetic frames, OpenCV comparison, and reporting. Cached model output, if used, is explicitly labeled.
