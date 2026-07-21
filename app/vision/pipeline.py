from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import cv2
import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from app.drawing_schema.models import DrawingSpec
from app.path_planner.optimize import OptimizedPaths


class VisionMetrics(BaseModel):
    model_config = ConfigDict(extra="forbid")
    canvas_detected: bool
    execution_progress: float = Field(ge=0, le=1)
    planned_path_coverage: float = Field(ge=0, le=1)
    mean_path_deviation_mm: float = Field(ge=0)
    out_of_bounds_detected: bool
    possible_missing_segments: int = Field(ge=0)
    camera_confidence: float = Field(ge=0, le=1)
    observed_at: str
    estimate_notice: str = "Computer-vision estimates; not metrology-grade measurements."


@dataclass(frozen=True)
class VisionResult:
    metrics: VisionMetrics
    rectified_bgr: np.ndarray
    overlay_bgr: np.ndarray
    observed_mask: np.ndarray
    planned_mask: np.ndarray


class SyntheticCamera:
    def __init__(self, config: dict, frame_size: int = 600) -> None:
        self.config = config
        self.frame_size = frame_size
        self.marker_size = int(config.get("marker_size_px", 44))
        self.inner_min = 70
        self.inner_max = frame_size - 70

    def background(self) -> np.ndarray:
        frame = np.full((self.frame_size, self.frame_size, 3), 246, dtype=np.uint8)
        marker_positions = {
            0: (16, 16),
            1: (self.frame_size - 16 - self.marker_size, 16),
            2: (self.frame_size - 16 - self.marker_size, self.frame_size - 16 - self.marker_size),
            3: (16, self.frame_size - 16 - self.marker_size),
        }
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        for marker_id, (x, y) in marker_positions.items():
            marker = cv2.aruco.generateImageMarker(dictionary, marker_id, self.marker_size)
            frame[y : y + self.marker_size, x : x + self.marker_size] = cv2.cvtColor(marker, cv2.COLOR_GRAY2BGR)
        cv2.rectangle(frame, (self.inner_min, self.inner_min), (self.inner_max, self.inner_max), (225, 225, 225), 1)
        return frame

    def frame_for_paths(
        self,
        spec: DrawingSpec,
        optimized: OptimizedPaths,
        progress: float,
        deviation_mm: float = 0.0,
        missing_path_indexes: set[int] | None = None,
    ) -> np.ndarray:
        frame = self.background()
        progress = min(1.0, max(0.0, float(progress)))
        total = max(optimized.drawing_length_mm, 1e-9)
        target_length = total * progress
        drawn = 0.0
        missing = missing_path_indexes or set()
        offset_px = deviation_mm / spec.canvas.width_mm * (self.inner_max - self.inner_min)
        for path_index, path in enumerate(optimized.paths):
            for first, second in zip(path.points, path.points[1:]):
                segment = ((second[0] - first[0]) ** 2 + (second[1] - first[1]) ** 2) ** 0.5
                if drawn >= target_length:
                    return frame
                fraction = min(1.0, (target_length - drawn) / max(segment, 1e-9))
                clipped = (first[0] + (second[0] - first[0]) * fraction, first[1] + (second[1] - first[1]) * fraction)
                if path_index not in missing:
                    p1 = self._canvas_to_frame(first, spec, offset_px)
                    p2 = self._canvas_to_frame(clipped, spec, offset_px)
                    cv2.line(frame, p1, p2, (25, 25, 25), 2, cv2.LINE_AA)
                drawn += segment * fraction
                if fraction < 1.0:
                    return frame
        return frame

    def _canvas_to_frame(self, point: tuple[float, float], spec: DrawingSpec, offset_px: float = 0.0) -> tuple[int, int]:
        x = self.inner_min + point[0] / spec.canvas.width_mm * (self.inner_max - self.inner_min) + offset_px
        y = self.inner_min + point[1] / spec.canvas.height_mm * (self.inner_max - self.inner_min)
        return int(round(x)), int(round(y))


