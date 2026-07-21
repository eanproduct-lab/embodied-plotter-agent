from __future__ import annotations

from app.drawing_schema.models import Point


def canvas_to_machine(point: Point, machine: dict) -> Point:
    axes = machine.get("canvas_axis_map", ["x", "y"])
    signs = machine.get("canvas_axis_sign", [1.0, 1.0])
    if list(axes) not in (["x", "y"], ["y", "x"]):
        raise ValueError("canvas_axis_map must be [x, y] or [y, x]")
    if len(signs) != 2 or any(float(value) not in {-1.0, 1.0} for value in signs):
        raise ValueError("canvas_axis_sign must contain exactly two values from {-1, 1}")
    logical = {"x": float(point[0]), "y": float(point[1])}
    return (
        float(machine["canvas_offset_x_mm"]) + float(signs[0]) * logical[str(axes[0])],
        float(machine["canvas_offset_y_mm"]) + float(signs[1]) * logical[str(axes[1])],
    )


def canvas_bounds_to_machine(bounds: tuple[float, float, float, float], machine: dict) -> tuple[float, float, float, float]:
    min_x, min_y, max_x, max_y = bounds
    corners = [
        canvas_to_machine((x, y), machine)
        for x, y in ((min_x, min_y), (min_x, max_y), (max_x, min_y), (max_x, max_y))
    ]
    xs = [point[0] for point in corners]
    ys = [point[1] for point in corners]
    return min(xs), min(ys), max(xs), max(ys)
