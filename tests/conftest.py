from __future__ import annotations

from copy import deepcopy

import pytest

from app.agent.cached import MECHANICAL_FLOWER_PROMPT, cached_spec
from app.config import load_all_config
from app.geometry import GeometryEngine
from app.path_planner import optimize_paths
from app.reports import RunStore
from app.service import PlotterService


@pytest.fixture(autouse=True)
def no_live_api(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("PHYSICAL_EXECUTION_ENABLED", raising=False)


@pytest.fixture
def config() -> dict:
    return deepcopy(load_all_config())


@pytest.fixture
def service(config: dict, tmp_path) -> PlotterService:
    return PlotterService(config=config, store=RunStore(tmp_path))


@pytest.fixture
def flower_spec():
    return cached_spec(MECHANICAL_FLOWER_PROMPT)


@pytest.fixture
def flower_geometry(flower_spec):
    return GeometryEngine(1.0).generate(flower_spec)


@pytest.fixture
def flower_optimized(flower_geometry):
    return optimize_paths(flower_geometry.paths, (0.0, 0.0), 0.05, True)
