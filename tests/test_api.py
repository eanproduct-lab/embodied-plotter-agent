from __future__ import annotations

from fastapi.testclient import TestClient

from app.agent.cached import MECHANICAL_FLOWER_PROMPT, RESONANCE_RIBBON_PROMPT
from app.api.main import create_app


def test_complete_api_demo_flow(service) -> None:
    with TestClient(create_app(service)) as client:
        assert client.get("/health").json()["physical_execution_enabled"] is False
        assert len(client.get("/api/sample-prompts").json()["prompts"]) >= 3
        assert client.get("/api/drawing-schema").status_code == 200
        created = client.post("/api/jobs", json={"prompt": MECHANICAL_FLOWER_PROMPT, "force_cached": True})
        assert created.status_code == 200
        job = created.json()
        job_id = job["id"]
        assert job["validation"]["valid"] and job["gcode_validation"]["valid"]
        assert client.post(f"/api/jobs/{job_id}/approve", json={"confirmation": "wrong"}).status_code == 409
        assert client.post(f"/api/jobs/{job_id}/approve", json={"confirmation": f"APPROVE {job_id}"}).status_code == 200
        executed = client.post(
            f"/api/jobs/{job_id}/execute",
            json={"confirmation": f"EXECUTE {job_id}", "physical": False},
        )
        assert executed.status_code == 200 and executed.json()["status"] == "completed"
        assert client.get(f"/api/jobs/{job_id}/camera.jpg").headers["content-type"] == "image/jpeg"
        assert client.get(f"/api/jobs/{job_id}/overlay.jpg").headers["content-type"] == "image/jpeg"
        report = client.get(f"/api/jobs/{job_id}/report.json")
        assert report.status_code == 200
        assert report.json()["observed"]["estimate_notice"].startswith("Computer-vision estimates")
        assert client.get(f"/api/jobs/{job_id}/report.md").status_code == 200


def test_api_rejects_extra_request_fields(service) -> None:
    with TestClient(create_app(service)) as client:
        response = client.post("/api/jobs", json={"prompt": "line", "shell": "whoami"})
        assert response.status_code == 422


def test_resonance_ribbon_demo_is_validated_and_plotter_ready(service) -> None:
    with TestClient(create_app(service)) as client:
        response = client.post("/api/jobs", json={"prompt": RESONANCE_RIBBON_PROMPT, "force_cached": True})
        assert response.status_code == 200
        job = response.json()
        assert job["spec"]["objects"][0]["library_id"] == "resonance_ribbon"
        assert job["validation"]["valid"] is True
        assert job["gcode_validation"]["valid"] is True
        assert 3000 < job["validation"]["path_length_mm"] < 5000
        assert 120 < job["validation"]["estimated_duration_s"] < 180
        assert job["gcode"]["line_count"] < 2500


def test_recording_dashboard_and_camera_allowlist(service) -> None:
    with TestClient(create_app(service)) as client:
        page = client.get("/recording")
        assert page.status_code == 200
        assert "16:9 live recording dashboard" in page.text
        assert 'id="home-record"' in page.text
        assert 'id="physical-record"' in page.text
        assert 'id="pause-record"' in page.text
        assert 'id="resume-record"' in page.text
        assert client.post("/api/machine/home", json={"confirmation": "HOME ALL"}).status_code == 403
        cameras = client.get("/api/cameras/status").json()
        assert {camera["name"] for camera in cameras["cameras"]} == {"canvas", "nozzle"}
        assert client.get("/api/cameras/not-configured/snapshot.jpg").status_code == 404
