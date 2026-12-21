from __future__ import annotations

from lancelot_protocol.config import DriveConfig, MotorPins, RobotConfig
from lancelot_robot.motors_off import drive_low, motor_pins

CONFIG = RobotConfig(
    drive=DriveConfig(
        left=MotorPins(enable=17, forward=27, backward=18),
        right=MotorPins(enable=4, forward=15, backward=14),
    )
)


def test_all_six_drive_pins_come_from_the_config() -> None:
    assert motor_pins(CONFIG) == [17, 27, 18, 4, 15, 14]
    assert motor_pins(RobotConfig()) == []


def test_one_failing_pin_does_not_leave_the_others_running() -> None:
    written: list[int] = []

    def write_low(pin: int) -> None:
        if pin == 27:
            raise OSError("busy")
        written.append(pin)

    assert drive_low(motor_pins(CONFIG), write_low) == [17, 18, 4, 15, 14]
    assert written == [17, 18, 4, 15, 14]
