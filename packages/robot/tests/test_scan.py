"""The scan flow with scripted answers and a fake robot."""

from __future__ import annotations

import tomllib
from collections import deque
from dataclasses import dataclass, field

import pytest
from lancelot_protocol.config import CameraConfig, JointName, MotorPins, RobotConfig
from lancelot_robot.scan.flow import (
    MOTOR_CHANNELS,
    JointLimits,
    MotorChannel,
    Webcam,
    next_limits,
    pins_for,
    run_scan,
)
from lancelot_robot.scan.toml import robot_toml

TILT_CHANNEL = 11


class ScriptedIO:
    def __init__(self, answers: list[str]) -> None:
        self.answers = deque(answers)
        self.said: list[str] = []
        self.asked: list[str] = []

    def ask(self, prompt: str) -> str:
        self.asked.append(prompt)
        return self.answers.popleft()

    def say(self, text: str) -> None:
        self.said.append(text)


@dataclass
class FakeRobot:
    addresses: list[int] = field(default_factory=lambda: [0x40])
    cams: list[Webcam] = field(
        default_factory=lambda: [Webcam("/dev/video0", "Full HD webcam: Full HD webcam")]
    )
    servo_moves: list[tuple[int, float]] = field(default_factory=list)
    relaxed: list[int] = field(default_factory=list)
    pulsed: list[MotorChannel] = field(default_factory=list)

    def i2c_addresses(self) -> list[int]:
        return self.addresses

    def webcams(self) -> list[Webcam]:
        return self.cams

    def move_servo(self, channel: int, deg: float) -> None:
        self.servo_moves.append((channel, deg))

    def relax_servo(self, channel: int) -> None:
        self.relaxed.append(channel)

    def pulse_motor(self, channel: MotorChannel) -> None:
        self.pulsed.append(channel)

    def pause(self, seconds: float) -> None:
        pass


def _servo_answers() -> list[str]:
    names = ["cam_tilt" if ch == TILT_CHANNEL else "" for ch in range(16)]
    limits = ["-20", "-5", "min", "+20", "+20", "+5", "max", "-15", "centre", "done"]
    return ["yes", *names, *limits]


def test_full_scan_builds_config_from_answers() -> None:
    # Motor A moved the right track backwards; motor B the left track forwards.
    io = ScriptedIO([*_servo_answers(), "yes", "r", "b", "l", "f"])
    robot = FakeRobot()

    config = run_scan(io, robot)

    assert config.camera == CameraConfig(device="/dev/video0")
    assert config.servos is not None
    (tilt,) = config.servos.joints
    assert (tilt.name, tilt.channel) == (JointName("cam_tilt"), TILT_CHANNEL)
    assert (tilt.min_deg, tilt.max_deg, tilt.centre_deg) == (65, 110, 95)
    assert config.drive is not None
    assert config.drive.right == MotorPins(enable=4, forward=15, backward=14)
    assert config.drive.left == MotorPins(enable=17, forward=27, backward=18)
    assert robot.pulsed == list(MOTOR_CHANNELS)
    assert len(robot.relaxed) == 17  # each of 16 channels after its wiggle, then cam_tilt


def test_servo_wiggle_stays_within_ten_degrees_of_centre() -> None:
    robot = FakeRobot()
    run_scan(ScriptedIO(["yes", *[""] * 16, "no"]), robot)
    assert {deg for _, deg in robot.servo_moves} <= set(range(80, 101))


def test_no_yes_means_no_motion() -> None:
    robot = FakeRobot()
    io = ScriptedIO(["y", "nope"])
    config = run_scan(io, robot)
    assert robot.servo_moves == []
    assert robot.pulsed == []
    assert config.drive is None
    assert config.servos is not None
    assert config.servos.joints == ()


def test_missing_servo_board_skips_servos() -> None:
    robot = FakeRobot(addresses=[], cams=[])
    io = ScriptedIO(["no"])
    config = run_scan(io, robot)
    assert config.servos is None
    assert config.camera is None
    assert any("No servo board" in line for line in io.said)


def test_drive_needs_both_tracks() -> None:
    io = ScriptedIO(["no", "yes", "l", "f", "n"])
    config = run_scan(io, FakeRobot(addresses=[]))
    assert config.drive is None


def test_bad_joint_names_and_choices_are_asked_again() -> None:
    names = ["Cam Tilt!", "cam_tilt", *[""] * 15]
    io = ScriptedIO(["yes", *names, "min", "max", "centre", "done", "yes", "x", "l", "f", "r", "f"])
    config = run_scan(io, FakeRobot())
    assert config.servos is not None
    assert config.servos.joints[0].channel == 0
    assert config.drive is not None


@pytest.mark.parametrize(
    ("command", "message"),
    [("+25", "at most"), ("wiggle", "Try"), ("done", "Mark min")],
)
def test_calibration_rejects_bad_commands(command: str, message: str) -> None:
    _, said, finished = next_limits(JointLimits(), command)
    assert said is not None
    assert message in said
    assert not finished


def test_calibration_refuses_centre_outside_limits() -> None:
    state = JointLimits(position=90, min_deg=120, max_deg=150, centre_deg=100)
    _, said, finished = next_limits(state, "done")
    assert said is not None
    assert "between min and max" in said
    assert not finished


def test_reversed_marks_save_an_inverted_joint() -> None:
    # Alex's camera_tilt on 2026-12-21: lowest view at 80 deg, highest at 5, centre 40.
    state = JointLimits(position=5, min_deg=80, max_deg=5, centre_deg=40)
    done, said, finished = next_limits(state, "done")
    assert finished
    assert said is not None
    assert "inverted" in said
    assert (done.min_deg, done.max_deg, done.centre_deg, done.inverted) == (5, 80, 40, True)


def test_reversed_marks_still_need_centre_between() -> None:
    state = JointLimits(position=5, min_deg=80, max_deg=5, centre_deg=90)
    _, _, finished = next_limits(state, "done")
    assert not finished


def test_position_never_leaves_servo_range() -> None:
    state, _, _ = next_limits(JointLimits(position=175), "+20")
    assert state.position == 180


def test_pins_follow_direction_of_pin_a() -> None:
    channel = MotorChannel("A", enable=4, pin_a=14, pin_b=15)
    assert pins_for(channel, "f") == MotorPins(enable=4, forward=14, backward=15)
    assert pins_for(channel, "b") == MotorPins(enable=4, forward=15, backward=14)


@pytest.mark.parametrize(
    "limits",
    [
        ["-20", "-5", "min", "+20", "+20", "+5", "max", "-15", "centre", "done"],
        ["+20", "min", "-20", "-20", "max", "+10", "centre", "done"],  # inverted joint
    ],
)
def test_written_toml_reads_back_to_same_config(limits: list[str]) -> None:
    names = ["cam_tilt" if ch == TILT_CHANNEL else "" for ch in range(16)]
    io = ScriptedIO(["yes", *names, *limits, "yes", "r", "b", "l", "f"])
    config = run_scan(io, FakeRobot())
    assert RobotConfig.model_validate(tomllib.loads(robot_toml(config))) == config


def test_empty_config_writes_name_only() -> None:
    assert RobotConfig.model_validate(tomllib.loads(robot_toml(RobotConfig()))) == RobotConfig()
