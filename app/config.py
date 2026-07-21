from __future__ import annotations

import os
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_yaml_config(name: str, config_dir: str | Path | None = None) -> dict[str, Any]:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    directory = Path(config_dir or os.getenv("PLOTTER_CONFIG_DIR", PROJECT_ROOT / "config"))
    if not directory.is_absolute():
        directory = PROJECT_ROOT / directory
    path = directory / name
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Configuration {path} must contain a mapping")
    return data


def load_all_config(config_dir: str | Path | None = None) -> dict[str, Any]:
    return {
        "plotter": load_yaml_config("plotter.yaml", config_dir),
        "safety": load_yaml_config("safety.yaml", config_dir),
        "camera": load_yaml_config("camera.yaml", config_dir),
        "moonraker": load_yaml_config("moonraker.yaml", config_dir),
    }

