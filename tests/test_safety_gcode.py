from __future__ import annotations

from copy import deepcopy

from app.agent.cached import cached_spec
from app.drawing_schema.models import DrawingSpec
from app.gcode import GCodeGenerator, validate_gcode
from app.gcode.transform import canvas_bounds_to_machine, canvas_to_machine
from app.geometry import GeometryEngine
from app.path_planner import optimize_paths
from app.safety import SafetyValidator


def build(spec: DrawingSpec, config: dict):
    geometry = GeometryEngine(1.0).generate(spec)
    optimized = optimize_paths(geometry.paths, (0, 0), 0.05, True)
    return geometry, optimized


def test_canvas_bound_rejection(config: dict) -> None:
    spec = DrawingSpec.model_validate(
        {
            "title": "unsafe edge",
            "canvas": {"width_mm": 180, "height_mm": 180, "margin_mm": 10},
            "composition": {"origin": [90, 90], "rotation_deg": 0, "scale": 1},
            "objects": [{"id": "bad", "type": "line", "start": [0, 0], "end": [20, 20]}],
            "style": {"detail_level": 0.5, "line_spacing_mm": 3, "preferred_feed_mm_min": 1200},
        }
    )
    geometry, optimized = build(spec, config)
    report = SafetyValidator(config["plotter"], config["safety"]).validate(spec, geometry, optimized)
    assert not report.valid
    assert "CANVAS_BOUNDS" in {issue.code for issue in report.issues}


def test_path_segment_and_feed_limits(config: dict, flower_spec) -> None:
    geometry, optimized = build(flower_spec, config)
    policy = deepcopy(config["safety"])
    policy["max_path_length_mm"] = 100
    policy["max_segments"] = 10
    fast = flower_spec.model_copy(deep=True)
    fast.style.preferred_feed_mm_min = 4000
    report = SafetyValidator(config["plotter"], policy).validate(fast, geometry, optimized)
    codes = {issue.code for issue in report.issues}
    assert {"PATH_LENGTH", "SEGMENT_LIMIT", "FEED_LIMIT"} <= codes


def test_generated_gcode_has_safe_order_and_whitelist(config: dict, flower_spec) -> None:
    geometry, optimized = build(flower_spec, config)
    program = GCodeGenerator(config["plotter"], config["safety"]).generate(flower_spec, optimized, "testjob")
    lines = [line for line in program.content.splitlines() if line and not line.startswith(";")]
    assert lines[:4] == ["G90", "M4", "DRAW_MODE_ON", "G0 X0.000 Y0.000 F3000.0"]
    assert lines[-3:] == ["G0 X0.000 Y0.000 F3000.0", "M4", "M400"]
    report = validate_gcode(program.content, config["plotter"], config["safety"])
    assert report.valid, report.issues
    assert report.pen_is_up


def test_gcode_rejects_unknown_commands_and_motion_before_draw_mode(config: dict) -> None:
    unsafe = "G90\nM4\nG0 X10 Y10 F1000\nRESTART\n"
    report = validate_gcode(unsafe, config["plotter"], config["safety"])
    codes = {issue.code for issue in report.issues}
    assert "DRAW_MODE" in codes
    assert "UNKNOWN_COMMAND" in codes


def test_gcode_rejects_bad_pen_sequence_bounds_feed_and_macro_args(config: dict) -> None:
    unsafe = "G90\nM4\nDRAW_MODE_ON X1\nM3\nG0 X10 Y10 F9000\nM5\nG1 X600 Y10 F1200\nM3\n"
    report = validate_gcode(unsafe, config["plotter"], config["safety"])
    codes = {issue.code for issue in report.issues}
    assert {"MACRO_ARGS", "TRAVEL_WITH_PEN_DOWN", "FEED", "DRAW_WITH_PEN_UP", "MOVE_BOUNDS", "FINAL_PEN_STATE"} <= codes


def test_acceleration_requires_approved_draw_profile(config: dict, flower_spec) -> None:
    altered = deepcopy(config["plotter"])
    altered["tool"]["approved_macros"].remove("DRAW_MODE_ON")
    geometry, optimized = build(flower_spec, config)
    report = SafetyValidator(altered, config["safety"]).validate(flower_spec, geometry, optimized)
    assert not report.valid
    assert any(issue.code == "PEN_MACRO" for issue in report.issues)


def test_tool_clearance_assumptions_are_enforced(config: dict, flower_spec) -> None:
    altered = deepcopy(config["plotter"])
    altered["tool"]["pen_up_z_mm"] = 11.5
    geometry, optimized = build(flower_spec, config)
    report = SafetyValidator(altered, config["safety"]).validate(flower_spec, geometry, optimized)
    assert not report.valid
    assert any(issue.code == "TOOL_CLEARANCE" for issue in report.issues)


def test_calibrated_swapped_inverted_canvas_transform_is_deterministic(config: dict, flower_spec) -> None:
    altered = deepcopy(config["plotter"])
    altered["machine"].update(
        {
            "canvas_offset_x_mm": 221.0,
            "canvas_offset_y_mm": 260.0,
            "canvas_axis_map": ["y", "x"],
            "canvas_axis_sign": [-1.0, -1.0],
        }
    )
    assert canvas_to_machine((0.0, 0.0), altered["machine"]) == (221.0, 260.0)
    assert canvas_to_machine((180.0, 180.0), altered["machine"]) == (41.0, 80.0)
    assert canvas_bounds_to_machine((20.0, 30.0, 160.0, 150.0), altered["machine"]) == (71.0, 100.0, 191.0, 240.0)

    geometry, optimized = build(flower_spec, config)
    validation = SafetyValidator(altered, config["safety"]).validate(flower_spec, geometry, optimized)
    program = GCodeGenerator(altered, config["safety"]).generate(flower_spec, optimized, "transformed")
    gcode_validation = validate_gcode(program.content, altered, config["safety"])
    assert validation.valid, validation.issues
    assert gcode_validation.valid, gcode_validation.issues
