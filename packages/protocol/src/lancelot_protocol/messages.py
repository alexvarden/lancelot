"""WebSocket messages between a client (browser, script) and the robot.

Each direction is a discriminated union on `type`, so both ends parse one message into one model.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from lancelot_protocol.config import JointName

Speed = Annotated[float, Field(ge=-1, le=1)]


class _Message(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, json_schema_serialization_defaults_required=True
    )


# --- client -> robot -------------------------------------------------------------------------


class Acquire(_Message):
    """Ask for the control lease. Only the lease holder may move the robot."""

    type: Literal["acquire"] = "acquire"


class Release(_Message):
    """Give up the control lease; the robot stops."""

    type: Literal["release"] = "release"


class Drive(_Message):
    """Track speeds, -1..1. Expires after the deadman time unless repeated."""

    type: Literal["drive"] = "drive"
    left: Speed
    right: Speed


class Move(_Message):
    """Forward (+) / back (-) and turn right (+) / left (-), each -1..1.

    The robot mixes these into track speeds with its own caps (plan 0005), so a joystick and a
    script send the same simple command. Expires after the deadman time unless repeated.
    """

    type: Literal["move"] = "move"
    forward: Speed
    turn: Speed


class MoveJoint(_Message):
    """Set a joint's target angle. The robot clamps it and slews towards it."""

    type: Literal["joint"] = "joint"
    name: JointName
    deg: float


class EStop(_Message):
    """Stop everything and latch. Any client may send it, lease or not."""

    type: Literal["estop"] = "estop"


class ClearEStop(_Message):
    """Clear a latched e-stop. Only the lease holder, or anyone when no one holds it."""

    type: Literal["clear_estop"] = "clear_estop"


class Ping(_Message):
    """Answered at once with a `pong` carrying the same id: the client times the round trip."""

    type: Literal["ping"] = "ping"
    id: int


ClientMessage = Annotated[
    Acquire | Release | Drive | Move | MoveJoint | EStop | ClearEStop | Ping,
    Field(discriminator="type"),
]
client_message_adapter: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)


# --- robot -> client -------------------------------------------------------------------------


class LeaseHolder(StrEnum):
    """Who holds the control lease, from the receiving client's point of view."""

    NONE = "none"
    YOU = "you"
    OTHER = "other"


class TrackSpeeds(_Message):
    """Speed of each track, -1..1, after the speed cap."""

    left: Speed
    right: Speed


class PowerStatus(_Message):
    """The Pi's own power flags, the only power reading this robot has.

    The green HAT can't measure the batteries, but it feeds the Pi from them, so a sagging or flat
    battery shows up here as under-voltage.
    """

    under_voltage_now: bool
    throttled_now: bool
    under_voltage_since_boot: bool
    throttled_since_boot: bool


class VideoStats(_Message):
    """The video service as the robot sees it (from mediamtx)."""

    bitrate_kbps: float
    viewers: int


class RangeReading(_Message):
    """Distance ahead (median of recent readings, for display); None when there's no reading."""

    distance_m: float | None


class LineReading(_Message):
    """True where that sensor is over a line."""

    left: bool
    middle: bool
    right: bool


class ObstacleReason(StrEnum):
    NEAR = "near"
    NO_READING = "no_reading"


class Telemetry(_Message):
    """Robot state, sent to every client at `telemetry_hz`."""

    type: Literal["telemetry"] = "telemetry"
    seq: int
    lease: LeaseHolder
    estop: bool
    drive: TrackSpeeds | None
    joints: dict[str, float]
    cpu_temp_c: float | None
    power: PowerStatus | None = None
    video: VideoStats | None = None
    range: RangeReading | None = None
    line: LineReading | None = None
    obstacle: ObstacleReason | None = None


class EventCode(StrEnum):
    """Why a command was accepted or refused, or what changed."""

    LEASE_GRANTED = "lease_granted"
    LEASE_REFUSED = "lease_refused"
    LEASE_RELEASED = "lease_released"
    NOT_LEASE_HOLDER = "not_lease_holder"
    ESTOP_ACTIVE = "estop_active"
    ESTOP_SET = "estop_set"
    ESTOP_CLEARED = "estop_cleared"
    UNKNOWN_JOINT = "unknown_joint"
    NOT_FITTED = "not_fitted"
    BAD_MESSAGE = "bad_message"
    OBSTACLE_STOP = "obstacle_stop"
    OBSTACLE_CLEAR = "obstacle_clear"


class Event(_Message):
    """A reply to one command, or a state change worth showing."""

    type: Literal["event"] = "event"
    code: EventCode
    detail: str = ""


class Pong(_Message):
    type: Literal["pong"] = "pong"
    id: int


ServerMessage = Annotated[Telemetry | Event | Pong, Field(discriminator="type")]
server_message_adapter: TypeAdapter[ServerMessage] = TypeAdapter(ServerMessage)
