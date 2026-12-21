"""The real detector: YOLO nano via ultralytics.

Its own module because importing ultralytics loads torch (seconds, hundreds of MB). Only the
real-camera path imports it; the sim and the tests never pay for it.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from ultralytics import YOLO  # type: ignore[attr-defined]  # ultralytics doesn't export YOLO in __all__

from lancelot_agent.perceive import Detection


class YoloDetector:
    """Real YOLO nano via ultralytics. Loads the model lazily on first use."""

    def __init__(self, model: str = "yolo11n.pt") -> None:
        self._model_name = model
        self._model: Any = None

    def _ensure_model(self) -> None:  # the weights download on first use, not at import
        if self._model is None:
            self._model = YOLO(self._model_name)

    def detect(self, frame: np.ndarray | None) -> list[Detection]:
        """YOLO's boxes on this frame, as fractions of the frame."""
        if frame is None:
            return []
        self._ensure_model()
        return [
            box_to_detection(result.names, box, result.orig_shape[:2])
            for result in self._model(frame, verbose=False)
            for box in result.boxes
        ]


def box_to_detection(names: dict[int, str], box: Any, shape: tuple[int, int]) -> Detection:
    """One ultralytics box (pixels) as a `Detection` (fractions of the frame).

    `box` is Any: ultralytics' Boxes have no type information. `shape` is (height, width).
    """
    height, width = shape
    x1, y1, x2, y2 = (float(v) for v in box.xyxy[0])
    return Detection(
        cls=names[int(box.cls[0])],
        confidence=float(box.conf[0]),
        cx=(x1 + x2) / 2 / width,
        cy=(y1 + y2) / 2 / height,
        width=(x2 - x1) / width,
        height=(y2 - y1) / height,
    )
