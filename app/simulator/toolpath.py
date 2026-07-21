from __future__ import annotations

import html
from pydantic import BaseModel, ConfigDict

from app.drawing_schema.models import DrawingSpec, Point
from app.geometry.engine import distance
from app.path_planner.optimize import OptimizedPaths


class SimulationPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    t_s: float
    x_mm: float
    y_mm: float
    pen_down: bool


class SimulationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    duration_s: float
    points: list[SimulationPoint]
    drawing_distance_mm: float
    travel_distance_mm: float


def build_simulation(spec: DrawingSpec, optimized: OptimizedPaths, plotter: dict) -> SimulationResult:
    draw_feed = min(float(spec.style.preferred_feed_mm_min), float(plotter["motion"]["draw_feed_mm_min"])) / 60
    travel_feed = float(plotter["motion"]["travel_feed_mm_min"]) / 60
    current: Point = tuple(float(v) for v in plotter["park"]["start_xy_mm"])
    now = 0.0
    points = [SimulationPoint(t_s=0, x_mm=current[0], y_mm=current[1], pen_down=False)]
    travel = drawing = 0.0
    for path in optimized.paths:
        travel_segment = distance(current, path.points[0])
        now += travel_segment / travel_feed
        travel += travel_segment
        current = path.points[0]
        points.append(SimulationPoint(t_s=now, x_mm=current[0], y_mm=current[1], pen_down=False))
        now += 0.06
        for target in path.points[1:]:
            segment = distance(current, target)
            now += segment / draw_feed
            drawing += segment
            current = target
            points.append(SimulationPoint(t_s=now, x_mm=current[0], y_mm=current[1], pen_down=True))
        now += 0.06
        points.append(SimulationPoint(t_s=now, x_mm=current[0], y_mm=current[1], pen_down=False))
    end: Point = tuple(float(v) for v in plotter["park"]["end_xy_mm"])
    travel_segment = distance(current, end)
    now += travel_segment / travel_feed
    travel += travel_segment
    points.append(SimulationPoint(t_s=now, x_mm=end[0], y_mm=end[1], pen_down=False))
    return SimulationResult(
        duration_s=round(now, 3),
        points=points,
        drawing_distance_mm=round(drawing, 3),
        travel_distance_mm=round(travel, 3),
    )


def render_svg(spec: DrawingSpec, optimized: OptimizedPaths) -> str:
    path_elements = []
    for index, path in enumerate(optimized.paths):
        commands = [f"M {path.points[0][0]:.3f} {path.points[0][1]:.3f}"]
        commands.extend(f"L {x:.3f} {y:.3f}" for x, y in path.points[1:])
        path_elements.append(
            f'<path id="path-{index}" data-source="{html.escape(path.source_id)}" d="{" ".join(commands)}" />'
        )
    title = html.escape(spec.title)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {spec.canvas.width_mm:g} {spec.canvas.height_mm:g}" '
        f'width="{spec.canvas.width_mm:g}mm" height="{spec.canvas.height_mm:g}mm" role="img" aria-label="{title}">'
        f'<title>{title}</title><rect width="100%" height="100%" fill="#f8f4ea" />'
        f'<g fill="none" stroke="#17202a" stroke-width="0.55" stroke-linecap="round" stroke-linejoin="round">'
        f'{"".join(path_elements)}</g></svg>'
    )

