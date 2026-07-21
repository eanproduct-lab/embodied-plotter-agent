from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.drawing_schema.models import DrawingSpec, Point
from app.gcode.transform import canvas_bounds_to_machine
from app.geometry.engine import GeometryResult
from app.path_planner.optimize import OptimizedPaths


class ValidationIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    severity: str
    message: str


class ValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    valid: bool
    issues: list[ValidationIssue]
    path_length_mm: float
    travel_length_mm: float
    segment_count: int
    object_count: int
    estimated_duration_s: float
    bounds: tuple[float, float, float, float]


class SafetyValidator:
    def __init__(self, plotter: dict, policy: dict) -> None:
        self.plotter = plotter
        self.policy = policy

    def validate(
        self,
        spec: DrawingSpec,
        geometry: GeometryResult,
        optimized: OptimizedPaths,
    ) -> ValidationReport:
        issues: list[ValidationIssue] = []

        def reject(code: str, message: str) -> None:
            issues.append(ValidationIssue(code=code, severity="error", message=message))

        def warn(code: str, message: str) -> None:
            issues.append(ValidationIssue(code=code, severity="warning", message=message))

        margin = spec.canvas.margin_mm
        min_x, min_y, max_x, max_y = geometry.bounds
        if min_x < margin or min_y < margin or max_x > spec.canvas.width_mm - margin or max_y > spec.canvas.height_mm - margin:
            reject(
                "CANVAS_BOUNDS",
                f"geometry bounds {geometry.bounds!r} exceed drawable canvas bounds "
                f"({margin}, {margin})–({spec.canvas.width_mm - margin}, {spec.canvas.height_mm - margin})",
            )
        if len(spec.objects) > int(self.policy["max_objects"]):
            reject("OBJECT_LIMIT", f"{len(spec.objects)} objects exceed limit {self.policy['max_objects']}")
        if optimized.segment_count > int(self.policy["max_segments"]):
            reject("SEGMENT_LIMIT", f"{optimized.segment_count} segments exceed limit {self.policy['max_segments']}")
        if optimized.drawing_length_mm > float(self.policy["max_path_length_mm"]):
            reject("PATH_LENGTH", f"drawing path {optimized.drawing_length_mm:.1f} mm exceeds limit {self.policy['max_path_length_mm']} mm")

        draw_feed = float(spec.style.preferred_feed_mm_min)
        configured_draw_feed = float(self.plotter["motion"]["draw_feed_mm_min"])
        if draw_feed > float(self.policy["max_feed_mm_min"]):
            reject("FEED_LIMIT", f"requested feed {draw_feed:.1f} mm/min exceeds safety limit {self.policy['max_feed_mm_min']}")
        if draw_feed > configured_draw_feed:
            warn("FEED_CLAMPED", f"requested feed will be clamped to configured {configured_draw_feed:.1f} mm/min")

        acceleration = float(self.plotter["motion"]["acceleration_mm_s2"])
        if acceleration > float(self.policy["max_acceleration_mm_s2"]):
            reject("ACCEL_LIMIT", f"configured acceleration {acceleration:.1f} mm/s² exceeds safety limit {self.policy['max_acceleration_mm_s2']}")

        travel_feed = float(self.plotter["motion"]["travel_feed_mm_min"])
        if travel_feed > float(self.policy["max_travel_feed_mm_min"]):
            reject("TRAVEL_FEED_LIMIT", f"travel feed {travel_feed:.1f} mm/min exceeds safety limit {self.policy['max_travel_feed_mm_min']}")

        effective_draw_feed = min(draw_feed, configured_draw_feed, float(self.policy["max_feed_mm_min"]))
        duration = (
            optimized.drawing_length_mm / effective_draw_feed * 60
            + optimized.travel_length_mm / travel_feed * 60
            + len(optimized.paths) * 0.12
        )
        if duration > float(self.policy["max_duration_s"]):
            reject("DURATION_LIMIT", f"estimated duration {duration:.1f} s exceeds limit {self.policy['max_duration_s']} s")

        machine = self.plotter["machine"]
        machine_bounds = (
            float(machine["x_min_mm"]),
            float(machine["y_min_mm"]),
            float(machine["x_max_mm"]),
            float(machine["y_max_mm"]),
        )
        try:
            transformed = canvas_bounds_to_machine(geometry.bounds, machine)
        except ValueError as exc:
            reject("CANVAS_TRANSFORM", str(exc))
            transformed = machine_bounds
        if not _bounds_inside(transformed, machine_bounds):
            reject("MACHINE_BOUNDS", f"transformed drawing bounds {transformed!r} exceed machine bounds {machine_bounds!r}")
        for label, point in (
            ("start", tuple(self.plotter["park"]["start_xy_mm"])),
            ("end", tuple(self.plotter["park"]["end_xy_mm"])),
        ):
            if not _point_inside(point, machine_bounds):
                reject("PARK_BOUNDS", f"{label} park position {point!r} is outside machine bounds {machine_bounds!r}")

        tool = self.plotter["tool"]
        approved = set(tool["approved_macros"])
        for key in ("pen_down_command", "pen_up_command", "safe_up_command", "draw_mode_command"):
            if tool[key] not in approved:
                reject("PEN_MACRO", f"{key}={tool[key]!r} is not in approved macros")
        down_z = float(tool["pen_down_z_mm"])
        up_z = float(tool["pen_up_z_mm"])
        safe_z = float(tool["safe_up_z_mm"])
        clearance = float(tool["minimum_travel_clearance_mm"])
        z_min = float(self.plotter["machine"]["z_min_mm"])
        z_max = float(self.plotter["machine"]["z_max_mm"])
        if not (z_min <= down_z < up_z <= safe_z <= z_max):
            reject("TOOL_Z_ORDER", "configured pen-down, pen-up, and safe-up assumptions are invalid or outside Z limits")
        if up_z - down_z < clearance:
            reject("TOOL_CLEARANCE", f"pen-up clearance {up_z - down_z:.1f} mm is below required {clearance:.1f} mm")
        if len(optimized.paths) * 2 + 2 > int(self.policy["max_pen_transitions"]):
            reject("PEN_TRANSITIONS", "pen transition count exceeds configured limit")

        return ValidationReport(
            valid=not any(issue.severity == "error" for issue in issues),
            issues=issues,
            path_length_mm=round(optimized.drawing_length_mm, 3),
            travel_length_mm=round(optimized.travel_length_mm, 3),
            segment_count=optimized.segment_count,
            object_count=len(spec.objects),
            estimated_duration_s=round(duration, 3),
            bounds=tuple(round(value, 4) for value in geometry.bounds),
        )


def _point_inside(point: Point, bounds: tuple[float, float, float, float]) -> bool:
    return bounds[0] <= point[0] <= bounds[2] and bounds[1] <= point[1] <= bounds[3]


def _bounds_inside(inner: tuple[float, float, float, float], outer: tuple[float, float, float, float]) -> bool:
    return inner[0] >= outer[0] and inner[1] >= outer[1] and inner[2] <= outer[2] and inner[3] <= outer[3]
