"""`ScanHardware` on the real robot. Robot only: imports Pi packages on first use."""

from __future__ import annotations

import time
from pathlib import Path

from lancelot_robot.hal.real import gpiozero_motor, smbus_opener
from lancelot_robot.hal.real.pca9685 import PCA9685
from lancelot_robot.scan.flow import SERVO_BOARD_ADDRESS, MotorChannel, Webcam

I2C_BUS = 1
VIDEO_CLASS = Path("/sys/class/video4linux")
PI_INTERNAL_VIDEO = ("bcm2835", "rpi-")
DEFAULT_MIN_PULSE_US = 500
DEFAULT_MAX_PULSE_US = 2500
SCAN_SPEED = 0.3
SCAN_PULSE_SECONDS = 0.5


class RobotScanHardware:
    """The real bus, servo board and motors, for the scan only."""

    def __init__(self) -> None:
        self._bus = smbus_opener()(I2C_BUS)
        self._board: PCA9685 | None = None

    def i2c_addresses(self) -> list[int]:
        """Probe every normal address with a read, as `i2cdetect -r` does."""
        found = []
        for address in range(0x03, 0x78):
            try:
                self._bus.read_byte(address)
            except OSError:
                continue
            found.append(address)
        return found

    def webcams(self) -> list[Webcam]:
        """List capture devices, skipping the Pi's own codecs and duplicate nodes per camera."""
        seen: dict[str, Webcam] = {}
        for node in sorted(VIDEO_CLASS.glob("video*"), key=lambda p: int(p.name[5:])):
            name = (node / "name").read_text().strip()
            if not name.startswith(PI_INTERNAL_VIDEO) and name not in seen:
                seen[name] = Webcam(device=f"/dev/{node.name}", name=name)
        return list(seen.values())

    def move_servo(self, channel: int, deg: float) -> None:
        """Pulse a channel for `deg` on the default 500-2500 us range."""
        span = DEFAULT_MAX_PULSE_US - DEFAULT_MIN_PULSE_US
        self._servo_board().set_pulse(channel, DEFAULT_MIN_PULSE_US + span * deg / 180)

    def relax_servo(self, channel: int) -> None:
        """Stop pulsing a channel."""
        self._servo_board().relax(channel)

    def pulse_motor(self, channel: MotorChannel) -> None:
        """Drive `pin_a` at 30% for half a second, then stop and release the pins."""
        motor = gpiozero_motor()(
            forward=channel.pin_a, backward=channel.pin_b, enable=channel.enable, pwm=True
        )
        try:
            motor.forward(SCAN_SPEED)
            time.sleep(SCAN_PULSE_SECONDS)
        finally:
            motor.stop()
            motor.close()

    def pause(self, seconds: float) -> None:
        """Sleep."""
        time.sleep(seconds)

    def close(self) -> None:
        """Relax every servo and release the bus."""
        if self._board:
            self._board.close()
        else:
            self._bus.close()

    def _servo_board(self) -> PCA9685:
        if self._board is None:
            self._board = PCA9685(self._bus, SERVO_BOARD_ADDRESS, 50, time.sleep)
            self._board.start()
        return self._board
