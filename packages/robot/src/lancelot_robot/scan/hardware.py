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

    def range_reading(self, trigger: int, echo: int) -> float | None:
        """Median of five pings from the ultrasonic on these pins."""
        from lancelot_protocol.config import RangeConfig  # noqa: PLC0415 - keep imports local

        from lancelot_robot.hal.real.range import build_hcsr04  # noqa: PLC0415 - starts a thread

        sensor = build_hcsr04(RangeConfig(trigger=trigger, echo=echo))
        readings = []
        for _ in range(5):
            time.sleep(0.08)
            readings.append(sensor.read())
        sensor.close()
        valid = sorted(r for r in readings if r is not None)
        return valid[len(valid) // 2] if valid else None

    def input_levels(self, pins: tuple[int, ...]) -> tuple[int, ...]:
        """Read each pin once as a floating input."""
        from lancelot_robot.hal.real import gpiozero_input  # noqa: PLC0415 - Pi only

        make = gpiozero_input()
        devices = [make(pin) for pin in pins]
        levels = tuple(int(d.value) for d in devices)
        for device in devices:
            device.close()
        return levels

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
