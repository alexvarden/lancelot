"""The sim thread: the only code that touches MuJoCo state.

Steps physics at 50 Hz, reads the ultrasonic every step, and renders the cameras and computes
detections at 10 Hz, all into a cache. Everything else (the robot server's control loop, the
viewer endpoints) only reads the cache or sets track speeds, under a lock. Rendering used to run
inside the server's event loop, where it delayed the safety loop by ~10 ms per frame.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import cv2
import mujoco
import numpy as np

from lancelot_sim import physics
from lancelot_sim.camera import camera_effects
from lancelot_sim.overhead import annotate
from lancelot_sim.physics import Detection, Patrol, Pose, Rig
from lancelot_sim.world import (
    CAMERA_HEIGHT_PX,
    CAMERA_WIDTH_PX,
    OVERHEAD_VIEW_GROUPS,
    ROBOT_VIEW_GROUPS,
    Scenario,
    build_world_xml,
)

STEP_SECONDS = 0.02
SENSE_EVERY_STEPS = 5  # cameras and detections at 10 Hz
MAX_DT = 0.1
CAMERAS = {  # name: (width, height)
    "robot_cam": (CAMERA_WIDTH_PX, CAMERA_HEIGHT_PX),
    "overhead": (640, 480),
}
NOISE_SEED = 20261221  # fixed, so a run's camera noise is reproducible
JPEG_QUALITY = 70  # a cheap webcam's compression
TRAIL_SECONDS = 60
TRAIL_LENGTH = TRAIL_SECONDS * 10  # one pose per camera frame (10 Hz)
VIEW_GROUPS = {"robot_cam": ROBOT_VIEW_GROUPS, "overhead": OVERHEAD_VIEW_GROUPS}


@dataclass
class Snapshot:
    """What the sim thread last computed. Replaced whole, never changed after publishing."""

    pose: Pose
    range_m: float | None
    detections: tuple[Detection, ...] = ()
    robot_jpeg: bytes | None = None
    overhead_jpeg: bytes | None = None


@dataclass
class SimWorld:
    """A loaded scenario: the MuJoCo rig and the patrolling objects."""

    scenario: Scenario
    rig: Rig
    patrols: list[Patrol] = field(default_factory=list)

    @classmethod
    def load(cls, scenario: Scenario) -> SimWorld:
        """Build the world for a scenario."""
        model = mujoco.MjModel.from_xml_string(build_world_xml(scenario))
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
        body_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "robot")
        patrols = []
        for i, obj in enumerate(scenario.objects):
            body = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, f"obj_{obj.kind}_{i}")
            mocap_id = int(model.body_mocapid[body])
            patrols.append(Patrol(obj.kind, mocap_id, body, obj.patrol, obj.speed))
        return cls(scenario, Rig(model, data, body_id), patrols)

    def advance(self, left: float, right: float, dt: float) -> None:
        """Move the robot and the patrolling objects by `dt` seconds."""
        physics.drive(self.rig, left, right, dt)
        physics.pace_patrols(self.rig, self.patrols, dt)

    def sense(self) -> tuple[Pose, float | None]:
        """Ground-truth pose and the ultrasonic reading now."""
        return physics.robot_pose(self.rig), physics.ultrasonic(self.rig)

    def look(self) -> tuple[Detection, ...]:
        """What a detector would report now."""
        return tuple(physics.detections(self.rig, self.patrols))


class SimRunner(threading.Thread):
    """Owns a `SimWorld` and advances it in real time on its own thread."""

    def __init__(
        self,
        world: SimWorld,
        clock: Callable[[], float] = time.monotonic,
        *,
        render: bool = True,  # False: no cameras, so no GL (tests, headless CI)
    ) -> None:
        super().__init__(name="lancelot-sim", daemon=True)
        self.world = world
        self._clock = clock
        self._lock = threading.Lock()
        self._speeds = (0.0, 0.0)
        pose, range_m = world.sense()
        self._snapshot = Snapshot(pose=pose, range_m=range_m)
        self._render = render
        self._noise = np.random.default_rng(NOISE_SEED)
        self._renderers: dict[str, Any] = {}  # Any: mujoco.Renderer, untyped
        self.trail: deque[Pose] = deque(maxlen=TRAIL_LENGTH)
        self._stop_event = threading.Event()
        self.ready = threading.Event()

    def set_speeds(self, left: float, right: float) -> None:
        """Track speeds for the next steps (called from the robot server's control loop)."""
        with self._lock:
            self._speeds = (left, right)

    @property
    def snapshot(self) -> Snapshot:
        """The latest published sensor and camera state."""
        with self._lock:
            return self._snapshot

    def stop(self) -> None:
        """Stop stepping; the thread exits within one step."""
        self._stop_event.set()

    def step(self, dt: float, sense_cameras: bool) -> None:
        """One physics step and a fresh snapshot. Public so tests can step without the thread."""
        with self._lock:
            left, right = self._speeds
        self.world.advance(left, right, dt)
        pose, range_m = self.world.sense()
        previous = self.snapshot
        snapshot = Snapshot(
            pose, range_m, previous.detections, previous.robot_jpeg, previous.overhead_jpeg
        )
        if sense_cameras:
            snapshot.detections = self.world.look()
            self.trail.append(pose)
            if self._renderers:
                snapshot.robot_jpeg = self._jpeg("robot_cam")
                snapshot.overhead_jpeg = self._jpeg("overhead")
        with self._lock:
            self._snapshot = snapshot

    def run(self) -> None:
        """Real-time loop. Renderers are created here, in the thread that uses them."""
        if self._render:
            self._renderers = {
                name: mujoco.Renderer(self.world.rig.model, height=height, width=width)
                for name, (width, height) in CAMERAS.items()
            }
        last = self._clock()
        steps = 0
        while not self._stop_event.is_set():
            now = self._clock()
            self.step(min(now - last, MAX_DT), sense_cameras=steps % SENSE_EVERY_STEPS == 0)
            last = now
            steps += 1
            self.ready.set()
            self._stop_event.wait(max(0.0, STEP_SECONDS - (self._clock() - now)))

    def _jpeg(self, camera: str) -> bytes | None:
        renderer = self._renderers[camera]
        option = mujoco.MjvOption()
        option.geomgroup[:] = VIEW_GROUPS[camera]
        renderer.update_scene(self.world.rig.data, camera=camera, scene_option=option)
        rgb: np.ndarray = renderer.render()
        if camera == "robot_cam":
            rgb = camera_effects(rgb, self._noise)
        else:  # the overhead view is for watching, not a sensor
            rgb = annotate(rgb, tuple(self.trail), self.trail[-1])
        quality = JPEG_QUALITY if camera == "robot_cam" else 95
        # MuJoCo renders RGB; OpenCV encodes from BGR.
        ok, buf = cv2.imencode(
            ".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality]
        )
        return buf.tobytes() if ok else None
