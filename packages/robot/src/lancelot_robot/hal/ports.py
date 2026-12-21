"""Hardware interfaces. Real drivers (plan 0003) and fakes both implement these."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from lancelot_protocol.config import JointName
from lancelot_protocol.messages import LineReading, TrackSpeeds


class DriveMotors(Protocol):
    """The two tracks."""

    def set_speeds(self, speeds: TrackSpeeds) -> None:
        """Drive both tracks at these speeds until told otherwise."""
        ...

    def close(self) -> None:
        """Stop the motors and release the pins."""
        ...


class ServoController(Protocol):
    """The servo board, addressed by joint name."""

    def set_angle(self, joint: JointName, deg: float) -> None:
        """Move a joint to an angle already checked by the governor."""
        ...

    def close(self) -> None:
        """Relax every servo (no holding torque) and release the bus."""
        ...


class RangeSensor(Protocol):
    """Distance ahead."""

    def read(self) -> float | None:
        """The latest distance in metres, or None if no echo came back (or readings stopped)."""
        ...

    def close(self) -> None:
        """Stop measuring and release the pins."""
        ...


class LineSensor(Protocol):
    """Three line sensors."""

    def read(self) -> LineReading:
        """Which sensors are over a line now."""
        ...

    def close(self) -> None:
        """Release the pins."""
        ...


@dataclass(frozen=True)
class Hardware:
    """The fitted parts. `None` means not fitted."""

    drive: DriveMotors | None
    servos: ServoController | None
    range: RangeSensor | None = None
    line: LineSensor | None = None

    def close(self) -> None:
        """Close every fitted part: motors stopped, servos relaxed."""
        if self.drive:
            self.drive.close()
        if self.servos:
            self.servos.close()
        if self.range:
            self.range.close()
        if self.line:
            self.line.close()
