"""What the robot tells clients about itself. The UI builds its controls from this."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from lancelot_protocol.config import JointName, RobotConfig


class _Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, json_schema_serialization_defaults_required=True
    )


class DriveInventory(_Model):
    """The drive is fitted; speeds sent are scaled by `max_speed`."""

    max_speed: float


class JointInventory(_Model):
    """A fitted joint and the range a client may ask for."""

    name: JointName
    min_deg: float
    max_deg: float
    centre_deg: float
    inverted: bool


class VideoInventory(_Model):
    """Ports, not URLs: the client joins them to whatever host it reached the robot on."""

    path: str
    whep_port: int
    rtsp_port: int


class SensorsInventory(_Model):
    """Which sensors are fitted, and the obstacle stop distance (0 means off)."""

    range: bool
    line: bool
    obstacle_stop_m: float


class Inventory(_Model):
    """Everything fitted to the robot, as `GET /api/inventory` returns it."""

    name: str
    drive: DriveInventory | None
    joints: tuple[JointInventory, ...]
    video: VideoInventory | None
    deadman_seconds: float
    sensors: SensorsInventory


def inventory_from_config(config: RobotConfig) -> Inventory:
    """Describe the fitted parts for clients, leaving out pins and calibration."""
    joints = config.servos.joints if config.servos else ()
    return Inventory(
        name=config.name,
        drive=DriveInventory(max_speed=config.drive.max_speed) if config.drive else None,
        joints=tuple(
            JointInventory(
                name=j.name,
                min_deg=j.min_deg,
                max_deg=j.max_deg,
                centre_deg=j.centre_deg,
                inverted=j.inverted,
            )
            for j in joints
        ),
        video=(
            VideoInventory(
                path=config.camera.path,
                whep_port=config.camera.whep_port,
                rtsp_port=config.camera.rtsp_port,
            )
            if config.camera
            else None
        ),
        deadman_seconds=config.safety.deadman_seconds,
        sensors=SensorsInventory(
            range=config.range is not None,
            line=config.line is not None,
            obstacle_stop_m=config.safety.obstacle_stop_m if config.range else 0.0,
        ),
    )
