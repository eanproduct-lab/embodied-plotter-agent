# Camera Pipeline

## Sources

The acquisition abstraction accepts a V4L2 node, MJPEG/RTSP URL, prerecorded video, and synthetic frames. The judge demo generates frames with four ArUco markers and progressively rasterized planned paths. Physical deployment prefers existing crowsnest for the view stream and a reduced-resolution loopback MJPEG analysis stream at about 5 FPS.

## Deterministic processing

1. Detect configured ArUco IDs 0, 1, 2, and 3; a conservative geometric fallback exists for synthetic/minimal builds.
2. Order canvas corners and compute a perspective homography.
3. Rectify background and current frames into a 512×512 top-down canvas.
4. Difference current against the pre-drawing background.
5. Rasterize the planned vector path in the same coordinate system.
6. Dilate observations only by the configured millimetre tolerance.
7. Compute planned-path coverage, distance-transform deviation, possible missing components, out-of-bounds differences, progress estimate, and camera confidence.
8. Render red planned, green observed, and yellow overlap imagery.

Example metrics:

```json
{
  "canvas_detected": true,
  "execution_progress": 0.63,
  "planned_path_coverage": 0.81,
  "mean_path_deviation_mm": 1.4,
  "out_of_bounds_detected": false,
  "possible_missing_segments": 2,
  "camera_confidence": 0.88,
  "estimate_notice": "Computer-vision estimates; not metrology-grade measurements."
}
```

These values are estimates. Perspective, pen width, lighting, paper motion, lens distortion, marker placement, occlusion, and thresholding limit accuracy. No metrology-grade claim is made.

## Supervisor behavior

- Missing canvas/camera or confidence below threshold: no-start at preflight; pause during execution.
- Moonraker disconnect: pause request.
- Estimated out-of-bounds ink: cancel request when configured.
- Mean deviation above threshold: pause request.
- Any uncertain observation defaults to no-start or pause.

The supervisor's decisions are deterministic and recorded. Emergency stop remains exposed by the Moonraker client but is not automatically issued for a noisy vision estimate; cancellation/pause policy is safer for the initial system and a human hardware emergency control remains authoritative.

## Model boundary

Raw video is never sent to GPT-5.6. The optional final interpretation receives only the planned summary and the structured metrics above. Selected snapshots could be added later through an explicit privacy/safety review, but are not used in this release.

## Current physical blocker

Orange Pi USB enumeration saw the camera, but no usable capture node was present and crowsnest reported `No usable Devices Found`. `configure_camera.sh` deliberately refuses to apply until a stable device passes a V4L2 capability check.
