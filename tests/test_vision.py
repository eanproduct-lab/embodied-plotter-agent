from __future__ import annotations

import cv2
import httpx
import numpy as np

from app.vision import HTTPSnapshotSource, SyntheticCamera, VisionPipeline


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


def test_bright_paper_quadrilateral_fallback(config: dict) -> None:
    frame = np.full((480, 720, 3), (70, 80, 85), dtype=np.uint8)
    expected = np.float32([[120, 70], [610, 92], [585, 420], [95, 395]])
    cv2.fillConvexPoly(frame, expected.astype(np.int32), (235, 238, 232))
    cv2.circle(frame, (150, 105), 14, (45, 45, 45), -1)
    pipeline = VisionPipeline(config["camera"])
    corners, confidence = pipeline.detect_canvas(frame)
    assert corners is not None and confidence == 0.72
    assert np.max(np.abs(corners - expected)) < 12


def test_http_snapshot_source_decodes_jpeg() -> None:
    expected = np.full((32, 48, 3), (25, 100, 220), dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", expected)
    assert ok

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://camera.test/snapshot.jpg"
        return httpx.Response(200, content=encoded.tobytes(), headers={"Content-Type": "image/jpeg"})

    source = HTTPSnapshotSource("http://camera.test/snapshot.jpg", transport=httpx.MockTransport(handler))
    frame = source.read()
    source.close()
    assert frame.shape == expected.shape
    assert abs(float(frame.mean()) - float(expected.mean())) < 3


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


def test_calibrated_canvas_survives_temporary_contour_occlusion(config: dict) -> None:
    camera_config = config["camera"]
    camera_config["calibrated_frame_size_px"] = [800, 600]
    camera_config["calibrated_canvas_corners_px"] = [[10, 10], [790, 10], [790, 590], [10, 590]]
    camera_config["calibrated_canvas_confidence"] = 0.72
    frame = np.full((600, 800, 3), 127, dtype=np.uint8)

    corners, confidence = VisionPipeline(camera_config).detect_canvas(frame)

    assert corners is not None
    assert corners.tolist() == [[10.0, 10.0], [790.0, 10.0], [790.0, 590.0], [10.0, 590.0]]
    assert confidence == 0.72
