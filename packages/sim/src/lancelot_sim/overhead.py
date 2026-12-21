"""The overhead view's 2D drawing: world-to-pixel mapping, a trail and a heading arrow.

Pure: takes an RGB frame and poses, returns a new frame. The camera sits at (1.5, 0, 6) looking
straight down with world +x to the right and +y up, so the floor maps linearly to pixels.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import cv2
import numpy as np

from lancelot_sim.physics import Pose

CAMERA_X_M = 1.5
CAMERA_Z_M = 6.0
FOVY_DEG = 50.0
FRAME_WIDTH_PX = 640
FRAME_HEIGHT_PX = 480
# Pixels per metre on the floor (z = 0).
PX_PER_M = (FRAME_HEIGHT_PX / 2) / math.tan(math.radians(FOVY_DEG) / 2) / CAMERA_Z_M

TRAIL_RGB = (255, 200, 0)
HEADING_RGB = (255, 40, 40)
ARROW_LENGTH_M = 0.45


def world_to_pixel(x: float, y: float) -> tuple[int, int]:
    """Pixel (column, row) of the floor point (x, y) in the overhead frame."""
    col = FRAME_WIDTH_PX / 2 + (x - CAMERA_X_M) * PX_PER_M
    row = FRAME_HEIGHT_PX / 2 - y * PX_PER_M
    return round(col), round(row)


def annotate(frame: np.ndarray, trail: Sequence[Pose], pose: Pose) -> np.ndarray:
    """A copy of `frame` with the trail as a thin line and a heading arrow from the robot."""
    out: np.ndarray = frame.copy()
    points = np.array([world_to_pixel(p.x, p.y) for p in trail], dtype=np.int32)
    if len(points) >= 2:
        cv2.polylines(out, [points.reshape(-1, 1, 2)], False, TRAIL_RGB, 1, cv2.LINE_AA)
    yaw = math.radians(pose.yaw_deg)
    start = world_to_pixel(pose.x, pose.y)
    end = world_to_pixel(
        pose.x + math.cos(yaw) * ARROW_LENGTH_M, pose.y + math.sin(yaw) * ARROW_LENGTH_M
    )
    cv2.arrowedLine(out, start, end, HEADING_RGB, 2, cv2.LINE_AA, tipLength=0.35)
    return out
