from __future__ import annotations

import asyncio
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import numpy as np

from app.agent import DrawingPlanner, PlanResult
from app.agent.cached import SAMPLE_PROMPTS
from app.config import load_all_config
from app.drawing_schema.models import DrawingSpec
from app.execution import ExecutionSupervisor, SupervisorDecision
from app.gcode import GCodeGenerator, GCodeProgram, GCodeValidationReport, validate_gcode
from app.geometry import GeometryEngine, GeometryResult
from app.moonraker import MoonrakerClient, MoonrakerError, SimulatedMoonraker
from app.path_planner import OptimizedPaths, optimize_paths
from app.reports import ExecutionReport, ReportGenerator, RunStore
from app.safety import SafetyValidator, ValidationReport
from app.simulator import SimulationResult, build_simulation, render_svg
from app.vision import FrameSource, HTTPSnapshotSource, OpenCVFrameSource, SyntheticCamera, VisionMetrics, VisionPipeline, VisionResult
from app.vision.pipeline import encode_jpeg


@dataclass
class JobRecord:
    id: str
    prompt: str
    created_at: str
    plan: PlanResult
    geometry: GeometryResult
    optimized: OptimizedPaths
    validation: ValidationReport
    gcode: GCodeProgram | None
    gcode_validation: GCodeValidationReport | None
    simulation: SimulationResult
    svg: str
    status: str
    approved_at: str | None = None
    started_at: str | None = None
    vision: VisionResult | None = None
    decisions: list[SupervisorDecision] = field(default_factory=list)
    report: ExecutionReport | None = None
    camera_jpeg: bytes | None = None
    overlay_jpeg: bytes | None = None
    physical_background: Any | None = field(default=None, repr=False)
    mode: str = "simulation"

    def public(self, include_gcode: bool = True) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.id,
            "prompt": self.prompt,
            "created_at": self.created_at,
            "status": self.status,
            "mode": self.mode,
            "approval_phrase": f"APPROVE {self.id}",
            "execution_phrase": f"EXECUTE {self.id}",
            "planner": self.plan.model_dump(exclude={"spec"}),
            "spec": self.plan.spec.model_dump(mode="json"),
            "validation": self.validation.model_dump(),
            "gcode_validation": self.gcode_validation.model_dump() if self.gcode_validation else None,
            "gcode": {
                "filename": self.gcode.filename,
                "sha256": self.gcode.sha256,
                "line_count": self.gcode.line_count,
                **({"content": self.gcode.content} if include_gcode else {}),
            } if self.gcode else None,
            "svg": self.svg,
            "simulation": self.simulation.model_dump(),
            "vision": self.vision.metrics.model_dump() if self.vision else None,
            "decisions": [decision.model_dump() for decision in self.decisions],
            "report": self.report.model_dump(mode="json") if self.report else None,
        }
        return payload


