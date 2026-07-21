from __future__ import annotations

from typing import Annotated, Literal, TypeAlias, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator


Point: TypeAlias = tuple[float, float]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Canvas(StrictModel):
    width_mm: float = Field(gt=1, le=500)
    height_mm: float = Field(gt=1, le=500)
    margin_mm: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def margin_fits(self) -> "Canvas":
        if self.margin_mm * 2 >= min(self.width_mm, self.height_mm):
            raise ValueError("canvas margin leaves no drawable area")
        return self


class Composition(StrictModel):
    origin: Point
    rotation_deg: float = Field(default=0, ge=-3600, le=3600)
    scale: float = Field(default=1, gt=0, le=10)


class Style(StrictModel):
    detail_level: float = Field(default=0.6, ge=0, le=1)
    line_spacing_mm: float = Field(default=3, gt=0, le=100)
    preferred_feed_mm_min: float = Field(default=1800, gt=0, le=100000)


class ObjectBase(StrictModel):
    id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")


class Line(ObjectBase):
    type: Literal["line"]
    start: Point
    end: Point


class Polyline(ObjectBase):
    type: Literal["polyline"]
    points: list[Point] = Field(min_length=2, max_length=5000)
    closed: bool = False


class Rectangle(ObjectBase):
    type: Literal["rectangle"]
    x_mm: float
    y_mm: float
    width_mm: float = Field(gt=0, le=500)
    height_mm: float = Field(gt=0, le=500)
    rotation_deg: float = Field(default=0, ge=-3600, le=3600)


class Circle(ObjectBase):
    type: Literal["circle"]
    center: Point
    radius_mm: float = Field(gt=0, le=250)


class Arc(ObjectBase):
    type: Literal["arc"]
    center: Point
    radius_mm: float = Field(gt=0, le=250)
    start_angle_deg: float = Field(ge=-3600, le=3600)
    end_angle_deg: float = Field(ge=-3600, le=3600)
    clockwise: bool = False


class Ellipse(ObjectBase):
    type: Literal["ellipse"]
    center: Point
    radius_x_mm: float = Field(gt=0, le=250)
    radius_y_mm: float = Field(gt=0, le=250)
    rotation_deg: float = Field(default=0, ge=-3600, le=3600)


class Polygon(ObjectBase):
    type: Literal["polygon"]
    points: list[Point] = Field(min_length=3, max_length=1000)


class RegularPolygon(ObjectBase):
    type: Literal["regular_polygon"]
    center: Point
    radius_mm: float = Field(gt=0, le=250)
    sides: int = Field(ge=3, le=100)
    rotation_deg: float = Field(default=0, ge=-3600, le=3600)


class Spiral(ObjectBase):
    type: Literal["spiral"]
    center: Point
    start_radius_mm: float = Field(ge=0, le=250)
    end_radius_mm: float = Field(gt=0, le=250)
    turns: float = Field(gt=0, le=100)
    rotation_deg: float = Field(default=0, ge=-3600, le=3600)


class SineWave(ObjectBase):
    type: Literal["sine_wave"]
    start: Point
    end: Point
    amplitude_mm: float = Field(gt=0, le=100)
    wavelength_mm: float = Field(gt=0.1, le=500)
    phase_deg: float = Field(default=0, ge=-3600, le=3600)


class ParametricCurve(ObjectBase):
    type: Literal["parametric_curve"]
    library_id: Literal["mechanical_blade", "lissajous", "hypotrochoid", "chladni", "resonance_ribbon"]
    center: Point
    scale_x_mm: float = Field(gt=0, le=250)
    scale_y_mm: float = Field(gt=0, le=250)
    turns: float = Field(default=1, gt=0, le=100)
    lobes: int = Field(default=5, ge=2, le=50)
    rotation_deg: float = Field(default=0, ge=-3600, le=3600)

    @model_validator(mode="after")
    def validate_library_parameters(self) -> "ParametricCurve":
        if self.library_id == "chladni":
            second_mode = round(self.turns)
            if abs(self.turns - second_mode) > 1e-9:
                raise ValueError("chladni turns must be an integer mode number")
            if second_mode == self.lobes:
                raise ValueError("chladni mode numbers must differ")
        if self.library_id == "resonance_ribbon":
            if self.lobes < 9:
                raise ValueError("resonance_ribbon requires at least 9 flow lines")
            if not 2 <= self.turns <= 12:
                raise ValueError("resonance_ribbon complexity must be between 2 and 12")
        return self


PrimitiveObject = Annotated[
    Union[
        Line,
        Polyline,
        Rectangle,
        Circle,
        Arc,
        Ellipse,
        Polygon,
        RegularPolygon,
        Spiral,
        SineWave,
        ParametricCurve,
    ],
    Field(discriminator="type"),
]


class RadialRepetition(ObjectBase):
    type: Literal["radial_repetition"]
    center: Point
    count: int = Field(ge=2, le=100)
    start_angle_deg: float = Field(default=0, ge=-3600, le=3600)
    prototype: PrimitiveObject


class LinearRepetition(ObjectBase):
    type: Literal["linear_repetition"]
    count: int = Field(ge=2, le=100)
    offset_mm: Point
    prototype: PrimitiveObject


DrawingObject = Annotated[
    Union[
        Line,
        Polyline,
        Rectangle,
        Circle,
        Arc,
        Ellipse,
        Polygon,
        RegularPolygon,
        Spiral,
        SineWave,
        ParametricCurve,
        RadialRepetition,
        LinearRepetition,
    ],
    Field(discriminator="type"),
]


class DrawingSpec(StrictModel):
    title: str = Field(min_length=1, max_length=160)
    canvas: Canvas
    composition: Composition
    objects: list[DrawingObject] = Field(min_length=1, max_length=200)
    style: Style

    @model_validator(mode="after")
    def unique_ids(self) -> "DrawingSpec":
        ids = [obj.id for obj in self.objects]
        if len(ids) != len(set(ids)):
            raise ValueError("object ids must be unique")
        return self
