"""The simulated robot's physics and senses, as functions over a MuJoCo `Rig`.

Pure of threads and servers: the runner owns the MuJoCo state and calls these. Movement is
kinematic skid-steer, stopped at walls; the ultrasonic is a cone of rays like an HC-SR04;
detections are what a YOLO + size-estimator would report, computed from ground truth.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import mujoco
import numpy as np

from lancelot_sim.world import CAMERA_HEIGHT_M, CAMERA_HFOV_DEG, OBJECT_SPECS, RAY_GEOMGROUP

# How fast the tracks push the robot (m/s per unit speed).
TRACK_SPEED_SCALE = 0.5
# How fast the robot turns (rad/s per unit speed difference).
TURN_RATE_SCALE = 2.0
# Max ray-cast distance for the ultrasonic (m): the real sensor's useful range.
MAX_RANGE_M = 2.5
# Distance from the robot's centre to its nose; walls may not come closer.
ROBOT_NOSE_M = 0.17
# Half-angle of the ultrasonic cone (radians); an HC-SR04 measures about 15 degrees.
ULTRASONIC_HALF_CONE = 0.26
# The robot is 0.20 m wide. Forward clearance is three parallel rays straight ahead, from the
# centre line and each side (metres, left positive). Fanned rays used to count a wall beside the
# robot as if it were ahead (review 2026-12-21: 0.39 m short of the divider, 0.6 m off a side wall).
CLEARANCE_OFFSETS = (0.0, 0.1, -0.1)
# Half the camera's horizontal field of view.
CAMERA_HALF_HFOV = math.radians(CAMERA_HFOV_DEG) / 2
# Bearing beyond which a detection is 'left'/'right' rather than 'centre'.
CENTRE_BEARING = math.radians(8)
# Which geom groups rays can hit: not the overhead view's wall stubs.
_RAY_MASK = np.array(RAY_GEOMGROUP, dtype=np.uint8)


@dataclass(frozen=True)
class Rig:
    """The MuJoCo model and data, and which body is the robot.

    MuJoCo ships no type information, so its objects are Any.
    """

    model: Any
    data: Any
    body_id: int


@dataclass(frozen=True)
class Pose:
    """Where the robot is: metres and degrees (0 = +x, counter-clockwise)."""

    x: float
    y: float
    yaw_deg: float


@dataclass
class Patrol:
    """A scenario object pacing its waypoints.

    `target` is the waypoint it's heading for; `body_id` is its MuJoCo body, which owns all its
    geoms (mesh parts and proxy).
    """

    kind: str
    mocap_id: int
    body_id: int
    waypoints: tuple[tuple[float, float], ...]
    speed: float
    target: int = 0


@dataclass(frozen=True)
class Detection:
    """One detected person or dog, as the vision pipeline would report it."""

    cls: str
    est_height_m: float
    bearing_deg: float
    side: str
    distance_m: float
    conf: float


def robot_pose(rig: Rig) -> Pose:
    """The robot's ground-truth pose."""
    yaw = yaw_from_quat(rig.data.qpos[3:7])
    x, y = float(rig.data.qpos[0]), float(rig.data.qpos[1])
    return Pose(round(x, 3), round(y, 3), round(math.degrees(yaw), 1))


def cast(
    rig: Rig, max_distance: float, angle_offset: float = 0.0, *, lateral_m: float = 0.0
) -> float | None:
    """Ray-cast along the heading plus `angle_offset`, starting `lateral_m` to the robot's left.

    Returns metres to the first hit, or None if nothing is hit within `max_distance`.
    """
    heading = yaw_from_quat(rig.data.qpos[3:7])
    yaw = heading + angle_offset
    x = float(rig.data.qpos[0]) - math.sin(heading) * lateral_m
    y = float(rig.data.qpos[1]) + math.cos(heading) * lateral_m
    start = np.array([x, y, float(rig.data.qpos[2])])
    direction = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    geom = np.zeros(1, dtype=np.int32)
    dist = mujoco.mj_ray(rig.model, rig.data, start, direction, _RAY_MASK, True, rig.body_id, geom)
    return float(dist) if 0 <= dist <= max_distance else None


def ultrasonic(rig: Rig) -> float | None:
    """What the HC-SR04 reads: the nearest hit in a forward cone (centre and both edges)."""
    angles = (0.0, ULTRASONIC_HALF_CONE, -ULTRASONIC_HALF_CONE)
    hits = [d for a in angles if (d := cast(rig, MAX_RANGE_M, a)) is not None]
    return min(hits) if hits else None


def forward_clearance(rig: Rig) -> float:
    """Metres the robot's front edge can travel straight ahead before touching something."""
    hits = [d for lat in CLEARANCE_OFFSETS if (d := cast(rig, 5.0, lateral_m=lat)) is not None]
    return min(hits, default=5.0) - ROBOT_NOSE_M


