"""Filtering for the ultrasonic sensor. Pure: readings and times are passed in.

The real sensor drops echoes: single readings jump to the far wall (about 2.4 m) several times a
second (plan 0007, measured). For the obstacle stop that's the unsafe direction, so the stop uses
the *nearest* reading over a short window; the display uses a median, which hides dropouts.
"""

from __future__ import annotations

import statistics
from collections import deque
from dataclasses import dataclass

MEDIAN_OF = 5


@dataclass(frozen=True)
class Reading:
    t: float
    distance_m: float | None


class RangeFilter:
    """Recent readings; `None` readings mean no echo came back."""

    def __init__(self, window_seconds: float, timeout_seconds: float) -> None:
        self._window = window_seconds
        self._timeout = timeout_seconds
        self._readings: deque[Reading] = deque()
        self._last_valid_at: float | None = None
        self._last_valid_m: float | None = None

    def add(self, t: float, distance_m: float | None) -> None:
        """Record one reading (or a missing one)."""
        self._readings.append(Reading(t, distance_m))
        if distance_m is not None:
            self._last_valid_at = t
            self._last_valid_m = distance_m
        horizon = t - max(self._window, self._timeout)
        while self._readings and self._readings[0].t < horizon:
            self._readings.popleft()

    def nearest(self, now: float) -> float | None:
        """The nearest valid reading in the window, for the obstacle stop.

        A window of only missed echoes holds the last valid reading; once nothing valid has
        arrived for `timeout`, None (no reading: the stop fails safe).
        """
        if self._last_valid_at is None or now - self._last_valid_at > self._timeout:
            return None
        recent = [r.distance_m for r in self._readings if r.t >= now - self._window]
        valid = [d for d in recent if d is not None]
        return min(valid) if valid else self._last_valid_m

    def display(self, now: float) -> float | None:
        """Median of the last few valid readings, for people; None once readings stop."""
        if self._last_valid_at is None or now - self._last_valid_at > self._timeout:
            return None
        valid = [r.distance_m for r in self._readings if r.distance_m is not None]
        return statistics.median(valid[-MEDIAN_OF:]) if valid else None
