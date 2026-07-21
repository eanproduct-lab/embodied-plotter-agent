from __future__ import annotations

from pathlib import Path
from typing import Protocol

import cv2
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

