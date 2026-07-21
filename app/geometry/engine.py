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
        if isinstance(obj, ParametricCurve) and obj.library_id == "chladni":
            return self._chladni_paths(obj)
        if isinstance(obj, ParametricCurve) and obj.library_id == "resonance_ribbon":
            return self._resonance_ribbon_paths(obj)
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
        elif obj.library_id == "hypotrochoid":
            ratio = max(2, obj.lobes)
            for i in range(steps + 1):
                t = 2 * math.pi * obj.turns * i / steps
                x = obj.scale_x_mm * (0.65 * math.cos(t) + 0.35 * math.cos((ratio - 1) * t))
                y = obj.scale_y_mm * (0.65 * math.sin(t) - 0.35 * math.sin((ratio - 1) * t))
                raw.append((obj.center[0] + x, obj.center[1] + y))
        else:
            raise ValueError("multi-path parametric libraries are emitted separately")
        return tuple(rotate(point, obj.center, obj.rotation_deg) for point in raw)

    def _resonance_ribbon_paths(self, obj: ParametricCurve) -> list[VectorPath]:
        """Emit an original woven sound-field ribbon as parallel flow lines.

        Every line is evaluated from the same bounded analytic field. A smooth
        edge taper creates quiet endpoints, while line-dependent phase and
        spacing create a layered interference focus without randomness or
        model-authored executable geometry.
        """
        line_count = obj.lobes
        steps = max(180, min(1200, self._steps(2.8 * obj.scale_x_mm, 180)))
        complexity = obj.turns
        paths: list[VectorPath] = []
        for line_index in range(line_count):
            strand = 0.0 if line_count == 1 else -1.0 + 2.0 * line_index / (line_count - 1)
            points: list[Point] = []
            for step in range(steps + 1):
                u = -1.0 + 2.0 * step / steps
                taper = max(0.0, 1.0 - u * u) ** 1.65
                center_wave = (
                    0.155 * math.sin(math.pi * (2.05 * u + 0.10))
                    + 0.072 * math.sin(math.pi * (5.00 * u - 0.18))
                )
                breathing = (
                    0.34
                    + 0.22 * math.cos(math.pi * 1.10 * u)
                    + 0.12 * math.cos(math.pi * (3.00 * u + 0.08))
                )
                woven_phase = 0.135 * math.sin(
                    math.pi * (0.48 * complexity * u + 1.35 * strand)
                ) * (1.0 - 0.28 * abs(strand))
                fine_interference = 0.040 * math.sin(
                    math.pi * (1.08 * complexity * u - 1.85 * strand)
                ) * (1.0 - strand * strand)
                endpoint_fan = 0.055 * strand
                y_normalized = endpoint_fan + taper * (
                    center_wave + strand * breathing + woven_phase + fine_interference
                )
                point = (
                    obj.center[0] + obj.scale_x_mm * u,
                    obj.center[1] + obj.scale_y_mm * y_normalized,
                )
                points.append(rotate(point, obj.center, obj.rotation_deg))
            paths.append(VectorPath(f"{obj.id}_{line_index:02d}", tuple(points)))
        return paths

    def _chladni_paths(self, obj: ParametricCurve) -> list[VectorPath]:
        """Contour an idealized square-plate standing-wave nodal field.

        The restricted library evaluates
        cos(n*pi*u)cos(m*pi*v) - cos(m*pi*u)cos(n*pi*v) = 0 and uses a
        deterministic marching-squares pass. It produces vector paths only;
        no raster input or model-authored executable code is involved.
        """
        nx = max(64, min(320, int(math.ceil(2 * obj.scale_x_mm / self.resolution))))
        ny = max(64, min(320, int(math.ceil(2 * obj.scale_y_mm / self.resolution))))
        n = int(obj.lobes)
        m = int(round(obj.turns))

        def point(i: int, j: int) -> Point:
            return (
                obj.center[0] - obj.scale_x_mm + (2 * obj.scale_x_mm * i / nx),
                obj.center[1] - obj.scale_y_mm + (2 * obj.scale_y_mm * j / ny),
            )

        def field(i: int, j: int) -> float:
            u, v = i / nx, j / ny
            return math.cos(n * math.pi * u) * math.cos(m * math.pi * v) - math.cos(m * math.pi * u) * math.cos(n * math.pi * v)

        values = [[field(i, j) for i in range(nx + 1)] for j in range(ny + 1)]
        segments: list[tuple[Point, Point]] = []

        def interpolate(a: Point, b: Point, va: float, vb: float) -> Point:
            denominator = va - vb
            t = 0.5 if abs(denominator) < 1e-15 else va / denominator
            t = min(1.0, max(0.0, t))
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

        simple_cases: dict[int, tuple[tuple[int, int], ...]] = {
            1: ((3, 0),), 2: ((0, 1),), 3: ((3, 1),), 4: ((1, 2),),
            6: ((0, 2),), 7: ((2, 3),), 8: ((2, 3),), 9: ((0, 2),),
            11: ((1, 2),), 12: ((3, 1),), 13: ((0, 1),), 14: ((3, 0),),
        }
        for j in range(ny):
            for i in range(nx):
                corners = (point(i, j), point(i + 1, j), point(i + 1, j + 1), point(i, j + 1))
                levels = (values[j][i], values[j][i + 1], values[j + 1][i + 1], values[j + 1][i])
                case = sum((1 << index) for index, value in enumerate(levels) if value >= 0)
                if case in (0, 15):
                    continue
                edge_vertices = ((0, 1), (1, 2), (2, 3), (3, 0))
                crossings: dict[int, Point] = {}
                for edge, (a_index, b_index) in enumerate(edge_vertices):
                    if (levels[a_index] >= 0) != (levels[b_index] >= 0):
                        crossings[edge] = interpolate(corners[a_index], corners[b_index], levels[a_index], levels[b_index])
                pairs = simple_cases.get(case)
                if pairs is None and case in (5, 10):
                    center_value = sum(levels) / 4
                    if (case == 5 and center_value >= 0) or (case == 10 and center_value < 0):
                        pairs = ((0, 1), (2, 3))
                    else:
                        pairs = ((3, 0), (1, 2))
                for edge_a, edge_b in pairs or ():
                    if edge_a in crossings and edge_b in crossings:
                        segments.append((crossings[edge_a], crossings[edge_b]))

        def key(value: Point) -> tuple[int, int]:
            return (round(value[0] * 1_000_000), round(value[1] * 1_000_000))

        adjacency: dict[tuple[int, int], list[int]] = {}
        endpoints: list[tuple[tuple[int, int], tuple[int, int]]] = []
        coordinates: dict[tuple[int, int], Point] = {}
        for a, b in segments:
            ka, kb = key(a), key(b)
            if ka == kb:
                continue
            index = len(endpoints)
            endpoints.append((ka, kb))
            coordinates[ka], coordinates[kb] = a, b
            adjacency.setdefault(ka, []).append(index)
            adjacency.setdefault(kb, []).append(index)

        unused = set(range(len(endpoints)))
        paths: list[VectorPath] = []

        def trace(start_node: tuple[int, int], start_edge: int) -> tuple[Point, ...]:
            nodes = [start_node]
            node, edge = start_node, start_edge
            while edge in unused:
                unused.remove(edge)
                a, b = endpoints[edge]
                node = b if node == a else a
                nodes.append(node)
                candidates = sorted(candidate for candidate in adjacency.get(node, ()) if candidate in unused)
                if not candidates:
                    break
                edge = candidates[0]
            return tuple(coordinates[item] for item in nodes)

        starts = sorted((node, edges[0]) for node, edges in adjacency.items() if len(edges) == 1)
        traces: list[tuple[Point, ...]] = []
        for node, edge in starts:
            if edge in unused:
                traces.append(trace(node, edge))
        while unused:
            edge = min(unused)
            traces.append(trace(endpoints[edge][0], edge))

        minimum_length = max(1.5, self.resolution * 2)
        for points in traces:
            if len(points) < 2 or sum(distance(a, b) for a, b in zip(points, points[1:])) < minimum_length:
                continue
            rotated = tuple(rotate(value, obj.center, obj.rotation_deg) for value in points)
            paths.append(VectorPath(f"{obj.id}_{len(paths):03d}", rotated))
        return paths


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
