"""HC-SR04 ultrasonic sensor, timed from gpiozero pin edges (lgpio tick timestamps).

Our own driver rather than gpiozero's `DistanceSensor`: that one keeps returning its last good
reading when echoes stop (its queue skips the `None`), which would hide an unplugged sensor from
the obstacle stop. Here a missing echo is `None`, and readings older than `STALE_SECONDS` are too.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from lancelot_protocol.config import RangeConfig

SPEED_OF_SOUND_M_S = 343.0
PERIOD_SECONDS = 0.06  # the datasheet asks for at least 60 ms between pings
ECHO_TIMEOUT_SECONDS = 0.04  # longer than the echo from 4 m and back (about 23 ms)
STALE_SECONDS = 0.25


def echo_to_metres(echo_seconds: float) -> float:
    """Distance from the echo pulse width: there and back at the speed of sound."""
    return echo_seconds * SPEED_OF_SOUND_M_S / 2


class OutputPin(Protocol):
    """The parts of `gpiozero.DigitalOutputDevice` we use."""

    def on(self) -> None:
        """Drive high."""
        ...

    def off(self) -> None:
        """Drive low."""
        ...

    def close(self) -> None:
        """Release the pin."""
        ...


EdgeCallback = Callable[[float, bool], None]


class EchoPin(Protocol):
    """The echo input: calls back on every edge with (ticks, level)."""

    def watch(self, callback: EdgeCallback | None) -> None:
        """Start (or, with None, stop) edge callbacks."""
        ...

    def close(self) -> None:
        """Release the pin."""
        ...


@dataclass(frozen=True)
class RangePins:
    """The sensor's two pins and how to subtract the echo's edge timestamps."""

    trigger: OutputPin
    echo: EchoPin
    ticks_diff: Callable[[float, float], float]


class HcSr04:
    """Pings in a background thread; `read()` returns the latest fresh distance or None."""

    def __init__(
        self,
        config: RangeConfig,
        pins: RangePins,
        clock: Callable[[], float] = time.monotonic,
        start: bool = True,
    ) -> None:
        self._clock = clock
        self._max = config.max_distance_m
        self._trigger = pins.trigger
        self._echo = pins.echo
        self._ticks_diff = pins.ticks_diff
        self._rise: float | None = None
        self._fall: float | None = None
        self._got_echo = threading.Event()
        self._latest: tuple[float, float | None] | None = None
        self._stop = threading.Event()
        self._echo.watch(self._on_edge)
        self._thread = threading.Thread(target=self._run, name="hc-sr04", daemon=True)
        if start:
            self._thread.start()

    def read(self) -> float | None:
        """The latest distance in metres, or None (no echo, or no fresh reading)."""
        latest = self._latest
        if latest is None or self._clock() - latest[0] > STALE_SECONDS:
            return None
        return latest[1]

    def measure_once(self) -> None:
        """One ping, stored as the latest reading. The thread calls this every period."""
        self._latest = (self._clock(), self._ping())

    def close(self) -> None:
        """Stop pinging and release the pins."""
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=1)
        self._echo.watch(None)
        self._echo.close()
        self._trigger.close()

    def _on_edge(self, ticks: float, state: bool) -> None:
        if state:
            self._rise = ticks
        elif self._rise is not None:
            self._fall = ticks
            self._got_echo.set()

    def _ping(self) -> float | None:
        self._rise = self._fall = None
        self._got_echo.clear()
        self._trigger.on()
        time.sleep(0.00001)
        self._trigger.off()
        if not self._got_echo.wait(ECHO_TIMEOUT_SECONDS):
            return None
        if self._rise is None or self._fall is None:
            return None
        metres = echo_to_metres(self._ticks_diff(self._fall, self._rise))
        return min(metres, self._max)

    def _run(self) -> None:
        while not self._stop.is_set():
            started = self._clock()
            self.measure_once()
            self._stop.wait(max(0.0, PERIOD_SECONDS - (self._clock() - started)))


class _GpiozeroEcho:
    """`EchoPin` on a gpiozero pin: lgpio gives each edge a tick timestamp."""

    def __init__(self, pin_number: int) -> None:
        from gpiozero import Device  # noqa: PLC0415 - Pi-only package

        assert Device.pin_factory is not None
        self._pin = Device.pin_factory.pin(pin_number)
        self._pin.function = "input"
        self._pin.edges = "both"

    def watch(self, callback: EdgeCallback | None) -> None:
        self._pin.when_changed = callback

    def close(self) -> None:
        self._pin.close()


def build_hcsr04(config: RangeConfig) -> HcSr04:
    """The HC-SR04 on the robot's pins. Robot only."""
    from gpiozero import Device, DigitalOutputDevice  # noqa: PLC0415 - Pi-only package

    trigger = DigitalOutputDevice(config.trigger)  # creating a device sets up the pin factory
    assert Device.pin_factory is not None
    pins = RangePins(trigger, _GpiozeroEcho(config.echo), Device.pin_factory.ticks_diff)
    return HcSr04(config, pins)
