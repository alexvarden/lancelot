from __future__ import annotations

import subprocess

from lancelot_protocol.messages import PowerStatus
from lancelot_robot.power import PowerReader, parse_throttled


def test_parse_reads_now_and_since_boot_bits() -> None:
    # The robot's reading after its first drive on 2026-12-21.
    assert parse_throttled("throttled=0x50000\n") == PowerStatus(
        under_voltage_now=False,
        throttled_now=False,
        under_voltage_since_boot=True,
        throttled_since_boot=True,
    )
    assert parse_throttled("throttled=0x5").under_voltage_now
    assert parse_throttled("throttled=0x5").throttled_now


def test_reader_caches_for_two_seconds() -> None:
    calls: list[float] = []
    now = [0.0]

    def command() -> str:
        calls.append(now[0])
        return "throttled=0x0"

    reader = PowerReader(command, lambda: now[0])
    for step in range(30):  # three seconds of 10 Hz telemetry
        now[0] = step * 0.1
        reader()
    assert calls == [0.0, 2.0]


def test_reader_returns_none_when_flags_cannot_be_read() -> None:
    def missing() -> str:
        raise FileNotFoundError("vcgencmd")

    def failing() -> str:
        raise subprocess.CalledProcessError(1, "vcgencmd")

    assert PowerReader(missing, lambda: 0.0)() is None
    assert PowerReader(failing, lambda: 0.0)() is None
    assert PowerReader(lambda: "garbage", lambda: 0.0)() is None
