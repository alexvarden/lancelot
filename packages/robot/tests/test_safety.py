from __future__ import annotations

import pytest
from lancelot_protocol.config import (
    DriveConfig,
    JointName,
    MotorPins,
    RobotConfig,
    ServoBoardConfig,
    ServoJoint,
)
from lancelot_protocol.messages import (
    Drive,
    EventCode,
    LeaseHolder,
    Move,
    MoveJoint,
    TrackSpeeds,
)
from lancelot_robot.safety import ClientId, SafetyGovernor

ALICE = ClientId("alice")
BOB = ClientId("bob")
TILT = JointName("cam_tilt")


def _config(max_speed: float = 0.5) -> RobotConfig:
    return RobotConfig(
        drive=DriveConfig(
            left=MotorPins(enable=17, forward=18, backward=27),
            right=MotorPins(enable=4, forward=14, backward=15),
            max_speed=max_speed,
        ),
        servos=ServoBoardConfig(
            joints=(
                ServoJoint(
                    name=TILT,
                    channel=11,
                    min_deg=60,
                    max_deg=140,
                    centre_deg=90,
                    max_deg_per_second=100,
                ),
            )
        ),
    )


def _leased(config: RobotConfig | None = None) -> SafetyGovernor:
    governor = SafetyGovernor(config or _config(), now_seconds=0.0)
    governor.acquire(ALICE)
    return governor


def test_drive_is_capped_by_max_speed() -> None:
    governor = _leased(_config(max_speed=0.5))
    governor.drive(ALICE, Drive(left=1, right=0.5), now_seconds=0.0)
    assert governor.tick(0.01).drive == TrackSpeeds(left=0.5, right=0.25)


def test_spin_turn_uses_its_own_cap() -> None:
    # Straight is capped at max_speed (0.5 here); opposite-direction tracks get max_turn_speed.
    governor = _leased(_config(max_speed=0.5))
    governor.drive(ALICE, Drive(left=-1, right=1), now_seconds=0.0)
    assert governor.tick(0.01).drive == TrackSpeeds(left=-1, right=1)
    governor.drive(ALICE, Drive(left=1, right=0.5), now_seconds=0.02)
    assert governor.tick(0.03).drive == TrackSpeeds(left=0.5, right=0.25)


def test_move_straight_uses_max_speed() -> None:
    governor = _leased(_config(max_speed=0.5))
    governor.move(ALICE, Move(forward=1, turn=0), now_seconds=0.0)
    assert governor.tick(0.01).drive == TrackSpeeds(left=0.5, right=0.5)


def test_move_turn_on_the_spot_uses_turn_cap() -> None:
    # Turn right: left track forward, right track back, at max_turn_speed (default 1.0).
    governor = _leased(_config(max_speed=0.5))
    governor.move(ALICE, Move(forward=0, turn=1), now_seconds=0.0)
    assert governor.tick(0.01).drive == TrackSpeeds(left=1, right=-1)


def test_move_diagonal_blends_caps_and_stays_in_range() -> None:
    # forward 1 + turn 1: mix (2, 0) -> scaled (1, 0); half the effort is turn, so cap is
    # 0.5 + (1.0 - 0.5) * 0.5 = 0.75. Worked by hand.
    governor = _leased(_config(max_speed=0.5))
    governor.move(ALICE, Move(forward=1, turn=1), now_seconds=0.0)
    assert governor.tick(0.01).drive == TrackSpeeds(left=0.75, right=0)


def test_move_obeys_lease_estop_and_deadman() -> None:
    governor = _leased()
    assert governor.move(BOB, Move(forward=1, turn=0), 0.0).code is EventCode.NOT_LEASE_HOLDER
    governor.move(ALICE, Move(forward=1, turn=0), now_seconds=1.0)
    assert governor.tick(1.31).drive == TrackSpeeds(left=0, right=0)
    governor.estop()
    assert governor.move(ALICE, Move(forward=1, turn=0), 1.4).code is EventCode.ESTOP_ACTIVE


