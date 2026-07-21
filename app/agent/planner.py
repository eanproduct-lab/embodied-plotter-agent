from __future__ import annotations

import os
import json
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.agent.cached import cached_spec
from app.drawing_schema.models import DrawingSpec


PLANNER_INSTRUCTIONS = """You translate a drawing request into the supplied strict DrawingSpec only.
Use only the schema's deterministic primitives. Do not emit Python, shell commands, SVG, scripts, or G-code.
Keep every point inside the canvas margin. Prefer simple geometry and a conservative feed at or below 1800 mm/min.
Use radial_repetition or linear_repetition instead of duplicating repeated objects. Do not discuss motor control.
For elegant audio-flow requests, prefer the restricted resonance_ribbon library; lobes is its flow-line count and turns is its spectral complexity.
The downstream deterministic validator is authoritative and cannot be bypassed."""

REPAIR_INSTRUCTIONS = """Propose one corrected DrawingSpec from a rejected DrawingSpec and deterministic issues.
Return only the supplied strict DrawingSpec. Preserve the user's intent where safe. Fix every listed error.
Never emit code, shell commands, SVG, G-code, or instructions to bypass validation."""

OBSERVATION_INSTRUCTIONS = """Interpret only the supplied aggregated execution observations and plan summary.
Values from computer vision are estimates, not metrology-grade measurements. Do not infer facts absent from the data.
Return the supplied strict ObservationInterpretation. Never emit motor commands, G-code, shell commands, or safety overrides."""


class PlanResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    spec: DrawingSpec
    cached: bool
    cache_label: str | None
    model_requested: str
    model_used: str
    response_id: str | None
    generated_at: str
    purpose: Literal["initial", "repair"] = "initial"
    source_response_id: str | None = None


class ObservationInterpretation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str
    warnings: list[str]
    recommended_action: Literal["accept_report", "inspect_result", "investigate_safety_event"]


class ObservationInterpretationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    interpretation: ObservationInterpretation
    cached: bool
    cache_label: str | None
    model_requested: str
    model_used: str
    response_id: str | None
    generated_at: str


class DrawingPlanner:
    def __init__(self, model: str | None = None) -> None:
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-5.6-sol")

    def plan(self, prompt: str, force_cached: bool | None = None) -> PlanResult:
        prompt = prompt.strip()
        if not prompt:
            raise ValueError("drawing prompt must not be empty")
        use_cached = force_cached is True or not os.getenv("OPENAI_API_KEY")
        timestamp = datetime.now(timezone.utc).isoformat()
        if use_cached:
            return PlanResult(
                spec=cached_spec(prompt),
                cached=True,
                cache_label="CACHED DEMO OUTPUT — no live OpenAI API request was made",
                model_requested=self.model,
                model_used="cached:gpt-5.6-sol-demo-fixture",
                response_id=None,
                generated_at=timestamp,
            )
        from openai import OpenAI

        client = OpenAI()
        response = client.responses.parse(
            model=self.model,
            reasoning={"effort": os.getenv("OPENAI_REASONING_EFFORT", "low")},
            instructions=PLANNER_INSTRUCTIONS,
            input=prompt,
            text_format=DrawingSpec,
            store=False,
        )
        if response.output_parsed is None:
            raise RuntimeError("GPT-5.6 returned no parsed DrawingSpec")
        return PlanResult(
            spec=response.output_parsed,
            cached=False,
            cache_label=None,
            model_requested=self.model,
            model_used=response.model,
            response_id=response.id,
            generated_at=timestamp,
        )

    def repair(
        self,
        prompt: str,
        rejected_spec: DrawingSpec,
        issues: list[dict],
        source_response_id: str | None,
        force_cached: bool | None = None,
    ) -> PlanResult:
        timestamp = datetime.now(timezone.utc).isoformat()
        use_cached = force_cached is True or not os.getenv("OPENAI_API_KEY")
        if use_cached:
            return PlanResult(
                spec=cached_spec(prompt),
                cached=True,
                cache_label="CACHED REPAIR OUTPUT - no live OpenAI API request was made",
                model_requested=self.model,
                model_used="cached:gpt-5.6-sol-repair-fixture",
                response_id=None,
                generated_at=timestamp,
                purpose="repair",
                source_response_id=source_response_id,
            )
        from openai import OpenAI

        payload = {
            "request": prompt,
            "rejected_spec": rejected_spec.model_dump(mode="json"),
            "deterministic_validation_issues": issues,
        }
        response = OpenAI().responses.parse(
            model=self.model,
            reasoning={"effort": os.getenv("OPENAI_REASONING_EFFORT", "low")},
            instructions=REPAIR_INSTRUCTIONS,
            input=json.dumps(payload, separators=(",", ":")),
            text_format=DrawingSpec,
            store=False,
        )
        if response.output_parsed is None:
            raise RuntimeError("GPT-5.6 returned no parsed repaired DrawingSpec")
        return PlanResult(
            spec=response.output_parsed,
            cached=False,
            cache_label=None,
            model_requested=self.model,
            model_used=response.model,
            response_id=response.id,
            generated_at=timestamp,
            purpose="repair",
            source_response_id=source_response_id,
        )

    def interpret_observations(
        self,
        planned: dict,
        observations: dict | None,
        force_cached: bool | None = None,
    ) -> ObservationInterpretationResult:
        timestamp = datetime.now(timezone.utc).isoformat()
        coverage = float((observations or {}).get("planned_path_coverage", 0.0))
        out_of_bounds = bool((observations or {}).get("out_of_bounds_detected", False))
        missing = int((observations or {}).get("possible_missing_segments", 0))
        if out_of_bounds:
            action = "investigate_safety_event"
            summary = "The estimated observations indicate an out-of-bounds safety event."
            warnings = ["Do not treat the result as accepted until the safety event is investigated."]
        elif coverage < 0.9 or missing:
            action = "inspect_result"
            summary = "The estimated observations suggest the physical or simulated result should be inspected."
            warnings = ["Coverage or possible missing-line estimates are below the automatic acceptance threshold."]
        else:
            action = "accept_report"
            summary = "The aggregated estimates are consistent with a substantially completed planned drawing."
            warnings = ["Computer-vision values remain estimates and are not metrology-grade."]
        use_cached = force_cached is True or not os.getenv("OPENAI_API_KEY")
        if use_cached:
            return ObservationInterpretationResult(
                interpretation=ObservationInterpretation(summary=summary, warnings=warnings, recommended_action=action),
                cached=True,
                cache_label="CACHED OBSERVATION INTERPRETATION - no live OpenAI API request was made",
                model_requested=self.model,
                model_used="cached:gpt-5.6-sol-observation-fixture",
                response_id=None,
                generated_at=timestamp,
            )
        from openai import OpenAI

        response = OpenAI().responses.parse(
            model=self.model,
            reasoning={"effort": os.getenv("OPENAI_REASONING_EFFORT", "low")},
            instructions=OBSERVATION_INSTRUCTIONS,
            input=json.dumps({"planned": planned, "aggregated_observations": observations}, separators=(",", ":")),
            text_format=ObservationInterpretation,
            store=False,
        )
        if response.output_parsed is None:
            raise RuntimeError("GPT-5.6 returned no parsed observation interpretation")
        return ObservationInterpretationResult(
            interpretation=response.output_parsed,
            cached=False,
            cache_label=None,
            model_requested=self.model,
            model_used=response.model,
            response_id=response.id,
            generated_at=timestamp,
        )
