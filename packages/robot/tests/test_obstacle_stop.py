"""Plan 0007: the obstacle stop, from the filter through the governor to the hardware."""

from __future__ import annotations

import pytest
from lancelot_protocol.config import (
    DriveConfig,
    MotorPins,
    RangeConfig,
    RobotConfig,
    SafetyConfig,
)
from lancelot_protocol.messages import Drive, EventCode, Move, ObstacleReason, TrackSpeeds
from lancelot_robot.control import ControlLoop
from lancelot_robot.hal.fake import FakeDrive, FakeRange
from lancelot_robot.hal.ports import Hardware
from lancelot_robot.safety import ClientId, SafetyGovernor
from lancelot_robot.sensors import RangeFilter

ALICE = ClientId("alice")
STOPPED = TrackSpeeds(left=0, right=0)

# Alex's hand at about 70-78 cm on 2026-12-21, read every 0.1 s: the sensor kept dropping to the
# far wall (~243 cm) for single readings. Values in cm; None never appeared but is tested below.
REAL_HAND_READINGS_CM = [74, 243, 70, 242, 70, 68, 76, 69, 243, 72, 75, 73, 75, 243, 77, 242]


def _config(stop_m: float = 0.15, fitted: bool = True) -> RobotConfig:
    return RobotConfig(
        drive=DriveConfig(
            left=MotorPins(enable=17, forward=27, backward=18),
            right=MotorPins(enable=4, forward=15, backward=14),
            max_speed=0.5,
        ),
        range=RangeConfig(trigger=11, echo=8) if fitted else None,
        safety=SafetyConfig(obstacle_stop_m=stop_m),
    )


def _driving(config: RobotConfig, nearest_m: float | None) -> SafetyGovernor:
    governor = SafetyGovernor(config, now_seconds=0.0)
    governor.acquire(ALICE)
    governor.observe_range(nearest_m)
    return governor


# --- the filter, on real readings ---------------------------------------------------------------


def test_dropouts_never_make_the_nearest_reading_look_far() -> None:
    f = RangeFilter(window_seconds=0.5, timeout_seconds=1.0)
    nearest = []
    for i, cm in enumerate(REAL_HAND_READINGS_CM):
        f.add(i * 0.1, cm / 100)
        if i >= 2:
            nearest.append(f.nearest(i * 0.1))
    assert all(n is not None and n < 0.80 for n in nearest), nearest


def test_display_median_hides_dropouts() -> None:
    f = RangeFilter(window_seconds=0.5, timeout_seconds=1.0)
    for i, cm in enumerate(REAL_HAND_READINGS_CM):
        f.add(i * 0.1, cm / 100)
    shown = f.display(1.5)
    assert shown is not None
    assert 0.70 <= shown <= 0.78


def test_no_valid_reading_for_the_timeout_means_unknown() -> None:
    f = RangeFilter(window_seconds=0.5, timeout_seconds=1.0)
    f.add(0.0, 0.5)
    for i in range(1, 12):
        f.add(i * 0.1, None)
    assert f.nearest(0.9) == 0.5
    assert f.nearest(1.1) is None
    assert f.display(1.1) is None


def test_the_nearest_reading_leaves_the_window() -> None:
    f = RangeFilter(window_seconds=0.5, timeout_seconds=1.0)
    f.add(0.0, 0.10)
    f.add(0.3, 1.0)
    f.add(0.6, 1.0)
    assert f.nearest(0.4) == 0.10
    assert f.nearest(0.6) == 1.0  # 0.10 was 0.6 s ago: released half a second after it went


# --- the governor ----------------------------------------------------------------------------


def test_near_obstacle_removes_forward_motion() -> None:
    governor = _driving(_config(), nearest_m=0.10)
    governor.move(ALICE, Move(forward=1, turn=0), now_seconds=0.0)
    outputs = governor.tick(0.01)
    assert outputs.drive == STOPPED
    assert outputs.obstacle is ObstacleReason.NEAR


