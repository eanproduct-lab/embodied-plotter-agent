from __future__ import annotations

import cv2
import numpy as np

from app.vision import SyntheticCamera, VisionPipeline


def test_synthetic_aruco_detection_and_perspective_correction(config: dict) -> None:
    camera = SyntheticCamera(config["camera"])
    pipeline = VisionPipeline(config["camera"])
    frame = camera.background()
    corners, confidence = pipeline.detect_canvas(frame)
    assert corners is not None and corners.shape == (4, 2)
    assert confidence >= 0.9
    rectified = pipeline.rectify(frame, corners)
    assert rectified.shape == (512, 512, 3)


def test_planned_vs_observed_comparison(config: dict, flower_spec, flower_optimized) -> None:
    camera = SyntheticCamera(config["camera"])
    pipeline = VisionPipeline(config["camera"])
    background = camera.background()
    complete = camera.frame_for_paths(flower_spec, flower_optimized, 1.0)
    result = pipeline.analyze(background, complete, flower_spec, flower_optimized)
    assert result.metrics.canvas_detected
    assert result.metrics.planned_path_coverage > 0.95
    assert result.metrics.mean_path_deviation_mm < 1.0
    assert result.metrics.possible_missing_segments == 0
    assert not result.metrics.out_of_bounds_detected
    assert "not metrology-grade" in result.metrics.estimate_notice


def test_missing_lines_deviation_and_out_of_bounds_are_estimated(config: dict, flower_spec, flower_optimized) -> None:
    camera = SyntheticCamera(config["camera"])
    pipeline = VisionPipeline(config["camera"])
    background = camera.background()
    current = camera.frame_for_paths(flower_spec, flower_optimized, 0.65, deviation_mm=4.0, missing_path_indexes={0, 1})
    cv2.line(current, (0, 300), (55, 300), (0, 0, 0), 4)
    result = pipeline.analyze(background, current, flower_spec, flower_optimized)
    assert 0.1 < result.metrics.execution_progress < 0.9
    assert result.metrics.mean_path_deviation_mm > 0
    assert result.metrics.out_of_bounds_detected
    assert isinstance(result.overlay_bgr, np.ndarray)
