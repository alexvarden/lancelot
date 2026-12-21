"""Three-channel line tracker: three GPIO inputs; which level means "line" comes from the scan."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from lancelot_protocol.config import LineConfig
from lancelot_protocol.messages import LineReading


class InputPin(Protocol):
    """The parts of `gpiozero.DigitalInputDevice` we use."""

    @property
    def value(self) -> int:
        """1 when the pin is high."""
        ...

    def close(self) -> None:
        """Release the pin."""
        ...


class LineTracker:
    """`LineSensor` over three input pins."""

    def __init__(self, config: LineConfig, make_input: Callable[[int], InputPin]) -> None:
        self._high_is_line = config.line_level == "high"
        self._pins = [make_input(pin) for pin in (config.left, config.middle, config.right)]

    def read(self) -> LineReading:
        """Which sensors see a line."""
        left, middle, right = (bool(p.value) == self._high_is_line for p in self._pins)
        return LineReading(left=left, middle=middle, right=right)

    def close(self) -> None:
        """Release the pins."""
        for pin in self._pins:
            pin.close()
