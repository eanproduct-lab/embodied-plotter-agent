from __future__ import annotations

from pathlib import Path
from typing import Protocol

import cv2
import httpx
import numpy as np


class FrameSource(Protocol):
    def read(self) -> np.ndarray: ...
    def close(self) -> None: ...


class OpenCVFrameSource:
    def __init__(self, source: int | str) -> None:
        self.source = source
        self.capture = cv2.VideoCapture(source)
        if not self.capture.isOpened():
            self.capture.release()
            raise RuntimeError(f"unable to open camera/video source {source!r}")

    def read(self) -> np.ndarray:
        ok, frame = self.capture.read()
        if not ok or frame is None:
            raise RuntimeError(f"camera/video source {self.source!r} returned no frame")
        return frame

    def close(self) -> None:
        self.capture.release()


class HTTPSnapshotSource:
    """Fetch independently encoded JPEG snapshots for deterministic analysis.

    This avoids relying on platform-specific OpenCV MJPEG stream decoding while
    the browser continues to receive the full-rate MJPEG viewing stream.
    """

    def __init__(self, url: str, timeout_s: float = 3.0, transport: httpx.BaseTransport | None = None) -> None:
        if not url.startswith(("http://", "https://")):
            raise ValueError("snapshot source must use http or https")
        self.url = url
        self.client = httpx.Client(timeout=timeout_s, transport=transport)

    def read(self) -> np.ndarray:
        try:
            response = self.client.get(self.url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"snapshot source {self.url!r} failed") from exc
        frame = cv2.imdecode(np.frombuffer(response.content, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise RuntimeError(f"snapshot source {self.url!r} returned invalid image data")
        return frame

    def close(self) -> None:
        self.client.close()


class ImageSequenceSource:
    def __init__(self, paths: list[str | Path], loop: bool = False) -> None:
        if not paths:
            raise ValueError("image sequence must not be empty")
        self.paths = [Path(path) for path in paths]
        self.loop = loop
        self.index = 0

    def read(self) -> np.ndarray:
        if self.index >= len(self.paths):
            if not self.loop:
                raise EOFError("image sequence exhausted")
            self.index = 0
        path = self.paths[self.index]
        self.index += 1
        frame = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if frame is None:
            raise RuntimeError(f"unable to read image {path}")
        return frame

    def close(self) -> None:
        return None
