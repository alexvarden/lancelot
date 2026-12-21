"""The control loop against the fake hardware, at the 50 Hz the server runs it."""

from __future__ import annotations

from pathlib import Path

from lancelot_protocol.messages import Drive, TrackSpeeds
from lancelot_robot.control import ControlLoop
from lancelot_robot.hal.fake import FakeDrive, build_fake_hardware
from lancelot_robot.safety import ClientId, SafetyGovernor
from lancelot_robot.sensors import RangeFilter
from lancelot_robot.settings import load_robot_config

DEV_CONFIG = Path(__file__).parents[3] / "config" / "robot.dev.toml"
ALICE = ClientId("alice")


class SteppedClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_hardware_stops_within_deadman_after_commands_cease() -> None:
    config = load_robot_config(DEV_CONFIG)
    clock = SteppedClock()
    hardware = build_fake_hardware(config, clock)
    governor = SafetyGovernor(config, clock())
    # The dev config has a range sensor; feed it as the server does, or the obstacle stop
    # (rightly) blocks forward for lack of a reading.
    loop = ControlLoop(governor, hardware, RangeFilter(0.5, 1.0))
    governor.acquire(ALICE)
    governor.drive(ALICE, Drive(left=1, right=1), now_seconds=0.0)
    last_command_at = 0.0

    for tick in range(1, 50):  # one second at 50 Hz, no further commands
        clock.now = tick * 0.02
        loop.step(clock.now)

    assert isinstance(hardware.drive, FakeDrive)
    stops = [r for r in hardware.drive.history if r.speeds == TrackSpeeds(left=0, right=0)]
    stop_delay = stops[0].at_seconds - last_command_at
    assert 0.25 <= stop_delay <= 0.35, stop_delay


def test_unchanged_outputs_are_not_rewritten() -> None:
    config = load_robot_config(DEV_CONFIG)
    clock = SteppedClock()
    hardware = build_fake_hardware(config, clock)
    loop = ControlLoop(SafetyGovernor(config, 0.0), hardware)
    for tick in range(10):
        loop.step(tick * 0.02)
    assert isinstance(hardware.drive, FakeDrive)
    assert len(hardware.drive.history) == 1
