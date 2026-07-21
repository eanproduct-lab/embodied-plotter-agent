from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.vision.pipeline import VisionMetrics


class ExecutionReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_id: str
    title: str
    status: str
    mode: str
    prompt: str
    planning: dict[str, Any]
    planned: dict[str, Any]
    observed: VisionMetrics | None
    comparison: dict[str, Any]
    safety: dict[str, Any]
    started_at: str | None
    completed_at: str
    limitations: list[str]
    agent_interpretation: dict[str, Any]


class ReportGenerator:
    def generate(self, job: Any, mode: str, agent_interpretation: dict[str, Any]) -> ExecutionReport:
        metrics = job.vision.metrics if job.vision else None
        metric_actions_reliable = bool(metrics and metrics.camera_confidence >= 0.9)
        comparison = {
            "planned_path_coverage_estimate": metrics.planned_path_coverage if metrics else None,
            "mean_path_deviation_mm_estimate": metrics.mean_path_deviation_mm if metric_actions_reliable else None,
            "possible_missing_segments_estimate": metrics.possible_missing_segments if metrics else None,
            "out_of_bounds_estimate": metrics.out_of_bounds_detected if metric_actions_reliable else None,
            "metric_actions_reliable": metric_actions_reliable,
        }
        return ExecutionReport(
            job_id=job.id,
            title=job.plan.spec.title,
            status=job.status,
            mode=mode,
            prompt=job.prompt,
            planning={
                "cached": job.plan.cached,
                "cache_label": job.plan.cache_label,
                "model_requested": job.plan.model_requested,
                "model_used": job.plan.model_used,
                "response_id": job.plan.response_id,
                "generated_at": job.plan.generated_at,
            },
            planned={
                "objects": len(job.plan.spec.objects),
                "paths": len(job.optimized.paths),
                "segments": job.optimized.segment_count,
                "drawing_length_mm": round(job.optimized.drawing_length_mm, 3),
                "travel_length_mm": round(job.optimized.travel_length_mm, 3),
                "estimated_duration_s": job.validation.estimated_duration_s,
                "gcode_sha256": job.gcode.sha256 if job.gcode else None,
            },
            observed=metrics,
            comparison=comparison,
            safety={
                "drawing_validation_passed": job.validation.valid,
                "gcode_validation_passed": bool(job.gcode_validation and job.gcode_validation.valid),
                "supervisor_decisions": [decision.model_dump() for decision in job.decisions],
            },
            started_at=job.started_at,
            completed_at=datetime.now(timezone.utc).isoformat(),
            limitations=(["Fallback canvas detection was used; deviation and out-of-bounds estimates are not reliable without fiducials."] if metrics and not metric_actions_reliable else []) + [
                "Vision values are estimates and are not metrology-grade.",
                "Synthetic demo observations do not validate physical mechanics, pen pressure, homing, or camera calibration.",
                "Cached planning is clearly labeled and is not a live GPT-5.6 request.",
            ] if job.plan.cached else [
                "Vision values are estimates and are not metrology-grade.",
                "A valid structured model output cannot bypass deterministic safety validation.",
            ],
            agent_interpretation=agent_interpretation,
        )

    @staticmethod
    def to_markdown(report: ExecutionReport) -> str:
        observed = report.observed
        lines = [
            f"# Execution Report — {report.title}",
            "",
            f"- Job: `{report.job_id}`",
            f"- Status: **{report.status}**",
            f"- Mode: `{report.mode}`",
            f"- Model used: `{report.planning['model_used']}`",
            f"- Cached planner output: `{report.planning['cached']}`",
            f"- Planned drawing length: {report.planned['drawing_length_mm']} mm",
            f"- Planned segments: {report.planned['segments']}",
        ]
        if observed:
            lines.extend(
                [
                    f"- Estimated coverage: {observed.planned_path_coverage:.1%}",
                    f"- Estimated mean deviation: {observed.mean_path_deviation_mm:.3f} mm",
                    f"- Estimated possible missing segments: {observed.possible_missing_segments}",
                    f"- Estimated camera confidence: {observed.camera_confidence:.1%}",
                ]
            )
        interpretation = report.agent_interpretation.get("interpretation", {})
        if interpretation:
            lines.extend(
                [
                    "",
                    "## Structured agent interpretation",
                    "",
                    str(interpretation.get("summary", "")),
                    "",
                    f"Recommended action: `{interpretation.get('recommended_action', 'inspect_result')}`",
                ]
            )
        lines.extend(["", "## Limitations", ""] + [f"- {item}" for item in report.limitations])
        return "\n".join(lines) + "\n"
