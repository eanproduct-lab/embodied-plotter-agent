from __future__ import annotations

import math
import re
from pydantic import BaseModel, ConfigDict


COMMAND_RE = re.compile(r"^([A-Z_][A-Z0-9_]*|[GMT]\d+)\s*(.*)$", re.IGNORECASE)
PARAM_RE = re.compile(r"([A-Z])\s*(-?(?:\d+(?:\.\d*)?|\.\d+))", re.IGNORECASE)


class GCodeIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    line: int
    code: str
    message: str


class GCodeValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    valid: bool
    issues: list[GCodeIssue]
    command_count: int
    move_count: int
    path_length_mm: float
    final_position: tuple[float, float]
    pen_is_up: bool


def validate_gcode(content: str, plotter: dict, policy: dict) -> GCodeValidationReport:
    allowed = {str(value).upper() for value in policy["allowed_gcodes"]}
    macros = {str(value).upper() for value in plotter["tool"]["approved_macros"]}
    pen_down = str(plotter["tool"]["pen_down_command"]).upper()
    draw_mode = str(plotter["tool"]["draw_mode_command"]).upper()
    pen_up_commands = {
        str(plotter["tool"]["pen_up_command"]).upper(),
        str(plotter["tool"]["safe_up_command"]).upper(),
    }
    issues: list[GCodeIssue] = []
    position = [0.0, 0.0]
    absolute = True
    pen_up = False
    draw_mode_active = False
    command_count = move_count = 0
    length = 0.0
    machine = plotter["machine"]
    bounds = (float(machine["x_min_mm"]), float(machine["y_min_mm"]), float(machine["x_max_mm"]), float(machine["y_max_mm"]))

    def issue(line_no: int, code: str, message: str) -> None:
        issues.append(GCodeIssue(line=line_no, code=code, message=message))

    for line_no, raw in enumerate(content.splitlines(), 1):
        stripped = raw.split(";", 1)[0].strip()
        if not stripped:
            continue
        match = COMMAND_RE.fullmatch(stripped)
        if not match:
            issue(line_no, "SYNTAX", "line is not a supported G-code command")
            continue
        command, remainder = match.group(1).upper(), match.group(2).strip()
        command_count += 1
        if command not in allowed and command not in macros:
            issue(line_no, "UNKNOWN_COMMAND", f"command {command} is not whitelisted")
            continue
        params: dict[str, float] = {}
        cursor = 0
        for param in PARAM_RE.finditer(remainder):
            if remainder[cursor:param.start()].strip():
                issue(line_no, "SYNTAX", "unparsed command argument")
                break
            key = param.group(1).upper()
            if key in params:
                issue(line_no, "DUPLICATE_PARAM", f"duplicate parameter {key}")
            params[key] = float(param.group(2))
            cursor = param.end()
        if remainder[cursor:].strip():
            issue(line_no, "SYNTAX", "unparsed command argument")
        if command in macros and params:
            issue(line_no, "MACRO_ARGS", "approved generated macros must not receive arguments")
        if command == draw_mode:
            draw_mode_active = True
        if command in pen_up_commands:
            pen_up = True
        elif command == pen_down:
            pen_up = False
        elif command == "G90":
            absolute = True
        elif command == "G91":
            absolute = False
        elif command in {"G0", "G1"}:
            if not draw_mode_active:
                issue(line_no, "DRAW_MODE", "DRAW_MODE_ON must run before any generated movement")
            forbidden = set(params) - {"X", "Y", "F"}
            if forbidden:
                issue(line_no, "MOVE_PARAM", f"unsupported movement parameters: {sorted(forbidden)}")
            if command == "G0" and not pen_up:
                issue(line_no, "TRAVEL_WITH_PEN_DOWN", "G0 travel requires pen up first")
            if command == "G1" and pen_up:
                issue(line_no, "DRAW_WITH_PEN_UP", "G1 drawing move requires pen down first")
            target = position.copy()
            for axis, index in (("X", 0), ("Y", 1)):
                if axis in params:
                    target[index] = params[axis] if absolute else target[index] + params[axis]
            feed = params.get("F")
            feed_limit = float(policy["max_travel_feed_mm_min"] if command == "G0" else policy["max_feed_mm_min"])
            if feed is None or feed <= 0 or feed > feed_limit:
                issue(line_no, "FEED", f"feed must be within 0–{feed_limit:g} mm/min")
            if not (bounds[0] <= target[0] <= bounds[2] and bounds[1] <= target[1] <= bounds[3]):
                issue(line_no, "MOVE_BOUNDS", f"target {tuple(target)!r} is outside machine bounds {bounds!r}")
            length += math.hypot(target[0] - position[0], target[1] - position[1])
            position = target
            move_count += 1
        elif command == "G4":
            if set(params) - {"P", "S"} or not params:
                issue(line_no, "DWELL", "G4 requires only P or S")
            if any(value < 0 or value > 10000 for value in params.values()):
                issue(line_no, "DWELL", "dwell exceeds 10 seconds")
        elif command == "M400" and params:
            issue(line_no, "M400_ARGS", "M400 takes no arguments")
    if not pen_up:
        issue(max(1, len(content.splitlines())), "FINAL_PEN_STATE", "program must finish with pen up")
    if length > float(policy["max_path_length_mm"]) * 2:
        issue(0, "TOTAL_MOVE_LENGTH", "combined drawing and travel length exceeds safety limit")
    return GCodeValidationReport(
        valid=not issues,
        issues=issues,
        command_count=command_count,
        move_count=move_count,
        path_length_mm=round(length, 3),
        final_position=(round(position[0], 4), round(position[1], 4)),
        pen_is_up=pen_up,
    )