def test_reversing_and_spinning_still_work_when_blocked() -> None:
    governor = _driving(_config(), nearest_m=0.10)
    governor.move(ALICE, Move(forward=-1, turn=0), now_seconds=0.0)
    assert governor.tick(0.01).drive == TrackSpeeds(left=-0.5, right=-0.5)
    governor.move(ALICE, Move(forward=0, turn=1), now_seconds=0.02)
    assert governor.tick(0.03).drive == TrackSpeeds(left=1, right=-1)


def test_a_forward_curve_keeps_only_its_turn() -> None:
    # forward 1 + turn 1 mixes to (0.75, 0) (see test_safety); forward part removed -> spin 0.375.
    governor = _driving(_config(), nearest_m=0.10)
    governor.move(ALICE, Move(forward=1, turn=1), now_seconds=0.0)
    assert governor.tick(0.01).drive == TrackSpeeds(left=0.375, right=-0.375)


def test_obstacle_appearing_stops_a_robot_already_driving() -> None:
    governor = _driving(_config(), nearest_m=1.0)
    governor.drive(ALICE, Drive(left=1, right=1), now_seconds=0.0)
    assert governor.tick(0.01).drive == TrackSpeeds(left=0.5, right=0.5)
    governor.observe_range(0.12)
    assert governor.tick(0.02).drive == STOPPED  # no new command needed


def test_no_reading_fails_safe() -> None:
    governor = _driving(_config(), nearest_m=None)
    governor.move(ALICE, Move(forward=1, turn=0), now_seconds=0.0)
    outputs = governor.tick(0.01)
    assert outputs.drive == STOPPED
    assert outputs.obstacle is ObstacleReason.NO_READING


@pytest.mark.parametrize(("stop_m", "fitted"), [(0.0, True), (0.15, False)])
def test_stop_off_or_no_sensor_never_blocks(stop_m: float, fitted: bool) -> None:
    governor = _driving(_config(stop_m=stop_m, fitted=fitted), nearest_m=None)
    governor.move(ALICE, Move(forward=1, turn=0), now_seconds=0.0)
    outputs = governor.tick(0.01)
    assert outputs.drive == TrackSpeeds(left=0.5, right=0.5)
    assert outputs.obstacle is None


def test_events_fire_on_stop_and_clear_only() -> None:
    governor = _driving(_config(), nearest_m=1.0)
    assert governor.tick(0.01).events == ()
    governor.observe_range(0.1)
    assert governor.tick(0.02).events == (EventCode.OBSTACLE_STOP,)
    assert governor.tick(0.03).events == ()
    governor.observe_range(None)  # still blocked, for another reason: no new stop event
    assert governor.tick(0.04).events == ()
    governor.observe_range(0.5)
    assert governor.tick(0.05).events == (EventCode.OBSTACLE_CLEAR,)


# --- through the control loop, with the fake sensor --------------------------------------------


class SteppedClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_control_loop_stops_the_tracks_when_a_hand_comes_close() -> None:
    config = _config()
    clock = SteppedClock()
    drive = FakeDrive(clock)
    sensor = FakeRange(clock, script=[(0.0, 1.0), (0.5, 0.10)])
    hardware = Hardware(drive=drive, servos=None, range=sensor)
    governor = SafetyGovernor(config, 0.0)
    loop = ControlLoop(governor, hardware, RangeFilter(0.5, 1.0))
    governor.acquire(ALICE)
    for tick in range(50):  # one second at 50 Hz, driving forward the whole time
        clock.now = tick * 0.02
        governor.drive(ALICE, Drive(left=1, right=1), clock.now)
        loop.step(clock.now)
    assert drive.history[-1].speeds == STOPPED
    stopped_at = next(
        r.at_seconds for r in drive.history if r.speeds == STOPPED and r.at_seconds > 0
    )
    assert 0.5 <= stopped_at <= 0.52
    assert loop.take_events() == [EventCode.OBSTACLE_STOP]