class PlotterService:
    def __init__(self, config: dict[str, Any] | None = None, store: RunStore | None = None) -> None:
        self.config = config or load_all_config()
        self.store = store or RunStore()
        self.planner = DrawingPlanner()
        self.geometry_engine = GeometryEngine(float(self.config["plotter"]["motion"]["segment_resolution_mm"]))
        self.safety = SafetyValidator(self.config["plotter"], self.config["safety"])
        self.gcode_generator = GCodeGenerator(self.config["plotter"], self.config["safety"])
        self.supervisor = ExecutionSupervisor(self.config["safety"])
        self.vision_pipeline = VisionPipeline(self.config["camera"])
        self.synthetic_camera = SyntheticCamera(self.config["camera"])
        self.report_generator = ReportGenerator()
        self.jobs: dict[str, JobRecord] = {}
        if bool(self.config["moonraker"].get("simulated", True)):
            self.moonraker: MoonrakerClient | SimulatedMoonraker = SimulatedMoonraker()
            self.simulation_moonraker = self.moonraker
        else:
            self.moonraker = MoonrakerClient.from_config(self.config["moonraker"])
            self.simulation_moonraker = SimulatedMoonraker()
        self.monitor_tasks: set[asyncio.Task[Any]] = set()
        self._restore_requested_jobs()

    def _restore_requested_jobs(self) -> None:
        requested = os.getenv("PLOTTER_RESTORE_JOB_IDS", "")
        for job_id in (value.strip() for value in requested.split(",")):
            if job_id:
                self.restore_job(job_id)

    def restore_job(self, job_id: str) -> JobRecord:
        run_dir = self.store.run_dir(job_id)
        state_path = run_dir / "job.json"
        spec_path = run_dir / "drawing_spec.json"
        if not state_path.is_file() or not spec_path.is_file():
            raise FileNotFoundError(f"persisted job {job_id} is incomplete")

        state = json.loads(state_path.read_text(encoding="utf-8"))
        if state.get("id") != job_id:
            raise RuntimeError(f"persisted job id mismatch for {job_id}")
        spec = DrawingSpec.model_validate_json(spec_path.read_text(encoding="utf-8"))
        plan = PlanResult.model_validate({**state["planner"], "spec": spec})
        geometry = self.geometry_engine.generate(spec)
        plotter = self.config["plotter"]
        optimized = optimize_paths(
            geometry.paths,
            start_xy=tuple(plotter["park"]["start_xy_mm"]),
            tolerance_mm=float(plotter["motion"]["simplification_tolerance_mm"]),
            allow_reversal=True,
        )
        validation = self.safety.validate(spec, geometry, optimized)
        gcode = self.gcode_generator.generate(spec, optimized, job_id) if validation.valid else None
        gcode_validation = validate_gcode(gcode.content, plotter, self.config["safety"]) if gcode else None
        if not gcode or not gcode_validation or not gcode_validation.valid:
            raise RuntimeError(f"persisted job {job_id} no longer passes deterministic validation")
        saved_gcode = run_dir / gcode.filename
        expected_sha = str((state.get("gcode") or {}).get("sha256", ""))
        if not saved_gcode.is_file() or saved_gcode.read_text(encoding="utf-8") != gcode.content or gcode.sha256 != expected_sha:
            raise RuntimeError(f"persisted G-code integrity check failed for {job_id}")

        saved_status = str(state.get("status", "blocked"))
        retry_approved = {
            value.strip() for value in os.getenv("PLOTTER_RETRY_APPROVED_JOB_IDS", "").split(",") if value.strip()
        }
        terminal_statuses = {"completed", "cancelled", "error", "blocked"}
        if saved_status == "paused" or saved_status in terminal_statuses:
            status = saved_status
        elif job_id in retry_approved:
            status = "approved"
        else:
            status = saved_status if saved_status in {"awaiting_approval", "approved"} else "blocked"
        vision = None
        vision_path = run_dir / "vision.json"
        if vision_path.is_file():
            metrics = VisionMetrics.model_validate_json(vision_path.read_text(encoding="utf-8"))
            blank = np.zeros((1, 1), dtype=np.uint8)
            blank_bgr = np.zeros((1, 1, 3), dtype=np.uint8)
            vision = VisionResult(metrics, blank_bgr, blank_bgr.copy(), blank, blank.copy())
        report = None
        report_path = run_dir / "report.json"
        if report_path.is_file():
            report = ExecutionReport.model_validate_json(report_path.read_text(encoding="utf-8"))
        camera_path = run_dir / "camera.jpg"
        overlay_path = run_dir / "overlay.jpg"
        job = JobRecord(
            id=job_id,
            prompt=str(state.get("prompt", "")).strip(),
            created_at=str(state.get("created_at", "")),
            plan=plan,
            geometry=geometry,
            optimized=optimized,
            validation=validation,
            gcode=gcode,
            gcode_validation=gcode_validation,
            simulation=build_simulation(spec, optimized, plotter),
            svg=render_svg(spec, optimized),
            status=status,
            vision=vision,
            mode=str(state.get("mode", "simulation")),
            decisions=[SupervisorDecision.model_validate(value) for value in state.get("decisions", [])],
            report=report,
            camera_jpeg=camera_path.read_bytes() if camera_path.is_file() else None,
            overlay_jpeg=overlay_path.read_bytes() if overlay_path.is_file() else None,
        )
        self.jobs[job_id] = job
        if status == "completed" and vision is not None:
            self._finalize(job)
            self._persist_state(job)
        return job

    @property
    def sample_prompts(self) -> list[str]:
        return SAMPLE_PROMPTS

    def create_job(self, prompt: str, force_cached: bool | None = None) -> JobRecord:
        plan = self.planner.plan(prompt, force_cached=force_cached)
        return self._build_job(prompt, plan)

    def repair_job(self, job_id: str, force_cached: bool | None = None) -> JobRecord:
        rejected = self.get_job(job_id)
        if rejected.status != "rejected":
            raise ValueError("only a deterministically rejected job can be repaired")
        issues = [issue.model_dump() for issue in rejected.validation.issues if issue.severity == "error"]
        plan = self.planner.repair(
            rejected.prompt,
            rejected.plan.spec,
            issues,
            rejected.plan.response_id,
            force_cached=force_cached,
        )
        return self._build_job(rejected.prompt, plan)

    def _build_job(self, prompt: str, plan: PlanResult) -> JobRecord:
        job_id = uuid.uuid4().hex[:12]
        geometry = self.geometry_engine.generate(plan.spec)
        plotter = self.config["plotter"]
        optimized = optimize_paths(
            geometry.paths,
            start_xy=tuple(plotter["park"]["start_xy_mm"]),
            tolerance_mm=float(plotter["motion"]["simplification_tolerance_mm"]),
            allow_reversal=True,
        )
        validation = self.safety.validate(plan.spec, geometry, optimized)
        gcode = self.gcode_generator.generate(plan.spec, optimized, job_id) if validation.valid else None
        gcode_validation = validate_gcode(gcode.content, plotter, self.config["safety"]) if gcode else None
        status = "awaiting_approval" if validation.valid and gcode_validation and gcode_validation.valid else "rejected"
        simulation = build_simulation(plan.spec, optimized, plotter)
        svg = render_svg(plan.spec, optimized)
        job = JobRecord(
            id=job_id,
            prompt=prompt.strip(),
            created_at=datetime.now(timezone.utc).isoformat(),
            plan=plan,
            geometry=geometry,
            optimized=optimized,
            validation=validation,
            gcode=gcode,
            gcode_validation=gcode_validation,
            simulation=simulation,
            svg=svg,
            status=status,
        )
        self.jobs[job_id] = job
        self._persist_plan(job)
        self.analyze_synthetic(job_id, 0.0)
        return job

    def get_job(self, job_id: str) -> JobRecord:
        try:
            return self.jobs[job_id]
        except KeyError as exc:
            raise KeyError(f"unknown job {job_id}") from exc

    def approve(self, job_id: str, confirmation: str) -> JobRecord:
        job = self.get_job(job_id)
        if job.status != "awaiting_approval":
            raise ValueError(f"job cannot be approved from status {job.status}")
        if confirmation != f"APPROVE {job.id}":
            raise ValueError("explicit approval phrase does not match")
        job.status = "approved"
        job.approved_at = datetime.now(timezone.utc).isoformat()
        self._persist_state(job)
        return job

    async def home_all(self, confirmation: str) -> dict[str, Any]:
        if os.getenv("PHYSICAL_EXECUTION_ENABLED", "false").lower() != "true":
            raise PermissionError("physical execution is disabled; set PHYSICAL_EXECUTION_ENABLED=true")
        if isinstance(self.moonraker, SimulatedMoonraker):
            raise PermissionError("physical homing cannot use simulated Moonraker")
        if confirmation != "HOME ALL":
            raise ValueError("explicit homing phrase does not match")

        server_status = await self.moonraker.server_status()
        printer_status = await self.moonraker.printer_status()
        if server_status.get("klippy_state") != "ready" or printer_status.get("state") != "ready":
            raise RuntimeError("physical homing refused: Klipper is not ready")
        machine_status = await self.moonraker.machine_status()
        print_state = str(machine_status.get("print_stats", {}).get("state", "")).lower()
        if print_state in {"printing", "paused"}:
            raise RuntimeError(f"physical homing refused while print state is {print_state}")

        await self.moonraker.home_all()
        return {"status": "homing_started", "command": "G28"}

    async def execute(self, job_id: str, confirmation: str, physical: bool = False) -> JobRecord:
        job = self.get_job(job_id)
        if job.status != "approved":
            raise ValueError("job must be explicitly approved before execution")
        if confirmation != f"EXECUTE {job.id}":
            raise ValueError("explicit execution phrase does not match")
        if physical and os.getenv("PHYSICAL_EXECUTION_ENABLED", "false").lower() != "true":
            raise PermissionError("physical execution is disabled; set PHYSICAL_EXECUTION_ENABLED=true")
        if physical and isinstance(self.moonraker, SimulatedMoonraker):
            raise PermissionError("physical execution cannot use simulated Moonraker")
        if physical and str(self.config["camera"].get("source", "synthetic")) == "synthetic":
            raise PermissionError("physical execution requires a live, prerecorded, or image-sequence camera source")
        if physical and not bool(self.config["plotter"]["machine"].get("canvas_transform_calibrated", False)):
            raise PermissionError("physical execution requires a calibrated machine-to-canvas transform")
        if not job.gcode or not job.gcode_validation:
            raise ValueError("validated G-code is unavailable")

        execution_moonraker = self.moonraker if physical else self.simulation_moonraker

        server_status: dict[str, Any] = {}
        printer_status: dict[str, Any] = {}
        connected = True
        try:
            server_status = await execution_moonraker.server_status()
            printer_status = await execution_moonraker.printer_status()
        except MoonrakerError:
            connected = False
        klippy_ready = server_status.get("klippy_state") == "ready" and printer_status.get("state") == "ready"

        if physical:
            machine_status = await execution_moonraker.machine_status()
            homed_axes = set(str(machine_status.get("toolhead", {}).get("homed_axes", "")).lower())
            required_axes = set(str(self.config["plotter"]["machine"].get("required_homed_axes", "xyz")).lower())
            missing_axes = "".join(sorted(required_axes - homed_axes))
            if missing_axes:
                raise RuntimeError(f"physical preflight refused start: axes not homed: {missing_axes}")
            source = self._open_live_source()
            try:
                background = await asyncio.to_thread(source.read)
                current = await asyncio.to_thread(source.read)
                vision = self.vision_pipeline.analyze(background, current, job.plan.spec, job.optimized)
                job.physical_background = background.copy()
            finally:
                source.close()
            job.vision = vision
        decision = self.supervisor.preflight(
            job.validation.valid,
            job.gcode_validation.valid,
            connected,
            klippy_ready,
            job.vision.metrics if job.vision else None,
            camera_required=physical and bool(self.config["safety"]["require_camera_for_physical"]),
        )
        job.decisions.append(decision)
        if decision.action != "start":
            job.status = "blocked"
            self._persist_state(job)
            raise RuntimeError("physical/simulated preflight refused start: " + "; ".join(decision.reasons))

        job.mode = "physical" if physical else "simulation"
        job.status = "running"
        job.started_at = datetime.now(timezone.utc).isoformat()
        await execution_moonraker.upload_content(job.gcode.filename, job.gcode.content)
        await execution_moonraker.print_start(job.gcode.filename)
        if physical:
            self._start_physical_monitor(job)
        else:
            assert isinstance(execution_moonraker, SimulatedMoonraker)
            async for event in execution_moonraker.play(7):
                result = self.analyze_synthetic(job.id, float(event["progress"]))
                decision = self.supervisor.evaluate(result.metrics, True, camera_required=True)
                job.decisions.append(decision)
                if decision.action == "pause":
                    await execution_moonraker.pause()
                    job.status = "paused"
                    break
                if decision.action == "cancel":
                    await execution_moonraker.cancel()
                    job.status = "cancelled"
                    break
            if execution_moonraker.print_state == "complete":
                self.analyze_synthetic(job.id, 1.0)
                job.status = "completed"
            self._finalize(job)
        self._persist_state(job)
        return job

    async def pause(self, job_id: str) -> JobRecord:
        job = self.get_job(job_id)
        if job.status != "running":
            raise ValueError(f"job cannot be paused from status {job.status}")
        await self._execution_client(job).pause()
        job.status = "paused"
        self._persist_state(job)
        return job

    async def resume(self, job_id: str) -> JobRecord:
        job = self.get_job(job_id)
        if job.status != "paused":
            raise ValueError(f"job cannot be resumed from status {job.status}")
        if job.mode == "physical":
            source = self._open_live_source()
            try:
                job.physical_background = await asyncio.to_thread(source.read)
            finally:
                source.close()
        await self._execution_client(job).resume()
        job.status = "running"
        if job.mode == "physical":
            self._start_physical_monitor(job)
        self._persist_state(job)
        return job

    async def cancel(self, job_id: str) -> JobRecord:
        job = self.get_job(job_id)
        if job.status not in {"running", "paused"}:
            raise ValueError(f"job cannot be cancelled from status {job.status}")
        await self._execution_client(job).cancel()
        job.status = "cancelled"
        self._finalize(job)
        self._persist_state(job)
        return job

    def analyze_synthetic(self, job_id: str, progress: float, deviation_mm: float = 0.0) -> VisionResult:
        job = self.get_job(job_id)
        background = self.synthetic_camera.background()
        current = self.synthetic_camera.frame_for_paths(job.plan.spec, job.optimized, progress, deviation_mm=deviation_mm)
        result = self.vision_pipeline.analyze(background, current, job.plan.spec, job.optimized)
        job.vision = result
        job.camera_jpeg = encode_jpeg(current)
        job.overlay_jpeg = encode_jpeg(result.overlay_bgr)
        self.store.save_bytes(job.id, "camera.jpg", job.camera_jpeg)
        self.store.save_bytes(job.id, "overlay.jpg", job.overlay_jpeg)
        self.store.save_json(job.id, "vision.json", result.metrics.model_dump(mode="json"))
        return result

    def _execution_client(self, job: JobRecord) -> MoonrakerClient | SimulatedMoonraker:
        return self.moonraker if job.mode == "physical" else self.simulation_moonraker

    def _start_physical_monitor(self, job: JobRecord) -> None:
        task = asyncio.create_task(self._monitor_physical(job))
        self.monitor_tasks.add(task)
        task.add_done_callback(self.monitor_tasks.discard)

    def _open_live_source(self) -> FrameSource:
        camera = self.config["camera"]
        source_type = str(camera.get("source", "live"))
        if source_type == "snapshot":
            url = str(camera.get("snapshot_url") or camera.get("display_cameras", {}).get("canvas", {}).get("snapshot_url") or "")
            if not url:
                raise RuntimeError("snapshot camera source requires snapshot_url")
            return HTTPSnapshotSource(url)
        if source_type == "live":
            device = str(camera.get("device", "/dev/video0"))
            value: int | str = int(device) if device.isdigit() else device
        elif source_type in {"video", "rtsp", "mjpeg"}:
            value = str(camera.get("stream_url") or camera.get("device"))
        else:
            raise RuntimeError(f"unsupported physical camera source {source_type!r}")
        return OpenCVFrameSource(value)

    async def _monitor_physical(self, job: JobRecord) -> None:
        source = self._open_live_source()
        background = job.physical_background
        if background is None:
            background = await asyncio.to_thread(source.read)
        interval = 1.0 / max(0.2, float(self.config["camera"].get("analysis_fps", 5)))
        try:
            while job.status == "running":
                connected = True
                try:
                    current = await asyncio.to_thread(source.read)
                    result = self.vision_pipeline.analyze(background, current, job.plan.spec, job.optimized)
                    job.vision = result
                    job.camera_jpeg = encode_jpeg(current)
                    job.overlay_jpeg = encode_jpeg(result.overlay_bgr)
                    progress = await self.moonraker.print_progress()
                except (MoonrakerError, RuntimeError):
                    connected = False
                    result = None
                    progress = {}
                decision = self.supervisor.evaluate(
                    result.metrics if result else None,
                    connected,
                    camera_required=bool(self.config["safety"]["require_camera_for_physical"]),
                )
                job.decisions.append(decision)
                if decision.action == "pause":
                    job.status = "paused"
                    self._persist_state(job)
                    await self.moonraker.pause()
                    break
                if decision.action == "cancel":
                    job.status = "cancelled"
                    self._persist_state(job)
                    await self.moonraker.cancel()
                    break
                state = progress.get("status", {}).get("print_stats", {}).get("state")
                if state in {"complete", "error", "cancelled"}:
                    job.status = "completed" if state == "complete" else state
                    break
                self._persist_state(job)
                await asyncio.sleep(interval)
        finally:
            source.close()
            self._finalize(job)
            self._persist_state(job)

    def _persist_plan(self, job: JobRecord) -> None:
        self.store.save_json(job.id, "drawing_spec.json", job.plan.spec.model_dump(mode="json"))
        self.store.save_text(job.id, "preview.svg", job.svg)
        if job.gcode:
            self.store.save_text(job.id, job.gcode.filename, job.gcode.content)
        self._persist_state(job)

    def _persist_state(self, job: JobRecord) -> None:
        self.store.save_json(job.id, "job.json", job.public(include_gcode=False))

    def _finalize(self, job: JobRecord) -> None:
        planned = {
            "objects": len(job.plan.spec.objects),
            "paths": len(job.optimized.paths),
            "segments": job.optimized.segment_count,
            "drawing_length_mm": round(job.optimized.drawing_length_mm, 3),
            "estimated_duration_s": job.validation.estimated_duration_s,
        }
        observations = job.vision.metrics.model_dump(mode="json") if job.vision else None
        if observations and observations["camera_confidence"] < float(
            self.config["safety"].get("min_metric_action_confidence", 0.9)
        ):
            observations = {
                **observations,
                "out_of_bounds_detected": False,
                "mean_path_deviation_mm": 0.0,
                "metric_reliability": "fallback canvas confidence; inspect the physical result",
            }
        try:
            interpretation = self.planner.interpret_observations(planned, observations, force_cached=job.plan.cached)
        except Exception as exc:
            interpretation = self.planner.interpret_observations(planned, observations, force_cached=True)
            interpretation.cache_label = f"FALLBACK CACHED OBSERVATION INTERPRETATION after {type(exc).__name__}"
        job.report = self.report_generator.generate(job, job.mode, interpretation.model_dump(mode="json"))
        self.store.save_json(job.id, "report.json", job.report.model_dump(mode="json"))
        self.store.save_text(job.id, "report.md", self.report_generator.to_markdown(job.report))

    async def close(self) -> None:
        for task in list(self.monitor_tasks):
            task.cancel()
        await self.moonraker.close()
        if self.simulation_moonraker is not self.moonraker:
            await self.simulation_moonraker.close()
