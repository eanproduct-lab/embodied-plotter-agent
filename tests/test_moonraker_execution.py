from __future__ import annotations

import httpx
import pytest
from datetime import datetime, timezone

from app.agent.cached import MECHANICAL_FLOWER_PROMPT
from app.execution import ExecutionSupervisor
from app.moonraker import MoonrakerClient, SimulatedMoonraker
from app.reports import RunStore
from app.service import PlotterService
from app.vision.pipeline import VisionMetrics


@pytest.mark.asyncio
async def test_moonraker_client_with_mocked_server() -> None:
    requests: list[tuple[str, str]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append((request.method, request.url.path))
        if request.url.path == "/printer/gcode/script":
            assert request.url.params["script"] == "G28"
        if request.url.path == "/server/info":
            result = {"klippy_state": "ready"}
        elif request.url.path == "/printer/info":
            result = {"state": "ready"}
        elif request.url.path == "/printer/objects/query":
            result = {"status": {"toolhead": {"homed_axes": "xyz"}}}
        elif request.url.path == "/server/files/list":
            result = {"files": []}
        else:
            result = {"ok": True}
        return httpx.Response(200, json={"result": result})

    client = MoonrakerClient("http://moonraker.test:7125", transport=httpx.MockTransport(handler))
    assert (await client.server_status())["klippy_state"] == "ready"
    assert (await client.printer_status())["state"] == "ready"
    assert (await client.machine_status())["toolhead"]["homed_axes"] == "xyz"
    await client.file_list()
    await client.upload_content("safe.gcode", "G90\n")
    await client.print_start("safe.gcode")
    await client.home_all()
    await client.pause()
    await client.resume()
    await client.cancel()
    await client.emergency_stop()
    await client.close()
    assert requests == [
        ("GET", "/server/info"),
        ("GET", "/printer/info"),
        ("GET", "/printer/objects/query"),
        ("GET", "/server/files/list"),
        ("POST", "/server/files/upload"),
        ("POST", "/printer/print/start"),
        ("POST", "/printer/gcode/script"),
        ("POST", "/printer/print/pause"),
        ("POST", "/printer/print/resume"),
        ("POST", "/printer/print/cancel"),
        ("POST", "/printer/emergency_stop"),
    ]


@pytest.mark.asyncio
async def test_simulated_execution_requires_approval_and_produces_report(service) -> None:
    job = service.create_job(MECHANICAL_FLOWER_PROMPT, force_cached=True)
    with pytest.raises(ValueError, match="approved"):
        await service.execute(job.id, f"EXECUTE {job.id}")
    service.approve(job.id, f"APPROVE {job.id}")
    finished = await service.execute(job.id, f"EXECUTE {job.id}")
    assert finished.status == "completed"
    assert isinstance(service.moonraker, SimulatedMoonraker)
    assert finished.gcode.filename in service.moonraker.files
    assert finished.report is not None
    assert finished.report.agent_interpretation["cached"] is True
    assert finished.report.agent_interpretation["interpretation"]["recommended_action"] == "accept_report"
    assert (service.store.run_dir(job.id) / "report.md").is_file()


def test_requested_job_is_restored_with_gcode_integrity(config: dict, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = RunStore(tmp_path)
    first = PlotterService(config=config, store=store)
    created = first.create_job(MECHANICAL_FLOWER_PROMPT, force_cached=True)
    monkeypatch.setenv("PLOTTER_RESTORE_JOB_IDS", created.id)

    restored_service = PlotterService(config=config, store=store)
    restored = restored_service.get_job(created.id)

    assert restored.status == "awaiting_approval"
    assert restored.gcode is not None
    assert created.gcode is not None
    assert restored.gcode.sha256 == created.gcode.sha256


@pytest.mark.asyncio
async def test_physical_execution_is_locked_by_default(service) -> None:
    job = service.create_job(MECHANICAL_FLOWER_PROMPT, force_cached=True)
    service.approve(job.id, f"APPROVE {job.id}")
    with pytest.raises(PermissionError, match="PHYSICAL_EXECUTION_ENABLED"):
        await service.execute(job.id, f"EXECUTE {job.id}", physical=True)


@pytest.mark.asyncio
async def test_home_is_fixed_confirmed_and_physical_only(service, monkeypatch: pytest.MonkeyPatch) -> None:
    class ReadyMoonraker:
        homed = False

        async def server_status(self): return {"klippy_state": "ready"}
        async def printer_status(self): return {"state": "ready"}
        async def machine_status(self): return {"print_stats": {"state": "standby"}}
        async def home_all(self):
            self.homed = True
            return {"ok": True}

    with pytest.raises(PermissionError, match="PHYSICAL_EXECUTION_ENABLED"):
        await service.home_all("HOME ALL")

    moonraker = ReadyMoonraker()
    service.moonraker = moonraker
    monkeypatch.setenv("PHYSICAL_EXECUTION_ENABLED", "true")
    with pytest.raises(ValueError, match="homing phrase"):
        await service.home_all("G28")
    result = await service.home_all("HOME ALL")
    assert result == {"status": "homing_started", "command": "G28"}
    assert moonraker.homed is True


@pytest.mark.asyncio
async def test_physical_preflight_rejects_unhomed_axes(service, monkeypatch: pytest.MonkeyPatch) -> None:
    class UnhomedMoonraker:
        async def server_status(self): return {"klippy_state": "ready"}
        async def printer_status(self): return {"state": "ready"}
        async def machine_status(self): return {"toolhead": {"homed_axes": "x"}}

    monkeypatch.setenv("PHYSICAL_EXECUTION_ENABLED", "true")
    service.config["camera"]["source"] = "mjpeg"
    service.config["plotter"]["machine"]["canvas_transform_calibrated"] = True
    service.moonraker = UnhomedMoonraker()
    job = service.create_job(MECHANICAL_FLOWER_PROMPT, force_cached=True)
    service.approve(job.id, f"APPROVE {job.id}")
    with pytest.raises(RuntimeError, match="axes not homed: yz"):
        await service.execute(job.id, f"EXECUTE {job.id}", physical=True)


@pytest.mark.asyncio
async def test_simulation_never_uses_configured_real_moonraker(config: dict, tmp_path) -> None:
    config["moonraker"]["simulated"] = False
    service = PlotterService(config=config, store=RunStore(tmp_path))
    assert isinstance(service.moonraker, MoonrakerClient)
    assert isinstance(service.simulation_moonraker, SimulatedMoonraker)

    job = service.create_job(MECHANICAL_FLOWER_PROMPT, force_cached=True)
    service.approve(job.id, f"APPROVE {job.id}")
    finished = await service.execute(job.id, f"EXECUTE {job.id}", physical=False)

    assert finished.status == "completed"
    assert finished.gcode is not None
    assert finished.gcode.filename in service.simulation_moonraker.files
    await service.close()


def test_supervisor_fails_closed_on_camera_or_moonraker_loss(config: dict) -> None:
    supervisor = ExecutionSupervisor(config["safety"])
    healthy = VisionMetrics(
        canvas_detected=True,
        execution_progress=0.5,
        planned_path_coverage=0.5,
        mean_path_deviation_mm=1.0,
        out_of_bounds_detected=False,
        possible_missing_segments=0,
        camera_confidence=0.9,
        observed_at=datetime.now(timezone.utc).isoformat(),
    )
    assert supervisor.preflight(True, True, False, False, healthy, True).action == "do_not_start"
    assert supervisor.evaluate(None, True, True).action == "pause"
    assert supervisor.evaluate(healthy, False, True).action == "pause"
    unsafe = healthy.model_copy(update={"out_of_bounds_detected": True})
    assert supervisor.evaluate(unsafe, True, True).action == "cancel"
    fallback_unsafe = unsafe.model_copy(update={"camera_confidence": 0.72, "mean_path_deviation_mm": 50.0})
    assert supervisor.evaluate(fallback_unsafe, True, True).action == "continue"
