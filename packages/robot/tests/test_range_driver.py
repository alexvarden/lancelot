"""The HC-SR04 driver's ping logic with fake pins: edges fire synchronously from `trigger.off()`."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from lancelot_protocol.config import RangeConfig
from lancelot_robot.hal.real.range import (
    STALE_SECONDS,
    EdgeCallback,
    HcSr04,
    RangePins,
    echo_to_metres,
)

CONFIG = RangeConfig(trigger=11, echo=8, max_distance_m=2.5)


@dataclass
class FakeEcho:
    callback: EdgeCallback | None = None
    closed: bool = False

    def watch(self, callback: EdgeCallback | None) -> None:
        self.callback = callback

    def close(self) -> None:
        self.closed = True


@dataclass
class FakeTrigger:
    echo: FakeEcho
    echo_seconds: float | None  # None: no echo comes back
    pings: int = 0
    closed: bool = False
    edges: list[tuple[float, bool]] = field(default_factory=list)

    def on(self) -> None:
        self.pings += 1

    def off(self) -> None:
        if self.echo_seconds is not None and self.echo.callback:
            self.echo.callback(10.0, True)
            self.echo.callback(10.0 + self.echo_seconds, False)

    def close(self) -> None:
        self.closed = True


def _sensor(echo_seconds: float | None, now: list[float]) -> tuple[HcSr04, FakeTrigger, FakeEcho]:
    echo = FakeEcho()
    trigger = FakeTrigger(echo, echo_seconds)
    pins = RangePins(trigger, echo, lambda later, earlier: later - earlier)
    sensor = HcSr04(CONFIG, pins, lambda: now[0], start=False)
    return sensor, trigger, echo


def test_echo_width_to_distance() -> None:
    # 5.83 ms there and back at 343 m/s is 1.0 m
    assert echo_to_metres(0.00583) == pytest.approx(1.0, abs=0.001)


def test_ping_measures_the_echo() -> None:
    now = [0.0]
    sensor, trigger, _ = _sensor(0.00583, now)
    sensor.measure_once()
    assert sensor.read() == pytest.approx(1.0, abs=0.001)
    assert trigger.pings == 1


def test_no_echo_is_none_not_the_last_value() -> None:
    now = [0.0]
    sensor, trigger, _ = _sensor(0.00583, now)
    sensor.measure_once()
    trigger.echo_seconds = None  # unplugged
    sensor.measure_once()
    assert sensor.read() is None


def test_readings_go_stale_if_measuring_stops() -> None:
    now = [0.0]
    sensor, _, _ = _sensor(0.00583, now)
    sensor.measure_once()
    now[0] = STALE_SECONDS + 0.01
    assert sensor.read() is None


def test_far_echo_is_capped_at_max_distance() -> None:
    now = [0.0]
    sensor, _, _ = _sensor(0.02, now)  # 3.43 m
    sensor.measure_once()
    assert sensor.read() == 2.5


def test_close_releases_both_pins() -> None:
    sensor, trigger, echo = _sensor(None, [0.0])
    sensor.close()
    assert trigger.closed
    assert echo.closed
    assert echo.callback is None
