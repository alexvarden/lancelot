"""Real hardware: the only code allowed to touch GPIO or I2C.

gpiozero (lgpio backend) and smbus2 come from Raspberry Pi OS's apt packages, reached through the
robot venv's system site-packages. They are imported only when real hardware is built, so the Mac
and CI never need them; tests pass fakes for both.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from lancelot_protocol.config import RobotConfig

from lancelot_robot.hal.ports import Hardware, RangeSensor
from lancelot_robot.hal.real.l298 import L298Drive, MotorFactory
from lancelot_robot.hal.real.line import InputPin, LineTracker
from lancelot_robot.hal.real.pca9685 import PCA9685, I2CBus, PCA9685Servos

BusOpener = Callable[[int], I2CBus]


def build_real_hardware(
    config: RobotConfig,
    make_motor: MotorFactory | None = None,
    open_bus: BusOpener | None = None,
    make_input: Callable[[int], InputPin] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> Hardware:
    """Build drivers for the parts `robot.toml` lists, on the real pins and bus."""
    drive = L298Drive(config.drive, make_motor or gpiozero_motor()) if config.drive else None
    servos = None
    if config.servos:
        bus = (open_bus or smbus_opener())(config.servos.i2c_bus)
        board = PCA9685(bus, config.servos.address, config.servos.frequency_hz, sleep)
        board.start()
        servos = PCA9685Servos(board, config.servos)
    return Hardware(
        drive=drive,
        servos=servos,
        range=_range_sensor(config),
        line=LineTracker(config.line, make_input or gpiozero_input()) if config.line else None,
    )


def _range_sensor(config: RobotConfig) -> RangeSensor | None:
    if config.range is None:
        return None
    from lancelot_robot.hal.real.range import build_hcsr04  # noqa: PLC0415 - starts a GPIO thread

    return build_hcsr04(config.range)


def gpiozero_input() -> Callable[[int], InputPin]:
    """Return a factory for floating `gpiozero.DigitalInputDevice`s. Robot only."""
    from gpiozero import DigitalInputDevice  # noqa: PLC0415 - Pi-only package, imported on demand

    def make(pin: int) -> InputPin:
        device: InputPin = DigitalInputDevice(pin, pull_up=None, active_state=True)
        return device

    return make


def gpiozero_motor() -> MotorFactory:
    """Return `gpiozero.Motor`. Robot only."""
    from gpiozero import Motor  # noqa: PLC0415 - Pi-only package, imported on demand

    factory: MotorFactory = Motor
    return factory


def smbus_opener() -> BusOpener:
    """Return `smbus2.SMBus` as a bus opener. Robot only."""
    from smbus2 import SMBus  # noqa: PLC0415 - Pi-only package, imported on demand

    opener: BusOpener = SMBus
    return opener