def test_drive_stops_once_deadman_expires() -> None:
    governor = _leased()
    governor.drive(ALICE, Drive(left=1, right=1), now_seconds=1.0)
    assert governor.tick(1.29).drive == TrackSpeeds(left=0.5, right=0.5)
    assert governor.tick(1.31).drive == TrackSpeeds(left=0, right=0)


def test_repeated_drive_commands_keep_moving() -> None:
    governor = _leased()
    for step in range(10):
        now = step * 0.2
        governor.drive(ALICE, Drive(left=1, right=1), now_seconds=now)
        assert governor.tick(now + 0.1).drive == TrackSpeeds(left=0.5, right=0.5)


def test_only_lease_holder_may_drive() -> None:
    governor = _leased()
    decision = governor.drive(BOB, Drive(left=1, right=1), now_seconds=0.0)
    assert decision.code is EventCode.NOT_LEASE_HOLDER
    assert governor.tick(0.01).drive == TrackSpeeds(left=0, right=0)


def test_second_client_cannot_take_held_lease() -> None:
    governor = _leased()
    assert governor.acquire(BOB).code is EventCode.LEASE_REFUSED
    assert governor.lease_for(BOB) is LeaseHolder.OTHER
    assert governor.lease_for(ALICE) is LeaseHolder.YOU


def test_disconnect_frees_lease_and_stops() -> None:
    governor = _leased()
    governor.drive(ALICE, Drive(left=1, right=1), now_seconds=0.0)
    governor.disconnect(ALICE)
    assert governor.tick(0.01).drive == TrackSpeeds(left=0, right=0)
    assert governor.acquire(BOB).accepted


def test_estop_latches_until_cleared() -> None:
    governor = _leased()
    governor.drive(ALICE, Drive(left=1, right=1), now_seconds=0.0)
    governor.estop()
    assert governor.tick(0.01).drive == TrackSpeeds(left=0, right=0)
    refused = governor.drive(ALICE, Drive(left=1, right=1), now_seconds=0.02)
    assert refused.code is EventCode.ESTOP_ACTIVE
    governor.clear_estop(ALICE)
    assert governor.drive(ALICE, Drive(left=1, right=1), now_seconds=0.03).accepted


def test_any_client_may_estop_but_only_holder_clears() -> None:
    governor = _leased()
    assert governor.estop().accepted
    assert governor.clear_estop(BOB).code is EventCode.NOT_LEASE_HOLDER
    assert governor.estop_active


def test_joint_target_is_clamped_to_limits() -> None:
    governor = _leased()
    governor.move_joint(ALICE, MoveJoint(name=TILT, deg=10))
    assert governor.tick(10.0).joints[TILT] == 60


def test_joint_slews_at_max_rate() -> None:
    governor = _leased()
    governor.move_joint(ALICE, MoveJoint(name=TILT, deg=140))
    # 100 deg/s from centre 90: 0.2 s -> 110, then reaches 140 at 0.5 s and holds.
    assert governor.tick(0.2).joints[TILT] == pytest.approx(110)
    assert governor.tick(0.6).joints[TILT] == 140


def test_estop_freezes_joints_where_they_are() -> None:
    governor = _leased()
    governor.move_joint(ALICE, MoveJoint(name=TILT, deg=140))
    governor.tick(0.2)
    governor.estop()
    assert governor.tick(1.0).joints[TILT] == pytest.approx(110)


def test_unknown_joint_is_refused() -> None:
    governor = _leased()
    decision = governor.move_joint(ALICE, MoveJoint(name=JointName("arm_lift"), deg=10))
    assert decision.code is EventCode.UNKNOWN_JOINT


def test_robot_without_drive_refuses_drive_and_reports_none() -> None:
    governor = SafetyGovernor(RobotConfig(), now_seconds=0.0)
    governor.acquire(ALICE)
    assert governor.drive(ALICE, Drive(left=1, right=1), 0.0).code is EventCode.NOT_FITTED
    assert governor.tick(0.01).drive is None
