from __future__ import annotations

import argparse
import asyncio
import json
import os
import tempfile
from pathlib import Path

from app.agent.cached import MECHANICAL_FLOWER_PROMPT
from app.config import load_all_config
from app.reports import RunStore
from app.service import PlotterService


async def run_self_test(output_dir: str | None = None) -> dict:
    config = load_all_config()
    config["moonraker"]["simulated"] = True
    owned_temp = None
    if output_dir is None:
        owned_temp = tempfile.TemporaryDirectory(prefix="embodied-plotter-demo-")
        output_dir = owned_temp.name
    service = PlotterService(config=config, store=RunStore(Path(output_dir)))
    try:
        job = service.create_job(MECHANICAL_FLOWER_PROMPT, force_cached=True)
        assert job.validation.valid, job.validation.model_dump()
        assert job.gcode_validation and job.gcode_validation.valid, job.gcode_validation
        service.approve(job.id, f"APPROVE {job.id}")
        await service.execute(job.id, f"EXECUTE {job.id}", physical=False)
        assert job.status == "completed"
        assert job.report is not None
        assert job.vision and job.vision.metrics.canvas_detected
        assert job.vision.metrics.planned_path_coverage > 0.85
        result = {
            "status": "pass",
            "job_id": job.id,
            "planner": job.plan.model_used,
            "cached": job.plan.cached,
            "paths": len(job.optimized.paths),
            "segments": job.optimized.segment_count,
            "drawing_length_mm": round(job.optimized.drawing_length_mm, 3),
            "gcode_sha256": job.gcode.sha256 if job.gcode else None,
            "vision": job.vision.metrics.model_dump(mode="json"),
            "report_directory": str(service.store.run_dir(job.id)),
        }
        print(json.dumps(result, indent=2))
        return result
    finally:
        await service.close()
        if owned_temp is not None:
            owned_temp.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser(description="Embodied Plotter Agent deterministic demo")
    parser.add_argument("--self-test", action="store_true", help="run the full demo without starting a web server")
    parser.add_argument("--output-dir", help="keep generated demo artifacts in this directory")
    args = parser.parse_args()
    if args.self_test:
        asyncio.run(run_self_test(args.output_dir))
    else:
        from app.main import main as server_main

        server_main()


if __name__ == "__main__":
    main()

