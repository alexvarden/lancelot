"""PCA9685 16-channel PWM board driving hobby servos, over I2C.

Our own small driver instead of Adafruit's stack: we need the frequency, a pulse width per channel
and full-off, nothing else. The bus is a Protocol so tests run against a fake.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from lancelot_protocol.config import JointName, ServoBoardConfig, ServoJoint

OSCILLATOR_HZ = 25_000_000
TICKS_PER_PERIOD = 4096

MODE1 = 0x00
PRESCALE = 0xFE
LED0_ON_L = 0x06
ALL_LED_OFF_H = 0xFD

MODE1_SLEEP = 0x10
MODE1_AUTO_INCREMENT = 0x20
MODE1_RESTART = 0x80
FULL_OFF_BIT = 0x10


class I2CBus(Protocol):
    """The calls we use from `smbus2.SMBus`."""

    def read_byte(self, i2c_addr: int) -> int:
        """Read one byte; raises OSError when nothing answers (used to probe the bus)."""
        ...

    def write_byte_data(self, i2c_addr: int, register: int, value: int) -> None:
        """Write one byte to a register."""
        ...

    def close(self) -> None:
        """Release the bus."""
        ...


def prescale_for(frequency_hz: int) -> int:
    """Return the PRESCALE register value for a PWM frequency (datasheet section 7.3.5)."""
    return round(OSCILLATOR_HZ / (TICKS_PER_PERIOD * frequency_hz)) - 1


def ticks_for_pulse(pulse_us: float, frequency_hz: int) -> int:
    """Return the 12-bit off-tick for a pulse width, clamped to one period."""
    period_us = 1_000_000 / frequency_hz
    return max(0, min(TICKS_PER_PERIOD - 1, round(pulse_us / period_us * TICKS_PER_PERIOD)))


def pulse_for_angle(joint: ServoJoint, deg: float) -> float:
    """Map an angle (clamped to the joint's limits) onto its 0-180 degree pulse range."""
    clamped = min(max(deg, joint.min_deg), joint.max_deg)
    span_us = joint.max_pulse_us - joint.min_pulse_us
    return joint.min_pulse_us + span_us * clamped / 180


class PCA9685:
    """The board itself: frequency, per-channel pulse width and full-off."""

    def __init__(
        self, bus: I2CBus, address: int, frequency_hz: int, sleep: Callable[[float], None]
    ) -> None:
        self._bus = bus
        self._address = address
        self._frequency_hz = frequency_hz
        self._sleep = sleep

    def start(self) -> None:
        """Set the frequency (only writable while asleep), wake, and relax every channel."""
        self._write(MODE1, MODE1_SLEEP)
        self._write(PRESCALE, prescale_for(self._frequency_hz))
        self._write(MODE1, MODE1_AUTO_INCREMENT)
        self._sleep(0.005)  # oscillator settle time, datasheet: 500 us
        self._write(MODE1, MODE1_AUTO_INCREMENT | MODE1_RESTART)
        self.relax_all()

    def set_pulse(self, channel: int, pulse_us: float) -> None:
        """Drive one channel with a pulse of `pulse_us` every period."""
        off = ticks_for_pulse(pulse_us, self._frequency_hz)
        base = LED0_ON_L + 4 * channel
        self._write(base, 0)
        self._write(base + 1, 0)
        self._write(base + 2, off & 0xFF)
        self._write(base + 3, off >> 8)

    def relax(self, channel: int) -> None:
        """Stop pulsing one channel, so its servo holds no torque."""
        self._write(LED0_ON_L + 4 * channel + 3, FULL_OFF_BIT)

    def relax_all(self) -> None:
        """Stop pulsing every channel."""
        self._write(ALL_LED_OFF_H, FULL_OFF_BIT)

    def close(self) -> None:
        """Relax every channel and release the bus."""
        self.relax_all()
        self._bus.close()

    def _write(self, register: int, value: int) -> None:
        self._bus.write_byte_data(self._address, register, value)


class PCA9685Servos:
    """`ServoController` over a PCA9685: joints by name, angles in degrees."""

    def __init__(self, board: PCA9685, config: ServoBoardConfig) -> None:
        self._board = board
        self._joints = {joint.name: joint for joint in config.joints}

    def set_angle(self, joint: JointName, deg: float) -> None:
        """Move a named joint. Unknown names are a programming error: the governor checks."""
        spec = self._joints[joint]
        self._board.set_pulse(spec.channel, pulse_for_angle(spec, deg))

    def close(self) -> None:
        """Relax every servo and release the bus."""
        self._board.close()
