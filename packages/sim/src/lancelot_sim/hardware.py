"""The robot's hardware ports, backed by the sim thread.

Each call only touches the runner's cache or its target speeds, so the server's control loop
never waits on physics or rendering.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from lancelot_protocol.config import JointName, RobotConfig
from lancelot_protocol.messages import LineReading, TrackSpeeds
from lancelot_robot.hal.ports import Hardware

from lancelot_sim.runner import SimRunner


@dataclass
class SimDrive:
    """Track speeds go straight to the sim thread."""

    runner: SimRunner

    def set_speeds(self, speeds: TrackSpeeds) -> None:
        """Drive the simulated tracks."""
        self.runner.set_speeds(speeds.left, speeds.right)

    def close(self) -> None:
        """Stop the tracks."""
        self.runner.set_speeds(0.0, 0.0)


@dataclass
class SimRange:
    """The ultrasonic: the sim thread's latest cone reading."""

    runner: SimRunner

    def read(self) -> float | None:
        """Metres to the nearest hit, or None for no echo."""
        return self.runner.snapshot.range_m

    def close(self) -> None:
        """Nothing to release."""


@dataclass
class SimServos:
    """Servo angles are recorded; the sim camera doesn't tilt yet."""

    angles: dict[str, float] = field(default_factory=dict)

    def set_angle(self, joint: JointName, deg: float) -> None:
        """Record the angle."""
        self.angles[str(joint)] = deg

    def close(self) -> None:
        """Nothing to release."""


class SimLine:
    """No lines on the sim floor yet."""

    def read(self) -> LineReading:
        """Never over a line."""
        return LineReading(left=False, middle=False, right=False)

    def close(self) -> None:
        """Nothing to release."""


def sim_hardware(config: RobotConfig, runner: SimRunner) -> Hardware:
    """The parts `robot.toml` lists, simulated."""
    return Hardware(
        drive=SimDrive(runner) if config.drive else None,
        servos=SimServos() if config.servos else None,
        range=SimRange(runner) if config.range else None,
        line=SimLine() if config.line else None,
    )
