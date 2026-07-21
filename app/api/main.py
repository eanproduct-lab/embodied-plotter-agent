from __future__ import annotations

from contextlib import asynccontextmanager
import os
from pathlib import Path
from typing import AsyncIterator

import httpx
from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from app.drawing_schema.models import DrawingSpec
from app.moonraker import MoonrakerError
from app.service import PlotterService


STATIC_DIR = Path(__file__).resolve().parents[1] / "static"


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=1, max_length=4000)
    force_cached: bool | None = None


class ConfirmationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation: str


class ExecuteRequest(ConfirmationRequest):
    physical: bool = False


def create_app(service: PlotterService | None = None) -> FastAPI:
    owned_service = service is None
    plotter_service = service or PlotterService()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        if owned_service:
            await plotter_service.close()

    api = FastAPI(
        title="Embodied Plotter Agent",
        version="0.1.0",
        description="Strict natural-language planning and deterministic Klipper plotter validation",
        lifespan=lifespan,
    )
    api.state.plotter_service = plotter_service
    api.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    def get_service(request: Request) -> PlotterService:
        return request.app.state.plotter_service

    @api.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @api.get("/recording", include_in_schema=False)
    async def recording_dashboard() -> FileResponse:
        return FileResponse(STATIC_DIR / "recording.html")

    @api.get("/health")
    async def health(request: Request) -> dict:
        current = get_service(request)
        return {
            "status": "ok",
            "mode": "simulation" if current.config["moonraker"].get("simulated", True) else "physical-capable",
            "physical_execution_enabled": os.getenv("PHYSICAL_EXECUTION_ENABLED", "false").lower() == "true",
            "planner_backend": current.planner.backend,
            "planner_model": current.planner.model,
        }

    @api.get("/api/sample-prompts")
    async def sample_prompts(request: Request) -> dict:
        return {"prompts": get_service(request).sample_prompts}

    @api.get("/api/drawing-schema")
    async def drawing_schema() -> dict:
        return DrawingSpec.model_json_schema()

    @api.get("/api/moonraker/status")
    async def moonraker_status(request: Request) -> dict:
        current = get_service(request)
        try:
            return {
                "connected": True,
                "server": await current.moonraker.server_status(),
                "printer": await current.moonraker.printer_status(),
                "machine": await current.moonraker.machine_status(),
                "simulated": current.config["moonraker"].get("simulated", True),
            }
        except MoonrakerError as exc:
            return {"connected": False, "error": str(exc), "simulated": False}

    def camera_config(request: Request, camera_name: str) -> dict:
        cameras = get_service(request).config["camera"].get("display_cameras", {})
        camera = cameras.get(camera_name)
        if not isinstance(camera, dict):
            raise HTTPException(status_code=404, detail="unknown display camera")
        return camera

    @api.get("/api/cameras/status")
    async def camera_status(request: Request) -> dict:
        config = get_service(request).config["camera"]
        cameras = config.get("display_cameras", {})
        return {
            "analysis_source": config.get("source", "synthetic"),
            "analysis_fps": config.get("analysis_fps", 5),
            "cameras": [
                {"name": name, "label": value.get("label", name), "configured": bool(value.get("stream_url"))}
                for name, value in sorted(cameras.items()) if isinstance(value, dict)
            ],
        }

    @api.get("/api/cameras/{camera_name}/snapshot.jpg")
    async def camera_snapshot(camera_name: str, request: Request) -> Response:
        camera = camera_config(request, camera_name)
        url = camera.get("snapshot_url")
        if not url:
            raise HTTPException(status_code=503, detail="camera snapshot is not configured")
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                upstream = await client.get(str(url))
                upstream.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"camera {camera_name} is unavailable") from exc
        return Response(upstream.content, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @api.get("/api/cameras/{camera_name}/stream")
    async def camera_stream(camera_name: str, request: Request) -> StreamingResponse:
        camera = camera_config(request, camera_name)
        url = camera.get("stream_url")
        if not url:
            raise HTTPException(status_code=503, detail="camera stream is not configured")

        async def relay() -> AsyncIterator[bytes]:
            timeout = httpx.Timeout(connect=5, read=None, write=5, pool=5)
            async with httpx.AsyncClient(timeout=timeout) as client:
                try:
                    async with client.stream("GET", str(url)) as upstream:
                        upstream.raise_for_status()
                        async for chunk in upstream.aiter_raw():
                            yield chunk
                except httpx.HTTPError:
                    return

        return StreamingResponse(
            relay(),
            media_type="multipart/x-mixed-replace; boundary=boundarydonotcross",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    @api.post("/api/jobs")
    async def create_job(payload: PlanRequest, request: Request) -> JSONResponse:
        try:
            job = get_service(request).create_job(payload.prompt, payload.force_cached)
            return JSONResponse(job.public())
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @api.get("/api/jobs/{job_id}")
    async def get_job(job_id: str, request: Request) -> dict:
        try:
            return get_service(request).get_job(job_id).public()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @api.post("/api/jobs/{job_id}/repair")
    async def repair(job_id: str, request: Request, force_cached: bool | None = Body(default=None, embed=True)) -> dict:
        try:
            return get_service(request).repair_job(job_id, force_cached).public()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @api.post("/api/jobs/{job_id}/approve")
    async def approve(job_id: str, payload: ConfirmationRequest, request: Request) -> dict:
        try:
            return get_service(request).approve(job_id, payload.confirmation).public()
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @api.post("/api/jobs/{job_id}/execute")
    async def execute(job_id: str, payload: ExecuteRequest, request: Request) -> dict:
        try:
            return (await get_service(request).execute(job_id, payload.confirmation, payload.physical)).public()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except (ValueError, RuntimeError, MoonrakerError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @api.post("/api/machine/home")
    async def home_machine(payload: ConfirmationRequest, request: Request) -> dict:
        try:
            return await get_service(request).home_all(payload.confirmation)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except (ValueError, RuntimeError, MoonrakerError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @api.post("/api/jobs/{job_id}/pause")
    async def pause(job_id: str, request: Request) -> dict:
        try:
            return (await get_service(request).pause(job_id)).public()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (ValueError, MoonrakerError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @api.post("/api/jobs/{job_id}/resume")
    async def resume(job_id: str, request: Request) -> dict:
        try:
            return (await get_service(request).resume(job_id)).public()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (ValueError, MoonrakerError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @api.post("/api/jobs/{job_id}/cancel")
    async def cancel(job_id: str, request: Request) -> dict:
        try:
            return (await get_service(request).cancel(job_id)).public()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (ValueError, MoonrakerError) as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @api.get("/api/jobs/{job_id}/camera.jpg")
    async def camera_frame(
        job_id: str,
        request: Request,
        progress: float | None = Query(default=None, ge=0, le=1),
        deviation_mm: float = Query(default=0, ge=0, le=20),
    ) -> Response:
        current = get_service(request)
        try:
            job = current.get_job(job_id)
            if progress is not None and job.mode == "simulation":
                current.analyze_synthetic(job_id, progress, deviation_mm)
            if not job.camera_jpeg:
                current.analyze_synthetic(job_id, 0)
            return Response(job.camera_jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @api.get("/api/jobs/{job_id}/overlay.jpg")
    async def overlay(job_id: str, request: Request) -> Response:
        try:
            data = get_service(request).get_job(job_id).overlay_jpeg
            if not data:
                raise HTTPException(status_code=404, detail="overlay not available")
            return Response(data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @api.get("/api/jobs/{job_id}/report.json")
    async def report_json(job_id: str, request: Request) -> Response:
        job = get_service(request).get_job(job_id)
        if not job.report:
            raise HTTPException(status_code=404, detail="report is not available until execution finishes")
        return Response(
            job.report.model_dump_json(indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{job.id}-report.json"'},
        )

    @api.get("/api/jobs/{job_id}/report.md")
    async def report_markdown(job_id: str, request: Request) -> Response:
        current = get_service(request)
        job = current.get_job(job_id)
        if not job.report:
            raise HTTPException(status_code=404, detail="report is not available until execution finishes")
        return Response(
            current.report_generator.to_markdown(job.report),
            media_type="text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{job.id}-report.md"'},
        )

    @api.exception_handler(KeyError)
    async def key_error_handler(_: Request, exc: KeyError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    return api


app = create_app()
