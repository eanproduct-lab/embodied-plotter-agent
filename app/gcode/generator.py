from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.drawing_schema.models import DrawingSpec
from app.gcode.transform import canvas_to_machine
from app.path_planner.optimize import OptimizedPaths


@dataclass(frozen=True)
class GCodeProgram:
    filename: str
    content: str
    sha256: str
    line_count: int


class GCodeGenerator:
    def __init__(self, plotter: dict, policy: dict) -> None:
        self.plotter = plotter
        self.policy = policy

    def generate(self, spec: DrawingSpec, optimized: OptimizedPaths, job_id: str) -> GCodeProgram:
        tool = self.plotter["tool"]
        machine = self.plotter["machine"]
        draw_feed = min(
            float(spec.style.preferred_feed_mm_min),
            float(self.plotter["motion"]["draw_feed_mm_min"]),
            float(self.policy["max_feed_mm_min"]),
        )
        travel_feed = min(
            float(self.plotter["motion"]["travel_feed_mm_min"]),
            float(self.policy["max_travel_feed_mm_min"]),
        )
        start = self.plotter["park"]["start_xy_mm"]
        end = self.plotter["park"]["end_xy_mm"]
        spec_hash = hashlib.sha256(spec.model_dump_json().encode("utf-8")).hexdigest()
        lines = [
            "; EMBODIED PLOTTER AGENT — generated, deterministic, validated before upload",
            f"; job_id={job_id}",
            f"; drawing_spec_sha256={spec_hash}",
            "G90",
            tool["safe_up_command"],
            tool["draw_mode_command"],
            f"G0 X{float(start[0]):.3f} Y{float(start[1]):.3f} F{travel_feed:.1f}",
        ]
        for path in optimized.paths:
            first = canvas_to_machine(path.points[0], machine)
            lines.extend(
                [
                    tool["pen_up_command"],
                    f"G0 X{first[0]:.3f} Y{first[1]:.3f} F{travel_feed:.1f}",
                    tool["pen_down_command"],
                ]
            )
            for x, y in path.points[1:]:
                machine_x, machine_y = canvas_to_machine((x, y), machine)
                lines.append(f"G1 X{machine_x:.3f} Y{machine_y:.3f} F{draw_feed:.1f}")
        lines.extend(
            [
                tool["pen_up_command"],
                "M400",
                f"G0 X{float(end[0]):.3f} Y{float(end[1]):.3f} F{travel_feed:.1f}",
                tool["safe_up_command"],
                "M400",
            ]
        )
        content = "\n".join(lines) + "\n"
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        return GCodeProgram(f"embodied_plotter_{job_id}.gcode", content, digest, len(lines))
