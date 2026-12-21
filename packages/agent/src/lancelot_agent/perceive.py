"""Perception: YOLO detection + telemetry pre-digest into a minimal observation.

The harness detects; the LLM decides. `perceive` runs YOLO nano on a frame, produces structured
detections (class, box, confidence, rough position), and combines them with the relevant
telemetry into a short text observation. The LLM reasons over that, not over pixels. The raw
frame still goes as an image for what YOLO can't tell (room recognition). This is the
harness-ergonomics principle applied to perception.

A `FakeDetector` returns scripted detections, so the prototype runs against `make dev` with no
real camera and no YOLO weights.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx
import numpy as np
from lancelot_protocol.messages import Telemetry


@dataclass(frozen=True)
class Detection:
    """One YOLO detection, pre-digested for the LLM."""

    cls: str
    confidence: float
    cx: float  # centre x, 0..1 (left..right)
    cy: float  # centre y, 0..1 (top..bottom)
    width: float  # box width, 0..1
    height: float  # box height, 0..1
    distance_m: float | None = None
    # Estimated real height in metres, where the detector can tell (sim ground truth,
    # or a future size-based discriminator — plan 0011 Q5). How the harness tells
    # a child (1m) from an adult (1.5m), since YOLO calls both 'person'.
    est_height_m: float | None = None

    def position_word(self) -> str:
        """Where in the frame: left, centre or right (thirds)."""
        if self.cx < 0.33:
            base = "left"
        elif self.cx < 0.66:
            base = "centre"
        else:
            base = "right"
        return base

    def to_text(self) -> str:
        dist = f" ~{self.distance_m:.1f}m" if self.distance_m is not None else ""
        height = f", height ~{self.est_height_m:.1f}m" if self.est_height_m is not None else ""
        return f"{self.cls} at {self.position_word()} (conf {self.confidence:.2f}{dist}{height})"


class Detector(Protocol):
    """A YOLO detector, or a fake. Pure function: frame in, detections out."""

    def detect(self, frame: np.ndarray | None) -> list[Detection]: ...


@dataclass
class FakeDetector:
    """A scripted detector for tests and the prototype.

    `script` is a list of detection-lists, one per call. Each is a list of `Detection`. Returns
    `[]` once the script runs out. Ignores the frame.
    """

    script: list[list[Detection]] = field(default_factory=list)
    _i: int = 0

    def detect(self, frame: np.ndarray | None) -> list[Detection]:
        if self._i >= len(self.script):
            return []
        dets = self.script[self._i]
        self._i += 1
        return dets


class SimDetector:
    """Detections from the sim's ground truth (`GET /api/sim/detections`).

    Sim-only stand-in for `lancelot_agent.yolo.YoloDetector`: the server computes what a perfect
    detector would see and this re-frames it as YOLO-shaped Detections, so the
    harness and the LLM see exactly the production data shape. Sync (the Detector
    protocol is sync); it's localhost, so the blocking call is milliseconds.
    """

    def __init__(
        self, base_url: str = "http://127.0.0.1:8001", transport: httpx.BaseTransport | None = None
    ) -> None:
        self._url = f"{base_url}/api/sim/detections"
        self._transport = transport

    def detect(self, frame: np.ndarray | None) -> list[Detection]:
        """Fetch the sim's ground truth; an unreachable sim means nothing seen."""
        try:
            with httpx.Client(timeout=2.0, transport=self._transport) as http:
                response = http.get(self._url)
                response.raise_for_status()
        except httpx.HTTPError:
            return []
        return [sim_item_to_detection(item) for item in response.json()]


# Matches the sim's camera: 70 degrees horizontal (an estimate) on a 16:9 frame, 0.15 m up.
# The agent may not import the sim, so a sim test checks these against its constants.
SIM_HFOV_RAD = math.radians(70)
SIM_VFOV_RAD = 2 * math.atan(math.tan(SIM_HFOV_RAD / 2) * 9 / 16)
SIM_CAMERA_HEIGHT_M = 0.15
# People are about four times taller than wide; close enough for a box.
WIDTH_PER_HEIGHT = 0.24


