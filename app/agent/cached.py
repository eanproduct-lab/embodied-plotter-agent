from __future__ import annotations

from app.drawing_schema.models import DrawingSpec


MECHANICAL_FLOWER_PROMPT = (
    "Draw a radial mechanical flower made from twelve repeated curved blades, "
    "a central spiral, and a rectangular signature area, fitting inside a 180 by 180 millimeter canvas."
)

CHLADNI_PROMPT = (
    "Draw an idealized Chladni acoustic standing-wave field in mode 12 by 5, "
    "with crisp symmetric nodal curves and a square plate boundary, fitting inside a 180 by 180 millimeter canvas."
)

RESONANCE_RIBBON_PROMPT = (
    "Draw an elegant harmonic sound-wave ribbon made from twenty-one interlaced continuous curves "
    "that converge toward two quiet endpoints and bloom into a layered interference field at the center, "
    "fitting inside a 180 by 180 millimeter canvas."
)

SAMPLE_PROMPTS = [
    RESONANCE_RIBBON_PROMPT,
    CHLADNI_PROMPT,
    MECHANICAL_FLOWER_PROMPT,
    "Draw three concentric orbital rings around a six-sided hub, with four short alignment ticks, inside a 180 by 180 millimeter canvas.",
    "Draw a calibration field of seven parallel sine waves with alternating phase, framed by a rectangle, inside a 180 by 180 millimeter canvas.",
]


def cached_spec(prompt: str) -> DrawingSpec:
    lower = prompt.lower()
    if any(phrase in lower for phrase in ("sound-wave ribbon", "wave ribbon", "spectral ribbon", "harmonic ribbon", "interlaced continuous curves", "audio waveform")):
        return DrawingSpec.model_validate(
            {
                "title": "Harmonic Convergence - spectral ribbon no. 1",
                "canvas": {"width_mm": 180, "height_mm": 180, "margin_mm": 10},
                "composition": {"origin": [90, 90], "rotation_deg": 0, "scale": 1},
                "objects": [
                    {
                        "id": "harmonic_field",
                        "type": "parametric_curve",
                        "library_id": "resonance_ribbon",
                        "center": [90, 90],
                        "scale_x_mm": 76,
                        "scale_y_mm": 58,
                        "turns": 5.4,
                        "lobes": 21,
                        "rotation_deg": 0,
                    },
                    {"id": "left_resonator", "type": "circle", "center": [14, 90], "radius_mm": 1.4},
                    {"id": "right_resonator", "type": "circle", "center": [166, 90], "radius_mm": 1.4},
                ],
                "style": {"detail_level": 0.82, "line_spacing_mm": 2.8, "preferred_feed_mm_min": 1800},
            }
        )
    if "chladni" in lower or "standing-wave" in lower or "standing wave" in lower or "acoustic" in lower:
        return DrawingSpec.model_validate(
            {
                "title": "Chladni acoustic resonance - mode (12,5)",
                "canvas": {"width_mm": 180, "height_mm": 180, "margin_mm": 10},
                "composition": {"origin": [90, 90], "rotation_deg": 0, "scale": 1},
                "objects": [
                    {
                        "id": "nodal_field",
                        "type": "parametric_curve",
                        "library_id": "chladni",
                        "center": [90, 90],
                        "scale_x_mm": 70,
                        "scale_y_mm": 70,
                        "turns": 5,
                        "lobes": 12,
                        "rotation_deg": 0,
                    },
                    {"id": "plate_boundary", "type": "rectangle", "x_mm": 14, "y_mm": 14, "width_mm": 152, "height_mm": 152, "rotation_deg": 0},
                    {"id": "driver", "type": "circle", "center": [90, 90], "radius_mm": 4.5},
                ],
                "style": {"detail_level": 0.72, "line_spacing_mm": 2.5, "preferred_feed_mm_min": 1800},
            }
        )
    if "sine" in lower or "wave" in lower or "calibration" in lower:
        return DrawingSpec.model_validate(
            {
                "title": "Sine-wave calibration field",
                "canvas": {"width_mm": 180, "height_mm": 180, "margin_mm": 10},
                "composition": {"origin": [90, 90], "rotation_deg": 0, "scale": 1},
                "objects": [
                    {
                        "id": "wave_field",
                        "type": "linear_repetition",
                        "count": 7,
                        "offset_mm": [0, 18],
                        "prototype": {
                            "id": "wave",
                            "type": "sine_wave",
                            "start": [20, 35],
                            "end": [160, 35],
                            "amplitude_mm": 6,
                            "wavelength_mm": 28,
                            "phase_deg": 0,
                        },
                    },
                    {"id": "frame", "type": "rectangle", "x_mm": 12, "y_mm": 12, "width_mm": 156, "height_mm": 156, "rotation_deg": 0},
                ],
                "style": {"detail_level": 0.55, "line_spacing_mm": 3, "preferred_feed_mm_min": 1800},
            }
        )
    if "orbital" in lower or "ring" in lower or "hub" in lower:
        return DrawingSpec.model_validate(
            {
                "title": "Orbital alignment hub",
                "canvas": {"width_mm": 180, "height_mm": 180, "margin_mm": 10},
                "composition": {"origin": [90, 90], "rotation_deg": 0, "scale": 1},
                "objects": [
                    {"id": "ring_1", "type": "circle", "center": [90, 90], "radius_mm": 24},
                    {"id": "ring_2", "type": "circle", "center": [90, 90], "radius_mm": 45},
                    {"id": "ring_3", "type": "circle", "center": [90, 90], "radius_mm": 68},
                    {"id": "hub", "type": "regular_polygon", "center": [90, 90], "radius_mm": 14, "sides": 6, "rotation_deg": 30},
                    {
                        "id": "ticks",
                        "type": "radial_repetition",
                        "center": [90, 90],
                        "count": 4,
                        "start_angle_deg": 0,
                        "prototype": {"id": "tick", "type": "line", "start": [90, 20], "end": [90, 12]},
                    },
                ],
                "style": {"detail_level": 0.5, "line_spacing_mm": 3, "preferred_feed_mm_min": 1800},
            }
        )
    return DrawingSpec.model_validate(
        {
            "title": "Mechanical flower",
            "canvas": {"width_mm": 180, "height_mm": 180, "margin_mm": 10},
            "composition": {"origin": [90, 90], "rotation_deg": 0, "scale": 1},
            "objects": [
                {
                    "id": "blades",
                    "type": "radial_repetition",
                    "center": [90, 90],
                    "count": 12,
                    "start_angle_deg": 0,
                    "prototype": {
                        "id": "blade",
                        "type": "parametric_curve",
                        "library_id": "mechanical_blade",
                        "center": [90, 90],
                        "scale_x_mm": 11,
                        "scale_y_mm": 62,
                        "turns": 1,
                        "lobes": 5,
                        "rotation_deg": 0,
                    },
                },
                {
                    "id": "center_spiral",
                    "type": "spiral",
                    "center": [90, 90],
                    "start_radius_mm": 2,
                    "end_radius_mm": 24,
                    "turns": 5,
                    "rotation_deg": 0,
                },
                {"id": "signature", "type": "rectangle", "x_mm": 112, "y_mm": 151, "width_mm": 48, "height_mm": 14, "rotation_deg": 0},
            ],
            "style": {"detail_level": 0.6, "line_spacing_mm": 3, "preferred_feed_mm_min": 1800},
        }
    )
