from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import openai

from app.agent import DrawingPlanner, ObservationInterpretation
from app.agent.cached import MECHANICAL_FLOWER_PROMPT, cached_spec
from app.drawing_schema.models import DrawingSpec


class FakeResponses:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        parsed = (
            ObservationInterpretation(
                summary="Structured observations are consistent with completion.",
                warnings=["Estimate only."],
                recommended_action="accept_report",
            )
            if kwargs["text_format"] is ObservationInterpretation
            else cached_spec(MECHANICAL_FLOWER_PROMPT)
        )
        return SimpleNamespace(output_parsed=parsed, model="gpt-5.6-sol-2026-06-01", id=f"resp-{len(self.calls)}")


def test_live_gpt_uses_responses_structured_output_and_records_exact_model(monkeypatch) -> None:
    fake = FakeResponses()
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setenv("OPENAI_REASONING_EFFORT", "low")
    monkeypatch.setattr(openai, "OpenAI", lambda: SimpleNamespace(responses=fake))
    planner = DrawingPlanner("gpt-5.6")
    planned = planner.plan(MECHANICAL_FLOWER_PROMPT)
    repaired = planner.repair(
        MECHANICAL_FLOWER_PROMPT,
        planned.spec,
        [{"code": "CANVAS_BOUNDS", "severity": "error", "message": "outside"}],
        planned.response_id,
    )
    interpreted = planner.interpret_observations(
        {"drawing_length_mm": 100},
        {"planned_path_coverage": 0.98, "out_of_bounds_detected": False, "possible_missing_segments": 0},
    )
    assert planned.model_used == "gpt-5.6-sol-2026-06-01"
    assert repaired.purpose == "repair" and repaired.source_response_id == "resp-1"
    assert interpreted.interpretation.recommended_action == "accept_report"
    assert [call["text_format"] for call in fake.calls] == [DrawingSpec, DrawingSpec, ObservationInterpretation]
    assert all(call["store"] is False for call in fake.calls)
    assert all(call["reasoning"] == {"effort": "low"} for call in fake.calls)


def test_cached_outputs_are_explicitly_labeled() -> None:
    planner = DrawingPlanner()
    result = planner.plan(MECHANICAL_FLOWER_PROMPT, force_cached=True)
    observations = planner.interpret_observations({}, None, force_cached=True)
    assert result.cached and "CACHED" in result.cache_label
    assert observations.cached and "CACHED" in observations.cache_label


def test_codex_cli_backend_uses_chatgpt_auth_and_disables_agent_tools(monkeypatch) -> None:
    calls: list[dict] = []

    def fake_run(command, **kwargs):
        calls.append({"command": command, **kwargs})
        output_path = Path(command[command.index("--output-last-message") + 1])
        output_path.write_text(json.dumps(cached_spec(MECHANICAL_FLOWER_PROMPT).model_dump(mode="json")))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setenv("OPENAI_PLANNER_BACKEND", "codex_cli")
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-reach-codex")
    monkeypatch.setenv("CODEX_API_KEY", "must-not-reach-codex")
    monkeypatch.setattr("app.agent.planner.subprocess.run", fake_run)

    result = DrawingPlanner("gpt-5.6-sol").plan(MECHANICAL_FLOWER_PROMPT)

    assert not result.cached
    assert result.model_used == "codex-cli:gpt-5.6-sol"
    call = calls[0]
    assert call["env"].get("OPENAI_API_KEY") is None
    assert call["env"].get("CODEX_API_KEY") is None
    assert "shell_tool" in call["command"]
    assert "multi_agent" in call["command"]
    assert call["command"][-1] == "-"
    assert "Never emit" in call["input"] or "Do not emit" in call["input"]


def test_codex_schema_normalizes_pydantic_tuple_and_union_keywords() -> None:
    schema = DrawingPlanner._strict_schema(DrawingSpec)
    serialized = json.dumps(schema)
    assert '"prefixItems"' not in serialized
    assert '"oneOf"' not in serialized
    assert '"discriminator"' not in serialized
    assert '"const"' not in serialized
    assert '"default"' not in serialized
    point_schema = schema["$defs"]["Composition"]["properties"]["origin"]
    assert point_schema["items"] == {"type": "number"}
    assert point_schema["minItems"] == point_schema["maxItems"] == 2
