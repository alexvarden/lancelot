"""Real hardware: the only code allowed to touch GPIO or I2C.

gpiozero (lgpio backend) and smbus2 come from Raspberry Pi OS's apt packages, reached through the
robot venv's system site-packages. They are imported only when real hardware is built, so the Mac
and CI never need them; tests pass fakes for both.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from lancelot_protocol.config import RobotConfig

from lancelot_robot.hal.ports import Hardware
from lancelot_robot.hal.real.l298 import L298Drive, MotorFactory
from lancelot_robot.hal.real.pca9685 import PCA9685, I2CBus, PCA9685Servos

BusOpener = Callable[[int], I2CBus]


def build_real_hardware(
    config: RobotConfig,
    make_motor: MotorFactory | None = None,
    open_bus: BusOpener | None = None,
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
    return Hardware(drive=drive, servos=servos)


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
