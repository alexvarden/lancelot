"""In-memory hardware that records every call with the time it happened.

Tests assert on the record; `make dev` uses it so the whole stack runs on the Mac.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from lancelot_protocol.config import JointName, RobotConfig
from lancelot_protocol.messages import TrackSpeeds

from lancelot_robot.hal.ports import Hardware

Clock = Callable[[], float]


@dataclass(frozen=True)
class DriveRecord:
    """One drive write, with the clock time it happened."""

    at_seconds: float
    speeds: TrackSpeeds


@dataclass(frozen=True)
class ServoRecord:
    """One servo write, with the clock time it happened."""

    at_seconds: float
    joint: JointName
    deg: float


@dataclass
class FakeDrive:
    """Drive motors that only record what they were told."""

    clock: Clock
    history: list[DriveRecord] = field(default_factory=list)
    closed: bool = False

    def set_speeds(self, speeds: TrackSpeeds) -> None:
        """Record the speeds."""
        self.history.append(DriveRecord(self.clock(), speeds))

    def close(self) -> None:
        """Record a stop, as the real driver would do."""
        self.set_speeds(TrackSpeeds(left=0, right=0))
        self.closed = True


@dataclass
class FakeServos:
    """Servos that only record what they were told."""

    clock: Clock
    history: list[ServoRecord] = field(default_factory=list)
    closed: bool = False

    def set_angle(self, joint: JointName, deg: float) -> None:
        """Record the angle."""
        self.history.append(ServoRecord(self.clock(), joint, deg))

    def close(self) -> None:
        """Mark the servos closed."""
        self.closed = True


def build_fake_hardware(config: RobotConfig, clock: Clock) -> Hardware:
    """Build a fake for each part the config says is fitted."""
    return Hardware(
        drive=FakeDrive(clock) if config.drive else None,
        servos=FakeServos(clock) if config.servos else None,
    )
