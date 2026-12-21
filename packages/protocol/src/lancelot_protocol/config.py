"""The `robot.toml` model: what is fitted to this robot, and how.

Every part is optional. A part that is absent is "not fitted", and the server, API and UI leave it
out. That is how a partly built robot (no arm, say) runs without special cases.
"""

from __future__ import annotations

from typing import Literal, NewType, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

JointName = NewType("JointName", str)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class MotorPins(_Strict):
    """BCM pin numbers for one L298 channel."""

    enable: int = Field(ge=0, le=27)
    forward: int = Field(ge=0, le=27)
    backward: int = Field(ge=0, le=27)


class DriveConfig(_Strict):
    """Two tracks on an L298 driver, speed set by PWM on each enable pin."""

    kind: Literal["l298"] = "l298"
    left: MotorPins
    right: MotorPins
    pwm_hz: int = Field(default=1000, ge=50, le=20000)
    max_speed: float = Field(
        default=0.6,
        gt=0,
        le=1,
        description="Cap on drive commands with tracks turning the same way.",
    )
    max_turn_speed: float = Field(
        default=1.0,
        gt=0,
        le=1,
        description=(
            "Cap when the tracks turn opposite ways (spinning on the spot). Skid-steer turns drag "
            "the tracks sideways and need more torque than rolling."
        ),
    )


class ServoJoint(_Strict):
    """One servo on the PCA9685, named, with calibrated limits and a slew rate."""

    name: JointName
    channel: int = Field(ge=0, le=15)
    min_deg: float = Field(ge=0, le=180)
    max_deg: float = Field(ge=0, le=180)
    centre_deg: float = Field(ge=0, le=180)
    min_pulse_us: int = Field(default=500, ge=300, le=1500)
    max_pulse_us: int = Field(default=2500, ge=1500, le=2700)
    max_deg_per_second: float = Field(default=90, gt=0, le=720)
    inverted: bool = Field(
        default=False,
        description=(
            "Servo degrees run against the joint's natural direction: higher degrees move towards "
            "the end marked `min` in the scan (for a tilt, down). Limits stay in servo degrees."
        ),
    )

    @model_validator(mode="after")
    def _limits_are_ordered(self) -> Self:
        if not self.min_deg <= self.centre_deg <= self.max_deg:
            raise ValueError(f"{self.name}: need min_deg <= centre_deg <= max_deg")
        return self


class ServoBoardConfig(_Strict):
    """The PCA9685 board and the joints wired to it. No joints means none fitted."""

    kind: Literal["pca9685"] = "pca9685"
    i2c_bus: int = 1
    address: int = Field(default=0x40, ge=0x03, le=0x77)
    frequency_hz: int = Field(default=50, ge=40, le=200)
    joints: tuple[ServoJoint, ...] = ()

    @model_validator(mode="after")
    def _joints_are_unique(self) -> Self:
        names = [joint.name for joint in self.joints]
        channels = [joint.channel for joint in self.joints]
        if len(set(names)) != len(names):
            raise ValueError("joint names must be unique")
        if len(set(channels)) != len(channels):
            raise ValueError("joint channels must be unique")
        return self


class CameraConfig(_Strict):
    """Video is served by mediamtx, not the robot app; this says where to find it."""

    device: str = "/dev/video0"
    width: int = Field(default=1280, ge=160, le=1920)
    height: int = Field(default=720, ge=120, le=1080)
    fps: int = Field(default=30, ge=5, le=30)
    bitrate_kbps: int = Field(default=2000, ge=250, le=8000)
    encoder: Literal["h264_v4l2m2m", "libx264"] = "h264_v4l2m2m"
    path: str = "cam"
    whep_port: int = 8889
    rtsp_port: int = 8554


class SafetyConfig(_Strict):
    """Timings the safety governor and server loops run to."""

    deadman_seconds: float = Field(default=0.3, gt=0, le=5)
    telemetry_hz: float = Field(default=10, gt=0, le=50)
    control_hz: float = Field(default=50, gt=0, le=200)


class RobotConfig(_Strict):
    """The whole `robot.toml`. Absent sections are parts that are not fitted."""

    name: str = "lancelot"
    drive: DriveConfig | None = None
    servos: ServoBoardConfig | None = None
    camera: CameraConfig | None = None
    safety: SafetyConfig = SafetyConfig()
