"""The Pi's power flags, from `vcgencmd get_throttled`, cached so telemetry stays cheap."""

from __future__ import annotations

import subprocess
from collections.abc import Callable

from lancelot_protocol.messages import PowerStatus

UNDER_VOLTAGE_NOW = 1 << 0
THROTTLED_NOW = 1 << 2
UNDER_VOLTAGE_SINCE_BOOT = 1 << 16
THROTTLED_SINCE_BOOT = 1 << 18
REFRESH_SECONDS = 2.0

Command = Callable[[], str]


def parse_throttled(output: str) -> PowerStatus:
    """Turn `throttled=0x50000` into flags (bit meanings: Raspberry Pi docs, `vcgencmd`)."""
    value = int(output.strip().split("=")[1], 16)
    return PowerStatus(
        under_voltage_now=bool(value & UNDER_VOLTAGE_NOW),
        throttled_now=bool(value & THROTTLED_NOW),
        under_voltage_since_boot=bool(value & UNDER_VOLTAGE_SINCE_BOOT),
        throttled_since_boot=bool(value & THROTTLED_SINCE_BOOT),
    )


def run_vcgencmd() -> str:
    """Ask the Pi firmware for its throttling flags. Robot only."""
    return subprocess.run(
        ["vcgencmd", "get_throttled"], capture_output=True, text=True, check=True, timeout=1
    ).stdout


class PowerReader:
    """Reads the flags at most every `REFRESH_SECONDS`; returns None if they can't be read."""

    def __init__(self, command: Command, clock: Callable[[], float]) -> None:
        self._command = command
        self._clock = clock
        self._read_at: float | None = None
        self._status: PowerStatus | None = None

    def __call__(self) -> PowerStatus | None:
        """Return the latest flags, refreshing when the cache is stale."""
        now = self._clock()
        if self._read_at is None or now - self._read_at >= REFRESH_SECONDS:
            self._read_at = now
            self._status = self._read()
        return self._status

    def _read(self) -> PowerStatus | None:
        try:
            return parse_throttled(self._command())
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            return None
