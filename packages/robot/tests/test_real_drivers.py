"""Real drivers against fake buses and motors: the maths and the register writes."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from lancelot_protocol.config import (
    DriveConfig,
    JointName,
    MotorPins,
    RobotConfig,
    ServoBoardConfig,
    ServoJoint,
)
from lancelot_protocol.messages import TrackSpeeds
from lancelot_robot.hal.real import build_real_hardware
from lancelot_robot.hal.real.l298 import MotorDevice
from lancelot_robot.hal.real.pca9685 import (
    ALL_LED_OFF_H,
    FULL_OFF_BIT,
    LED0_ON_L,
    PRESCALE,
    prescale_for,
    pulse_for_angle,
    ticks_for_pulse,
)

TILT = ServoJoint(name=JointName("cam_tilt"), channel=11, min_deg=60, max_deg=140, centre_deg=90)


@dataclass
class FakeBus:
    writes: list[tuple[int, int, int]] = field(default_factory=list)
    closed: bool = False

    def write_byte_data(self, i2c_addr: int, register: int, value: int) -> None:
        self.writes.append((i2c_addr, register, value))

    def read_byte(self, i2c_addr: int) -> int:
        return 0

    def close(self) -> None:
        self.closed = True


@dataclass
class FakeMotor:
    pins: dict[str, int]
    calls: list[tuple[str, float]] = field(default_factory=list)

    def forward(self, speed: float = 1) -> None:
        self.calls.append(("forward", speed))

    def backward(self, speed: float = 1) -> None:
        self.calls.append(("backward", speed))

    def stop(self) -> None:
        self.calls.append(("stop", 0))

    def close(self) -> None:
        self.calls.append(("close", 0))


def test_prescale_for_50hz_matches_datasheet() -> None:
    # 25 MHz / (4096 * 50) - 1 = 121.07 -> 121
    assert prescale_for(50) == 121


def test_pulse_ticks_at_50hz() -> None:
    # 1500 us of a 20000 us period is 307.2 of 4096 ticks
    assert ticks_for_pulse(1500, 50) == 307
    assert ticks_for_pulse(50_000, 50) == 4095


def test_angle_is_clamped_before_mapping_to_pulse() -> None:
    assert pulse_for_angle(TILT, 90) == pytest.approx(1500)
    assert pulse_for_angle(TILT, 0) == pulse_for_angle(TILT, 60)


def _hardware() -> tuple[RobotConfig, FakeBus, list[FakeMotor]]:
    config = RobotConfig(
        drive=DriveConfig(
            left=MotorPins(enable=17, forward=18, backward=27),
            right=MotorPins(enable=4, forward=14, backward=15),
        ),
        servos=ServoBoardConfig(joints=(TILT,)),
    )
    return config, FakeBus(), []


def test_servo_board_starts_relaxed_and_writes_channel_registers() -> None:
    config, bus, motors = _hardware()

    def make_motor(**pins: int) -> MotorDevice:
        motors.append(FakeMotor(pins))
        return motors[-1]

    hardware = build_real_hardware(config, make_motor, lambda _: bus, sleep=lambda _: None)
    assert (0x40, PRESCALE, 121) in bus.writes
    assert bus.writes[-1] == (0x40, ALL_LED_OFF_H, FULL_OFF_BIT)

    assert hardware.servos is not None
    hardware.servos.set_angle(JointName("cam_tilt"), 90)
    base = LED0_ON_L + 4 * 11
    assert bus.writes[-4:] == [
        (0x40, base, 0),
        (0x40, base + 1, 0),
        (0x40, base + 2, 51),
        (0x40, base + 3, 1),
    ]  # 307 = 0x133

    hardware.close()
    assert bus.closed
    assert bus.writes[-1] == (0x40, ALL_LED_OFF_H, FULL_OFF_BIT)


def test_drive_maps_signed_speeds_to_motor_calls_and_scanned_pins() -> None:
    config, bus, motors = _hardware()

    def make_motor(**pins: int) -> MotorDevice:
        motors.append(FakeMotor(pins))
        return motors[-1]

    hardware = build_real_hardware(config, make_motor, lambda _: bus, sleep=lambda _: None)
    left, right = motors
    assert left.pins == {"forward": 18, "backward": 27, "enable": 17, "pwm": True}
    assert hardware.drive is not None
    hardware.drive.set_speeds(TrackSpeeds(left=0.5, right=-0.25))
    hardware.drive.set_speeds(TrackSpeeds(left=0, right=0))
    assert left.calls == [("forward", 0.5), ("stop", 0)]
    assert right.calls == [("backward", 0.25), ("stop", 0)]
    hardware.close()
    assert left.calls[-2:] == [("stop", 0), ("close", 0)]


def test_nothing_fitted_builds_nothing() -> None:
    hardware = build_real_hardware(RobotConfig(), sleep=lambda _: None)
    assert hardware.drive is None
    assert hardware.servos is None
