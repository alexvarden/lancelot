"""Two tracks on the L298 motor driver, through gpiozero.

gpiozero's `Motor` drives the two direction pins with PWM and holds the enable pin high. The
`Motor` class is passed in, so tests use a fake and the Mac never imports gpiozero.
"""

from __future__ import annotations

from typing import Protocol

from lancelot_protocol.config import DriveConfig, MotorPins
from lancelot_protocol.messages import TrackSpeeds


class MotorDevice(Protocol):
    """The parts of `gpiozero.Motor` we use."""

    def forward(self, speed: float = 1) -> None:
        """Turn forwards at `speed` (0..1)."""
        ...

    def backward(self, speed: float = 1) -> None:
        """Turn backwards at `speed` (0..1)."""
        ...

    def stop(self) -> None:
        """Stop turning."""
        ...

    def close(self) -> None:
        """Release the pins."""
        ...


class MotorFactory(Protocol):
    """Builds one motor from its pins: `gpiozero.Motor`'s signature."""

    def __call__(self, *, forward: int, backward: int, enable: int, pwm: bool) -> MotorDevice:
        """Claim the pins and return the motor."""
        ...


def apply_speed(motor: MotorDevice, speed: float) -> None:
    """Translate a signed speed (-1..1) into gpiozero's direction calls."""
    if speed > 0:
        motor.forward(speed)
    elif speed < 0:
        motor.backward(-speed)
    else:
        motor.stop()


class L298Drive:
    """`DriveMotors` on an L298. Which pin is "forward" comes from the scan, per track."""

    def __init__(self, config: DriveConfig, make_motor: MotorFactory) -> None:
        self._left = _build(make_motor, config.left)
        self._right = _build(make_motor, config.right)

    def set_speeds(self, speeds: TrackSpeeds) -> None:
        """Drive both tracks."""
        apply_speed(self._left, speeds.left)
        apply_speed(self._right, speeds.right)

    def close(self) -> None:
        """Stop both tracks and release the pins."""
        for motor in (self._left, self._right):
            motor.stop()
            motor.close()


def _build(make_motor: MotorFactory, pins: MotorPins) -> MotorDevice:
    return make_motor(forward=pins.forward, backward=pins.backward, enable=pins.enable, pwm=True)
