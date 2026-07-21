from __future__ import annotations

import json
import os
import signal
import time
from datetime import datetime, timezone
from pathlib import Path

from app.config import PROJECT_ROOT, load_all_config
from app.vision import HTTPSnapshotSource, OpenCVFrameSource, SyntheticCamera, VisionPipeline


running = True


def _stop(_signum: int, _frame: object) -> None:
    global running
    running = False


def main() -> None:
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    config = load_all_config()
    camera = config["camera"]
    pipeline = VisionPipeline(camera)
    source_type = str(camera.get("source", "synthetic"))
    source = None
    synthetic = None
    if source_type == "synthetic":
        synthetic = SyntheticCamera(camera)
    elif source_type == "snapshot":
        value = str(camera.get("snapshot_url") or camera.get("display_cameras", {}).get("canvas", {}).get("snapshot_url") or "")
        if not value:
            raise RuntimeError("snapshot camera source requires snapshot_url")
        source = HTTPSnapshotSource(value)
    else:
        value: int | str = str(camera.get("device", "/dev/video0"))
        if source_type in {"video", "rtsp", "mjpeg"}:
            value = str(camera.get("stream_url") or value)
        elif isinstance(value, str) and value.isdigit():
            value = int(value)
        source = OpenCVFrameSource(value)
    data_root = Path(os.getenv("PLOTTER_DATA_DIR", PROJECT_ROOT / "data"))
    if not data_root.is_absolute():
        data_root = PROJECT_ROOT / data_root
    output = data_root / "vision" / "health.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    interval = 1.0 / max(0.2, float(camera.get("analysis_fps", 5)))
    try:
        while running:
            frame = synthetic.background() if synthetic is not None else source.read()
            corners, confidence = pipeline.detect_canvas(frame)
            payload = {
                "observed_at": datetime.now(timezone.utc).isoformat(),
                "source": source_type,
                "canvas_detected": corners is not None,
                "camera_confidence": round(confidence, 3),
                "notice": "Camera-health estimate; active-job comparison runs in the execution supervisor.",
            }
            temporary = output.with_suffix(".tmp")
            temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            os.replace(temporary, output)
            time.sleep(interval)
    finally:
        if source is not None:
            source.close()


if __name__ == "__main__":
    main()
