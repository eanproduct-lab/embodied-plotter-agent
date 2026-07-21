from __future__ import annotations

from dataclasses import dataclass

from app.drawing_schema.models import Point
from app.geometry.engine import VectorPath, distance, geometry_result


@dataclass(frozen=True)
class OptimizedPaths:
    paths: tuple[VectorPath, ...]
    drawing_length_mm: float
    travel_length_mm: float
    segment_count: int


def _point_line_distance(point: Point, start: Point, end: Point) -> float:
    if start == end:
        return distance(point, start)
    dx, dy = end[0] - start[0], end[1] - start[1]
    t = max(0.0, min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / (dx * dx + dy * dy)))
    projected = (start[0] + t * dx, start[1] + t * dy)
    return distance(point, projected)


def simplify_path(points: tuple[Point, ...], tolerance_mm: float) -> tuple[Point, ...]:
    if len(points) <= 2 or tolerance_mm <= 0:
        return points
    closed = points[0] == points[-1]
    core = points[:-1] if closed else points
    if len(core) <= 2:
        return points

    def rdp(values: tuple[Point, ...]) -> tuple[Point, ...]:
        if len(values) <= 2:
            return values
        distances = [_point_line_distance(p, values[0], values[-1]) for p in values[1:-1]]
        max_distance = max(distances, default=0.0)
        if max_distance <= tolerance_mm:
            return (values[0], values[-1])
        index = distances.index(max_distance) + 1
        left, right = rdp(values[: index + 1]), rdp(values[index:])
        return left[:-1] + right

    simplified = rdp(tuple(core))
    if closed:
        simplified = simplified + (simplified[0],)
    return simplified


def optimize_paths(
    paths: tuple[VectorPath, ...],
    start_xy: Point = (0.0, 0.0),
    tolerance_mm: float = 0.05,
    allow_reversal: bool = True,
) -> OptimizedPaths:
    remaining = [VectorPath(path.source_id, simplify_path(path.points, tolerance_mm)) for path in paths]
    ordered: list[VectorPath] = []
    current = start_xy
    travel = 0.0
    while remaining:
        candidates: list[tuple[float, int, bool]] = []
        for index, path in enumerate(remaining):
            candidates.append((distance(current, path.points[0]), index, False))
            if allow_reversal and path.points[0] != path.points[-1]:
                candidates.append((distance(current, path.points[-1]), index, True))
        _, chosen_index, reverse = min(candidates, key=lambda item: (round(item[0], 12), item[1], item[2]))
        chosen = remaining.pop(chosen_index)
        if reverse:
            chosen = VectorPath(chosen.source_id, tuple(reversed(chosen.points)))
        travel += distance(current, chosen.points[0])
        ordered.append(chosen)
        current = chosen.points[-1]
    result = geometry_result(ordered)
    return OptimizedPaths(tuple(ordered), result.path_length_mm, travel, result.segment_count)