def drive(rig: Rig, left: float, right: float, dt: float) -> None:
    """Move the robot for `dt` seconds at these track speeds (skid-steer, kinematic).

    Forward travel stops at walls (the nose may not pass one); turning on the spot is always
    allowed. Backward travel is unclamped: like the real robot, nothing senses behind it.
    """
    forward = (left + right) / 2 * TRACK_SPEED_SCALE
    turn = (right - left) / 2 * TURN_RATE_SCALE
    yaw = yaw_from_quat(rig.data.qpos[3:7])
    travel = forward * dt
    if travel > 0:
        travel = min(travel, max(0.0, forward_clearance(rig)))
    rig.data.qpos[0] += math.cos(yaw) * travel
    rig.data.qpos[1] += math.sin(yaw) * travel
    rig.data.qpos[3:7] = quat_from_yaw(yaw + turn * dt)
    mujoco.mj_forward(rig.model, rig.data)


def pace_patrols(rig: Rig, patrols: list[Patrol], dt: float) -> None:
    """Move every patrolling object `dt` seconds along its waypoint loop."""
    moved = [_pace(rig, p, dt) for p in patrols if len(p.waypoints) >= 2]
    if moved:
        mujoco.mj_forward(rig.model, rig.data)


def _pace(rig: Rig, patrol: Patrol, dt: float) -> bool:
    pos = rig.data.mocap_pos[patrol.mocap_id]
    tx, ty = patrol.waypoints[patrol.target]
    dx, dy = tx - pos[0], ty - pos[1]
    remaining = math.hypot(dx, dy)
    step = patrol.speed * dt
    if remaining <= step:
        pos[0], pos[1] = tx, ty
        patrol.target = (patrol.target + 1) % len(patrol.waypoints)
    else:
        pos[0] += dx / remaining * step
        pos[1] += dy / remaining * step
    if remaining > 1e-6:  # face the direction of travel
        rig.data.mocap_quat[patrol.mocap_id] = quat_from_yaw(math.atan2(dy, dx))
    return True


def detections(rig: Rig, patrols: list[Patrol]) -> list[Detection]:
    """People and dogs the camera can see: in frame and not hidden, nearest first."""
    pose = robot_pose(rig)
    found = [d for p in patrols if (d := _detect(rig, pose, p)) is not None]
    return sorted(found, key=lambda d: d.distance_m)


def _detect(rig: Rig, pose: Pose, patrol: Patrol) -> Detection | None:
    target = rig.data.mocap_pos[patrol.mocap_id]
    dx, dy = float(target[0]) - pose.x, float(target[1]) - pose.y
    distance = math.hypot(dx, dy)
    bearing = wrap(math.atan2(dy, dx) - math.radians(pose.yaw_deg))
    if distance < 1e-6 or abs(bearing) > CAMERA_HALF_HFOV:
        return None
    if _occluded(rig, pose, patrol, float(target[2])):
        return None
    return Detection(
        cls="person" if patrol.kind in ("adult", "child") else "dog",
        est_height_m=round(OBJECT_SPECS[patrol.kind].height, 2),
        bearing_deg=round(math.degrees(bearing), 1),
        side=_side(bearing),
        distance_m=round(distance, 2),
        conf=round(min(0.95, max(0.5, 1.0 - distance * 0.08)), 2),
    )


def _side(bearing: float) -> str:
    if bearing > CENTRE_BEARING:
        return "left"
    return "right" if bearing < -CENTRE_BEARING else "centre"


def _occluded(rig: Rig, pose: Pose, patrol: Patrol, target_z: float) -> bool:
    """Is something other than the object itself between the camera and its middle?

    Aiming at the object's middle (not level) matters: an adult behind a low chair is still
    visible above it. A hit on any geom of the object's own body means it's in view; the dog
    used to count as hidden behind its own box (review 2026-12-21).
    """
    target = rig.data.mocap_pos[patrol.mocap_id]
    offset = np.array(
        [float(target[0]) - pose.x, float(target[1]) - pose.y, target_z - CAMERA_HEIGHT_M]
    )
    norm = float(np.linalg.norm(offset))
    start = np.array([pose.x, pose.y, CAMERA_HEIGHT_M])
    geom = np.zeros(1, dtype=np.int32)
    hit = mujoco.mj_ray(
        rig.model, rig.data, start, offset / norm, _RAY_MASK, True, rig.body_id, geom
    )
    return bool(0 <= hit < norm and int(rig.model.geom_bodyid[int(geom[0])]) != patrol.body_id)


def yaw_from_quat(quat: Any) -> float:  # Any: a MuJoCo array slice (w, x, y, z)
    """Heading from a MuJoCo quaternion (w, x, y, z)."""
    w, x, y, z = (float(v) for v in quat)
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def quat_from_yaw(yaw: float) -> np.ndarray:
    """A MuJoCo quaternion (w, x, y, z) for a heading."""
    return np.array([math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)])


def wrap(angle: float) -> float:
    """An angle in radians, wrapped to (-pi, pi]."""
    return math.atan2(math.sin(angle), math.cos(angle))