def sim_item_to_detection(item: dict[str, Any]) -> Detection:  # Any: JSON from the sim
    """Re-frame one ground-truth detection as the box YOLO would have drawn.

    Frame position from bearing; apparent size from real size at that distance.
    """
    bearing = math.radians(float(item["bearing_deg"]))
    distance_m = float(item["distance_m"])
    height_m = float(item["est_height_m"])
    rise = math.atan((height_m / 2 - SIM_CAMERA_HEIGHT_M) / distance_m)
    return Detection(
        cls=str(item["cls"]),
        confidence=float(item["conf"]),
        cx=_unit(0.5 - bearing / SIM_HFOV_RAD),
        cy=_unit(0.5 - rise / SIM_VFOV_RAD),
        width=min(1.0, height_m * WIDTH_PER_HEIGHT / distance_m / SIM_HFOV_RAD),
        height=min(1.0, height_m / distance_m / SIM_VFOV_RAD),
        distance_m=distance_m,
        est_height_m=height_m,
    )


def _unit(value: float) -> float:
    return min(1.0, max(0.0, value))


@dataclass(frozen=True)
class Observation:
    """The pre-digested state the LLM reasons over: telemetry + detections + directive + context."""

    text: str
    directive: str
    context: str = ""
    goal_met: bool = False
    raw_telemetry: Telemetry | None = None
    detections: list[Detection] = field(default_factory=list)

    def to_message(self) -> dict[str, str]:
        """As a user message for the LLM: directive, observation, context."""
        parts = [f"Directive: {self.directive}", "", "Observation:", self.text]
        if self.context:
            parts += ["", "Context:", self.context]
        return {"role": "user", "content": "\n".join(parts)}


def _telemetry_text(t: Telemetry | None) -> str:
    if t is None:
        return "no telemetry (not connected)"
    lines = [
        f"obstacle: {t.obstacle.value if t.obstacle else 'none'}",
        f"range: {t.range.distance_m:.2f}m"
        if t.range and t.range.distance_m is not None
        else "range: no reading",
        f"lease: {t.lease.value}",
        f"estop: {t.estop}",
    ]
    if t.joints:
        lines.append("joints: " + ", ".join(f"{k}={v:.0f}°" for k, v in t.joints.items()))
    return "\n".join(lines)


def _detections_text(dets: list[Detection], range_m: float | None) -> str:
    if not dets:
        return "detections: none"
    lines = ["detections:"]
    for det in dets:
        dist = det.distance_m
        if dist is None and det.position_word() == "centre" and range_m is not None:
            dist = range_m
        if dist is not None:
            display = Detection(
                cls=det.cls,
                confidence=det.confidence,
                cx=det.cx,
                cy=det.cy,
                width=det.width,
                height=det.height,
                distance_m=dist,
                est_height_m=det.est_height_m,
            )
        else:
            display = det
        lines.append(f"  - {display.to_text()}")
    return "\n".join(lines)


def perceive(
    directive: str,
    telemetry: Telemetry | None,
    frame: np.ndarray | None,
    detector: Detector,
    context: str = "",
) -> Observation:
    """Pre-digest the world into one observation. Pure: no side effects, no LLM call."""
    dets = detector.detect(frame)
    range_m = telemetry.range.distance_m if telemetry and telemetry.range else None
    text = "\n".join(
        [
            _telemetry_text(telemetry),
            _detections_text(dets, range_m),
        ]
    )
    return Observation(
        text=text,
        directive=directive,
        context=context,
        raw_telemetry=telemetry,
        detections=dets,
    )


__all__ = [
    "Detection",
    "Detector",
    "FakeDetector",
    "Observation",
    "SimDetector",
    "perceive",
    "sim_item_to_detection",
]
