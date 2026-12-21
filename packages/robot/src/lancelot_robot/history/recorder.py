"""Feeds the history buffer and the session log from the server, so the app stays thin."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from lancelot_protocol.messages import Telemetry

from lancelot_robot.history.buffer import HistoryBuffer
from lancelot_robot.history.channels import flatten
from lancelot_robot.history.sessions import SessionLogger, enforce_retention

RETENTION_EVERY_SECONDS = 3600.0


class Recorder:
    """Records robot-wide telemetry and events; sessions follow the control lease."""

    def __init__(
        self,
        buffer: HistoryBuffer,
        wall_clock: Callable[[], float],
        sessions_root: Path | None = None,
        session_header: Callable[[], dict[str, object]] = dict,
    ) -> None:
        self.buffer = buffer
        self._wall = wall_clock
        self._root = sessions_root
        self._logger = SessionLogger(sessions_root, session_header) if sessions_root else None
        self._retention_at: float | None = None

    def sample(self, telemetry: Telemetry) -> None:
        """Store one sample in the buffer and, during a session, the log."""
        now = self._wall()
        values = flatten(telemetry)
        seq = self.buffer.add(now, values)
        if self._logger:
            self._logger.sample(now, seq, values)
        self._maybe_enforce_retention(now)

    def event(self, code: str, detail: str = "") -> None:
        """Mark an event on the timeline and in any open session."""
        now = self._wall()
        self.buffer.add_event(now, code, detail)
        if self._logger:
            self._logger.event(now, code, detail)

    def lease_changed(self, held_before: bool, held_now: bool) -> None:
        """Start a session when someone takes control; end it when control is let go."""
        if not self._logger or held_before == held_now:
            return
        if held_now:
            self._logger.start(self._wall())
        else:
            self._logger.stop(self._wall())

    def close(self) -> None:
        """End any open session (server shutdown)."""
        if self._logger:
            self._logger.stop(self._wall())

    def _maybe_enforce_retention(self, now: float) -> None:
        if not self._root:
            return
        if self._retention_at is None or now - self._retention_at >= RETENTION_EVERY_SECONDS:
            self._retention_at = now
            enforce_retention(self._root, now)
