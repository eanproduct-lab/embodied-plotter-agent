from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.config import PROJECT_ROOT


class RunStore:
    def __init__(self, root: str | Path | None = None) -> None:
        configured = Path(root or os.getenv("PLOTTER_DATA_DIR", PROJECT_ROOT / "data"))
        if not configured.is_absolute():
            configured = PROJECT_ROOT / configured
        self.root = configured
        self.runs = self.root / "runs"
        self.runs.mkdir(parents=True, exist_ok=True)

    def run_dir(self, job_id: str) -> Path:
        if not job_id or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in job_id):
            raise ValueError("invalid job id")
        path = self.runs / job_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def save_json(self, job_id: str, name: str, payload: Any) -> Path:
        path = self.run_dir(job_id) / name
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, path)
        return path

    def save_text(self, job_id: str, name: str, content: str) -> Path:
        path = self.run_dir(job_id) / name
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(content, encoding="utf-8")
        os.replace(temporary, path)
        return path

    def save_bytes(self, job_id: str, name: str, content: bytes) -> Path:
        path = self.run_dir(job_id) / name
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_bytes(content)
        os.replace(temporary, path)
        return path

