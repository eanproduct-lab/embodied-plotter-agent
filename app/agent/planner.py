from __future__ import annotations

import os
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict

from app.agent.cached import cached_spec
from app.drawing_schema.models import DrawingSpec


PLANNER_INSTRUCTIONS = """You translate a drawing request into the supplied strict DrawingSpec only.
Use only the schema's deterministic primitives. Do not emit Python, shell commands, SVG, scripts, or G-code.
Keep every point inside the canvas margin. Prefer simple geometry and a conservative feed at or below 1800 mm/min.
Use radial_repetition or linear_repetition instead of duplicating repeated objects. Do not discuss motor control.
The downstream deterministic validator is authoritative and cannot be bypassed."""


class PlanResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    spec: DrawingSpec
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

