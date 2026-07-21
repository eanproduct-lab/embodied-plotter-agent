from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.drawing_schema.models import DrawingSpec
from app.geometry import GeometryEngine
from app.path_planner import optimize_paths


def spec_for(obj: dict) -> DrawingSpec:
    return DrawingSpec.model_validate(
        {
            "title": "Primitive test",
            "canvas": {"width_mm": 180, "height_mm": 180, "margin_mm": 5},
            "composition": {"origin": [90, 90], "rotation_deg": 0, "scale": 1},
            "objects": [obj],
            "style": {"detail_level": 0.5, "line_spacing_mm": 3, "preferred_feed_mm_min": 1200},
        }
    )


PRIMITIVES = [
    {"id": "line", "type": "line", "start": [20, 20], "end": [40, 40]},
    {"id": "poly", "type": "polyline", "points": [[20, 20], [30, 35], [40, 20]], "closed": True},
    {"id": "rect", "type": "rectangle", "x_mm": 30, "y_mm": 30, "width_mm": 40, "height_mm": 25, "rotation_deg": 10},
    {"id": "circle", "type": "circle", "center": [90, 90], "radius_mm": 20},
    {"id": "arc", "type": "arc", "center": [90, 90], "radius_mm": 20, "start_angle_deg": 0, "end_angle_deg": 180, "clockwise": False},
    {"id": "ellipse", "type": "ellipse", "center": [90, 90], "radius_x_mm": 30, "radius_y_mm": 15, "rotation_deg": 15},
    {"id": "polygon", "type": "polygon", "points": [[40, 40], [80, 35], [70, 75]]},
    {"id": "regular", "type": "regular_polygon", "center": [90, 90], "radius_mm": 25, "sides": 7, "rotation_deg": 5},
    {"id": "spiral", "type": "spiral", "center": [90, 90], "start_radius_mm": 2, "end_radius_mm": 25, "turns": 3, "rotation_deg": 0},
    {"id": "sine", "type": "sine_wave", "start": [20, 90], "end": [160, 90], "amplitude_mm": 8, "wavelength_mm": 30, "phase_deg": 0},
    {"id": "blade", "type": "parametric_curve", "library_id": "mechanical_blade", "center": [90, 90], "scale_x_mm": 10, "scale_y_mm": 35, "turns": 1, "lobes": 5, "rotation_deg": 0},
    {"id": "lissajous", "type": "parametric_curve", "library_id": "lissajous", "center": [90, 90], "scale_x_mm": 25, "scale_y_mm": 20, "turns": 1, "lobes": 5, "rotation_deg": 0},
    {"id": "hypo", "type": "parametric_curve", "library_id": "hypotrochoid", "center": [90, 90], "scale_x_mm": 25, "scale_y_mm": 25, "turns": 1, "lobes": 5, "rotation_deg": 0},
    {"id": "chladni", "type": "parametric_curve", "library_id": "chladni", "center": [90, 90], "scale_x_mm": 60, "scale_y_mm": 60, "turns": 3, "lobes": 5, "rotation_deg": 0},
    {"id": "ribbon", "type": "parametric_curve", "library_id": "resonance_ribbon", "center": [90, 90], "scale_x_mm": 70, "scale_y_mm": 50, "turns": 5.4, "lobes": 21, "rotation_deg": 0},
    {"id": "radial", "type": "radial_repetition", "center": [90, 90], "count": 6, "start_angle_deg": 0, "prototype": {"id": "tick", "type": "line", "start": [90, 35], "end": [90, 50]}},
    {"id": "linear", "type": "linear_repetition", "count": 4, "offset_mm": [0, 20], "prototype": {"id": "row", "type": "line", "start": [30, 40], "end": [70, 40]}},
]


@pytest.mark.parametrize("primitive", PRIMITIVES, ids=[item["id"] for item in PRIMITIVES])
def test_every_supported_primitive_is_deterministic(primitive: dict) -> None:
    spec = spec_for(primitive)
    first = GeometryEngine(0.8).generate(spec)
    second = GeometryEngine(0.8).generate(spec)
    assert first == second
    assert first.paths
    assert first.segment_count > 0
    assert first.path_length_mm > 0


def test_schema_rejects_unknown_fields_and_duplicate_ids() -> None:
    payload = spec_for(PRIMITIVES[0]).model_dump(mode="json")
    payload["shell"] = "rm -rf /"
    with pytest.raises(ValidationError):
        DrawingSpec.model_validate(payload)
    payload.pop("shell")
    payload["objects"].append(dict(payload["objects"][0]))
    with pytest.raises(ValidationError, match="unique"):
        DrawingSpec.model_validate(payload)


def test_chladni_rejects_degenerate_or_fractional_modes() -> None:
    primitive = dict(PRIMITIVES[13])
    primitive["turns"] = 5
    with pytest.raises(ValidationError, match="mode numbers must differ"):
        spec_for(primitive)
    primitive["turns"] = 2.5
    with pytest.raises(ValidationError, match="integer mode"):
        spec_for(primitive)


def test_resonance_ribbon_emits_ordered_bounded_flow_lines() -> None:
    primitive = dict(PRIMITIVES[14])
    geometry = GeometryEngine(0.8).generate(spec_for(primitive))
    assert len(geometry.paths) == 21
    assert [path.source_id for path in geometry.paths] == [f"ribbon_{index:02d}" for index in range(21)]
    assert geometry.bounds[0] >= 20
    assert geometry.bounds[2] <= 160
    assert geometry.bounds[1] >= 5
    assert geometry.bounds[3] <= 175


def test_path_optimization_is_byte_for_byte_deterministic(flower_geometry) -> None:
    first = optimize_paths(flower_geometry.paths, (0, 0), 0.05, True)
    second = optimize_paths(flower_geometry.paths, (0, 0), 0.05, True)
    assert first == second