class VisionPipeline:
    def __init__(self, config: dict) -> None:
        self.config = config
        self.width = int(config.get("analysis_width_px", 512))
        self.height = int(config.get("analysis_height_px", 512))
        self.threshold = int(config.get("difference_threshold", 28))

    def detect_canvas(self, frame: np.ndarray) -> tuple[np.ndarray | None, float]:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        parameters = cv2.aruco.DetectorParameters()
        detector = cv2.aruco.ArucoDetector(dictionary, parameters)
        corners, ids, _ = detector.detectMarkers(gray)
        if ids is None:
            return self._fallback_or_calibrated_canvas(gray)
        by_id = {int(marker_id): marker[0] for marker_id, marker in zip(ids.flatten(), corners)}
        required = [int(v) for v in self.config.get("corner_marker_ids", [0, 1, 2, 3])]
        if not all(marker_id in by_id for marker_id in required):
            return self._fallback_or_calibrated_canvas(gray)
        points = np.float32(
            [
                by_id[required[0]][2],
                by_id[required[1]][3],
                by_id[required[2]][0],
                by_id[required[3]][1],
            ]
        )
        return points, 0.98

    def _fallback_or_calibrated_canvas(self, gray: np.ndarray) -> tuple[np.ndarray | None, float]:
        detected = self._fallback_canvas(gray)
        if detected[0] is not None:
            return detected
        configured_size = self.config.get("calibrated_frame_size_px")
        configured_corners = self.config.get("calibrated_canvas_corners_px")
        if configured_size and configured_corners:
            width, height = (int(value) for value in configured_size)
            if gray.shape == (height, width):
                corners = np.asarray(configured_corners, dtype=np.float32)
                if corners.shape == (4, 2):
                    return corners, float(self.config.get("calibrated_canvas_confidence", 0.72))
        return None, 0.0

    def _fallback_canvas(self, gray: np.ndarray) -> tuple[np.ndarray | None, float]:
        paper = self._detect_bright_paper(gray)
        if paper is not None:
            return paper, 0.72
        _, binary = cv2.threshold(gray, 60, 255, cv2.THRESH_BINARY_INV)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        centers = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if 500 <= area <= 6000:
                x, y, w, h = cv2.boundingRect(contour)
                if 0.7 <= w / max(h, 1) <= 1.3:
                    centers.append((x + w / 2, y + h / 2))
        if len(centers) < 4:
            return None, 0.0
        sums = [x + y for x, y in centers]
        diffs = [x - y for x, y in centers]
        tl = centers[int(np.argmin(sums))]
        br = centers[int(np.argmax(sums))]
        tr = centers[int(np.argmax(diffs))]
        bl = centers[int(np.argmin(diffs))]
        inset = 30.0
        return np.float32([(tl[0] + inset, tl[1] + inset), (tr[0] - inset, tr[1] + inset), (br[0] - inset, br[1] - inset), (bl[0] + inset, bl[1] - inset)]), 0.65

    def _detect_bright_paper(self, gray: np.ndarray) -> np.ndarray | None:
        blurred = cv2.GaussianBlur(gray, (7, 7), 0)
        _, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=2)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        frame_area = float(gray.shape[0] * gray.shape[1])
        candidates: list[tuple[float, np.ndarray]] = []
        for contour in contours:
            area = float(cv2.contourArea(contour))
            ratio = area / max(frame_area, 1.0)
            if not 0.15 <= ratio <= 0.92:
                continue
            perimeter = cv2.arcLength(contour, True)
            polygon = cv2.approxPolyDP(cv2.convexHull(contour), 0.025 * perimeter, True)
            if len(polygon) != 4 or not cv2.isContourConvex(polygon):
                continue
            points = polygon.reshape(4, 2).astype(np.float32)
            ordered = self._order_quad(points)
            edge_lengths = [
                float(np.linalg.norm(ordered[(index + 1) % 4] - ordered[index]))
                for index in range(4)
            ]
            if min(edge_lengths) < min(gray.shape) * 0.2:
                continue
            candidates.append((area, ordered))
        return max(candidates, key=lambda item: item[0])[1] if candidates else None

    @staticmethod
    def _order_quad(points: np.ndarray) -> np.ndarray:
        sums = points[:, 0] + points[:, 1]
        diffs = points[:, 0] - points[:, 1]
        return np.float32(
            [
                points[int(np.argmin(sums))],
                points[int(np.argmax(diffs))],
                points[int(np.argmax(sums))],
                points[int(np.argmin(diffs))],
            ]
        )

    def rectify(self, frame: np.ndarray, corners: np.ndarray) -> np.ndarray:
        target = np.float32([(0, 0), (self.width - 1, 0), (self.width - 1, self.height - 1), (0, self.height - 1)])
        transform = cv2.getPerspectiveTransform(corners.astype(np.float32), target)
        return cv2.warpPerspective(frame, transform, (self.width, self.height))

    def planned_mask(self, spec: DrawingSpec, optimized: OptimizedPaths) -> np.ndarray:
        mask = np.zeros((self.height, self.width), dtype=np.uint8)
        for path in optimized.paths:
            points = np.array(
                [
                    [
                        round(point[0] / spec.canvas.width_mm * (self.width - 1)),
                        round(point[1] / spec.canvas.height_mm * (self.height - 1)),
                    ]
                    for point in path.points
                ],
                dtype=np.int32,
            )
            if len(points) >= 2:
                cv2.polylines(mask, [points], False, 255, 2, cv2.LINE_AA)
        return mask

    def analyze(
        self,
        background_frame: np.ndarray,
        current_frame: np.ndarray,
        spec: DrawingSpec,
        optimized: OptimizedPaths,
    ) -> VisionResult:
        corners, confidence = self.detect_canvas(current_frame)
        if corners is None:
            blank = np.zeros((self.height, self.width), dtype=np.uint8)
            image = cv2.resize(current_frame, (self.width, self.height))
            metrics = VisionMetrics(
                canvas_detected=False,
                execution_progress=0,
                planned_path_coverage=0,
                mean_path_deviation_mm=0,
                out_of_bounds_detected=False,
                possible_missing_segments=0,
                camera_confidence=0,
                observed_at=datetime.now(timezone.utc).isoformat(),
            )
            return VisionResult(metrics, image, image.copy(), blank, blank)
        background_corners, _ = self.detect_canvas(background_frame)
        if background_corners is None:
            background_corners = corners
        rectified = self.rectify(current_frame, corners)
        baseline = self.rectify(background_frame, background_corners)
        difference = cv2.cvtColor(baseline, cv2.COLOR_BGR2GRAY).astype(np.int16) - cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY).astype(np.int16)
        observed = np.where(difference > self.threshold, 255, 0).astype(np.uint8)
        planned = self.planned_mask(spec, optimized)
        tolerance_px = max(1, round(float(self.config.get("coverage_tolerance_mm", 2.0)) / spec.canvas.width_mm * self.width))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (tolerance_px * 2 + 1, tolerance_px * 2 + 1))
        observed_near = cv2.dilate(observed, kernel)
        planned_pixels = planned > 0
        coverage = float(np.count_nonzero(planned_pixels & (observed_near > 0)) / max(1, np.count_nonzero(planned_pixels)))

        inverse_planned = np.where(planned > 0, 0, 255).astype(np.uint8)
        distance_pixels = cv2.distanceTransform(inverse_planned, cv2.DIST_L2, 3)
        observed_pixels = observed > 0
        pixels_per_mm = ((self.width / spec.canvas.width_mm) + (self.height / spec.canvas.height_mm)) / 2
        deviation = float(distance_pixels[observed_pixels].mean() / pixels_per_mm) if np.any(observed_pixels) else 0.0

        missing = np.where((planned > 0) & (observed_near == 0), 255, 0).astype(np.uint8)
        component_count, _, stats, _ = cv2.connectedComponentsWithStats(missing, 8)
        possible_missing = sum(1 for index in range(1, component_count) if stats[index, cv2.CC_STAT_AREA] >= 12)
        if coverage >= 0.95:
            possible_missing = 0

        frame_difference = cv2.absdiff(background_frame, current_frame)
        full_diff = cv2.cvtColor(frame_difference, cv2.COLOR_BGR2GRAY) > self.threshold
        canvas_polygon = np.zeros(full_diff.shape, dtype=np.uint8)
        cv2.fillConvexPoly(canvas_polygon, corners.astype(np.int32), 1)
        out_of_bounds = bool(np.count_nonzero(full_diff & (canvas_polygon == 0)) > 30)

        overlay = rectified.copy()
        overlay[planned > 0] = (40, 90, 230)
        overlay[observed > 0] = (40, 190, 70)
        overlap = (planned > 0) & (observed_near > 0)
        overlay[overlap] = (40, 210, 210)
        metrics = VisionMetrics(
            canvas_detected=True,
            execution_progress=round(coverage, 4),
            planned_path_coverage=round(coverage, 4),
            mean_path_deviation_mm=round(deviation, 3),
            out_of_bounds_detected=out_of_bounds,
            possible_missing_segments=possible_missing,
            camera_confidence=round(confidence, 3),
            observed_at=datetime.now(timezone.utc).isoformat(),
        )
        return VisionResult(metrics, rectified, overlay, observed, planned)


def encode_jpeg(frame: np.ndarray, quality: int = 88) -> bytes:
    ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("failed to encode camera frame")
    return encoded.tobytes()
