from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from app.drawing_schema.models import (
    Arc,
    Circle,
    DrawingObject,
    DrawingSpec,
    Ellipse,
    Line,
    LinearRepetition,
    ParametricCurve,
    Point,
    Polygon,
    Polyline,
    RadialRepetition,
    Rectangle,
    RegularPolygon,
    SineWave,
    Spiral,
)


@dataclass(frozen=True)
class VectorPath:
    source_id: str
    points: tuple[Point, ...]


@dataclass(frozen=True)
class GeometryResult:
    paths: tuple[VectorPath, ...]
    segment_count: int
    path_length_mm: float
    bounds: tuple[float, float, float, float]


def distance(a: Point, b: Point) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def rotate(point: Point, center: Point, degrees: float) -> Point:
    radians = math.radians(degrees)
    cos_a, sin_a = math.cos(radians), math.sin(radians)
    dx, dy = point[0] - center[0], point[1] - center[1]
    return (
        center[0] + dx * cos_a - dy * sin_a,
        center[1] + dx * sin_a + dy * cos_a,
    )


def translate(points: Iterable[Point], dx: float, dy: float) -> tuple[Point, ...]:
    return tuple((x + dx, y + dy) for x, y in points)


class GeometryEngine:
    def __init__(self, segment_resolution_mm: float = 1.0) -> None:
        if segment_resolution_mm <= 0:
            raise ValueError("segment resolution must be positive")
        self.resolution = float(segment_resolution_mm)

    def generate(self, spec: DrawingSpec) -> GeometryResult:
        paths: list[VectorPath] = []
        for obj in spec.objects:
            paths.extend(self._object_paths(obj))
        transformed: list[VectorPath] = []
        origin = spec.composition.origin
        for path in paths:
            points = []
            for x, y in path.points:
                scaled = (
                    origin[0] + (x - origin[0]) * spec.composition.scale,
                    origin[1] + (y - origin[1]) * spec.composition.scale,
                )
                points.append(rotate(scaled, origin, spec.composition.rotation_deg))
            transformed.append(VectorPath(path.source_id, tuple(points)))
        return geometry_result(transformed)

    def _steps(self, approximate_length: float, minimum: int = 2) -> int:
        return max(minimum, min(5000, int(math.ceil(approximate_length / self.resolution))))

    def _object_paths(self, obj: DrawingObject) -> list[VectorPath]:
        if isinstance(obj, RadialRepetition):
            base = self._object_paths(obj.prototype)
            repeated: list[VectorPath] = []
            for index in range(obj.count):
                angle = obj.start_angle_deg + index * 360.0 / obj.count
                for path in base:
                    points = tuple(rotate(point, obj.center, angle) for point in path.points)
                    repeated.append(VectorPath(f"{obj.id}_{index:02d}_{path.source_id}", points))
            return repeated
        if isinstance(obj, LinearRepetition):
            base = self._object_paths(obj.prototype)
            repeated = []
            for index in range(obj.count):
                dx, dy = obj.offset_mm[0] * index, obj.offset_mm[1] * index
                for path in base:
                    repeated.append(
                        VectorPath(
                            f"{obj.id}_{index:02d}_{path.source_id}",
                            translate(path.points, dx, dy),
                        )
                    )
            return repeated
        return [VectorPath(obj.id, self._primitive_points(obj))]

    def _primitive_points(self, obj: DrawingObject) -> tuple[Point, ...]:
        if isinstance(obj, Line):
            return (obj.start, obj.end)
        if isinstance(obj, Polyline):
            points = list(obj.points)
            if obj.closed and points[0] != points[-1]:
                points.append(points[0])
            return tuple(points)
        if isinstance(obj, Rectangle):
            raw = [
                (obj.x_mm, obj.y_mm),
                (obj.x_mm + obj.width_mm, obj.y_mm),
                (obj.x_mm + obj.width_mm, obj.y_mm + obj.height_mm),
                (obj.x_mm, obj.y_mm + obj.height_mm),
                (obj.x_mm, obj.y_mm),
            ]
            center = (obj.x_mm + obj.width_mm / 2, obj.y_mm + obj.height_mm / 2)
            return tuple(rotate(point, center, obj.rotation_deg) for point in raw)
        if isinstance(obj, Circle):
            steps = self._steps(2 * math.pi * obj.radius_mm, 24)
            return tuple(
                (
                    obj.center[0] + obj.radius_mm * math.cos(2 * math.pi * i / steps),
                    obj.center[1] + obj.radius_mm * math.sin(2 * math.pi * i / steps),
                )
                for i in range(steps + 1)
            )
        if isinstance(obj, Arc):
            sweep = obj.end_angle_deg - obj.start_angle_deg
            if obj.clockwise and sweep > 0:
                sweep -= 360
            if not obj.clockwise and sweep < 0:
                sweep += 360
            steps = self._steps(abs(math.radians(sweep) * obj.radius_mm), 4)
            return tuple(
                (
                    obj.center[0] + obj.radius_mm * math.cos(math.radians(obj.start_angle_deg + sweep * i / steps)),
                    obj.center[1] + obj.radius_mm * math.sin(math.radians(obj.start_angle_deg + sweep * i / steps)),
                )
                for i in range(steps + 1)
            )
        if isinstance(obj, Ellipse):
            circumference = math.pi * (
                3 * (obj.radius_x_mm + obj.radius_y_mm)
                - math.sqrt((3 * obj.radius_x_mm + obj.radius_y_mm) * (obj.radius_x_mm + 3 * obj.radius_y_mm))
            )
            steps = self._steps(circumference, 24)
            raw = tuple(
                (
                    obj.center[0] + obj.radius_x_mm * math.cos(2 * math.pi * i / steps),
                    obj.center[1] + obj.radius_y_mm * math.sin(2 * math.pi * i / steps),
                )
                for i in range(steps + 1)
            )
            return tuple(rotate(point, obj.center, obj.rotation_deg) for point in raw)
        if isinstance(obj, Polygon):
            return tuple([*obj.points, obj.points[0]])
        if isinstance(obj, RegularPolygon):
            return tuple(
                (
                    obj.center[0] + obj.radius_mm * math.cos(math.radians(obj.rotation_deg + 360 * i / obj.sides)),
                    obj.center[1] + obj.radius_mm * math.sin(math.radians(obj.rotation_deg + 360 * i / obj.sides)),
                )
                for i in range(obj.sides + 1)
            )
        if isinstance(obj, Spiral):
            approximate = math.pi * (obj.start_radius_mm + obj.end_radius_mm) * obj.turns
            steps = self._steps(approximate, 32)
            points = []
            for i in range(steps + 1):
                t = i / steps
                radius = obj.start_radius_mm + (obj.end_radius_mm - obj.start_radius_mm) * t
                angle = math.radians(obj.rotation_deg + 360 * obj.turns * t)
                points.append((obj.center[0] + radius * math.cos(angle), obj.center[1] + radius * math.sin(angle)))
            return tuple(points)
        if isinstance(obj, SineWave):
            length = distance(obj.start, obj.end)
            steps = self._steps(length, 16)
            ux = (obj.end[0] - obj.start[0]) / length
            uy = (obj.end[1] - obj.start[1]) / length
            nx, ny = -uy, ux
            phase = math.radians(obj.phase_deg)
            return tuple(
                (
                    obj.start[0] + ux * length * i / steps + nx * obj.amplitude_mm * math.sin(2 * math.pi * (length * i / steps) / obj.wavelength_mm + phase),
                    obj.start[1] + uy * length * i / steps + ny * obj.amplitude_mm * math.sin(2 * math.pi * (length * i / steps) / obj.wavelength_mm + phase),
                )
                for i in range(steps + 1)
            )
        if isinstance(obj, ParametricCurve):
            return self._parametric(obj)
        raise TypeError(f"Unsupported object type: {type(obj).__name__}")

    def _parametric(self, obj: ParametricCurve) -> tuple[Point, ...]:
        approximate = 2 * math.pi * max(obj.scale_x_mm, obj.scale_y_mm) * obj.turns
        steps = self._steps(approximate, 48)
        raw: list[Point] = []
        if obj.library_id == "mechanical_blade":
            half = max(16, steps // 2)
            for side in (1.0, -1.0):
                sequence = range(half + 1) if side > 0 else range(half, -1, -1)
                for i in sequence:
                    t = i / half
                    x = side * obj.scale_x_mm * math.sin(math.pi * t) * (0.35 + 0.65 * t)
                    y = -(obj.scale_y_mm * (0.22 + 0.78 * t))
                    raw.append((obj.center[0] + x, obj.center[1] + y))
            raw.append(raw[0])
        elif obj.library_id == "lissajous":
            for i in range(steps + 1):
                t = 2 * math.pi * obj.turns * i / steps
                raw.append((obj.center[0] + obj.scale_x_mm * math.sin(obj.lobes * t + math.pi / 2), obj.center[1] + obj.scale_y_mm * math.sin((obj.lobes - 1) * t)))
        else:  # hypotrochoid
            ratio = max(2, obj.lobes)
            for i in range(steps + 1):
                t = 2 * math.pi * obj.turns * i / steps
                x = obj.scale_x_mm * (0.65 * math.cos(t) + 0.35 * math.cos((ratio - 1) * t))
                y = obj.scale_y_mm * (0.65 * math.sin(t) - 0.35 * math.sin((ratio - 1) * t))
                raw.append((obj.center[0] + x, obj.center[1] + y))
        return tuple(rotate(point, obj.center, obj.rotation_deg) for point in raw)


def geometry_result(paths: Iterable[VectorPath]) -> GeometryResult:
    path_tuple = tuple(paths)
    all_points = [point for path in path_tuple for point in path.points]
    if not all_points:
        return GeometryResult((), 0, 0.0, (0.0, 0.0, 0.0, 0.0))
    length = sum(distance(a, b) for path in path_tuple for a, b in zip(path.points, path.points[1:]))
    xs, ys = [p[0] for p in all_points], [p[1] for p in all_points]
    return GeometryResult(
        path_tuple,
        sum(max(0, len(path.points) - 1) for path in path_tuple),
        length,
        (min(xs), min(ys), max(xs), max(ys)),
    )

