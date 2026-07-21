from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.vision.pipeline import VisionMetrics


class SupervisorDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str
    reasons: list[str]


class ExecutionSupervisor:
    def __init__(self, policy: dict) -> None:
        self.policy = policy

    def preflight(
        self,
        validation_ok: bool,
        gcode_ok: bool,
        moonraker_connected: bool,
        klippy_ready: bool,
        metrics: VisionMetrics | None,
        camera_required: bool,
    ) -> SupervisorDecision:
        reasons: list[str] = []
        if not validation_ok:
            reasons.append("deterministic drawing validation failed")
        if not gcode_ok:
            reasons.append("independent G-code validation failed")
        if not moonraker_connected:
            reasons.append("Moonraker is disconnected")
        if not klippy_ready:
            reasons.append("Klipper is not ready")
        if camera_required:
            if metrics is None or not metrics.canvas_detected:
                reasons.append("camera canvas has not been detected")
            elif metrics.camera_confidence < float(self.policy["min_camera_confidence"]):
                reasons.append("camera confidence is below the physical-start threshold")
        return SupervisorDecision(action="do_not_start" if reasons else "start", reasons=reasons)

    def evaluate(self, metrics: VisionMetrics | None, moonraker_connected: bool, camera_required: bool) -> SupervisorDecision:
        if not moonraker_connected:
            return SupervisorDecision(action="pause", reasons=["Moonraker connection lost"])
        if camera_required:
            if metrics is None or not metrics.canvas_detected:
                return SupervisorDecision(action="pause", reasons=["camera/canvas observation lost"])
            if metrics.camera_confidence < float(self.policy["min_camera_confidence"]):
                return SupervisorDecision(action="pause", reasons=["camera confidence fell below threshold"])
        metric_action_confidence = float(self.policy.get("min_metric_action_confidence", 0.9))
        metric_actions_allowed = metrics is not None and metrics.camera_confidence >= metric_action_confidence
        if metric_actions_allowed and metrics.out_of_bounds_detected and bool(self.policy["cancel_on_out_of_bounds"]):
            return SupervisorDecision(action="cancel", reasons=["deterministic vision detected out-of-bounds ink"])
        if metric_actions_allowed and metrics.mean_path_deviation_mm > float(self.policy["max_mean_deviation_mm"]):
            return SupervisorDecision(action="pause", reasons=["estimated mean path deviation exceeded threshold"])
        return SupervisorDecision(action="continue", reasons=[])
