# Final English Voiceover

Target duration: 2 minutes 50 seconds or less. Use the screen directions in `DEMO_SCRIPT.md`.

Physical plotters are precise, but they do not understand creative intent, and a language model should never control motors directly. Embodied Plotter Agent connects those worlds safely: one natural-language request becomes a planned, validated, observable physical drawing.

The Orange Pi is the central host for the application, Klipper, Moonraker, GPT planning, two camera streams, local computer vision, and reporting. The ATOL touchscreen remains the local KlipperScreen controller. The SKR Pico MCU receives commands only from Klipper, never directly from the model.

I enter a visual idea inspired by harmonic resonance. GPT-5.6 converts it into a strict drawing specification using only approved deterministic primitives. It cannot return Python, shell commands, arbitrary SVG, or raw G-code. The exact model and planning response are recorded for every run.

Deterministic code generates the vector field, simplifies and orders the paths, simulates the toolpath, and validates canvas bounds, calibrated machine coordinates, feed rate, acceleration, duration, path length, pen sequencing, safe start and park positions, and a strict G-code whitelist. A valid plan is still not permission to move.

After explicit human approval, the validated file is uploaded through Moonraker and Klipper executes it. The canvas view shows the complete composition emerging, while the nozzle camera reveals each continuous harmonic curve. The model cannot bypass validation, modify Klipper, or disable safety checks during the run.

Raw video stays on the Orange Pi. OpenCV analyzes a reduced stream, rectifies the paper, and estimates progress, planned-path coverage, deviation, missing lines, and out-of-bounds conditions. These are practical safety estimates, not metrology. Deterministic violations can pause or cancel execution.

Codex was my principal engineering partner. In one build task it inspected both computers, designed the distributed architecture, built and tested the agent, diagnosed cameras and MCU connectivity, restored KlipperScreen, created rollback paths, and calibrated the real canvas transform.

Judges can run the complete hardware-free path with one command. Real geometry, safety validation, G-code, simulated Moonraker, synthetic camera frames, OpenCV comparison, and final reporting all execute locally. Embodied Plotter Agent turns creative AI into physical work without giving up deterministic control.

