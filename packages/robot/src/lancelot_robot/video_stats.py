"""Video bitrate and viewer count, read from mediamtx's API (localhost only) every few seconds."""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from typing import Any

from lancelot_protocol.messages import VideoStats

REFRESH_SECONDS = 2.0
API_PORT = 9997

Fetch = Callable[[], dict[str, Any]]  # Any: mediamtx's JSON; only two keys are read, and checked


def mediamtx_fetch(path: str, port: int = API_PORT) -> Fetch:
    """GET the path's state from mediamtx's API. Robot only."""
    url = f"http://127.0.0.1:{port}/v3/paths/get/{path}"

    def fetch() -> dict[str, Any]:
        with urllib.request.urlopen(url, timeout=0.3) as response:
            data: dict[str, Any] = json.load(response)
            return data

    return fetch


class VideoStatsReader:
    """Bitrate from the change in bytes received between reads; None when mediamtx can't say."""

    def __init__(self, fetch: Fetch, clock: Callable[[], float]) -> None:
        self._fetch = fetch
        self._clock = clock
        self._last: tuple[float, int] | None = None
        self._read_at: float | None = None
        self._stats: VideoStats | None = None

    def __call__(self) -> VideoStats | None:
        """Return the latest stats, refreshing when stale."""
        now = self._clock()
        if self._read_at is None or now - self._read_at >= REFRESH_SECONDS:
            self._read_at = now
            self._stats = self._read(now)
        return self._stats

    def _read(self, now: float) -> VideoStats | None:
        try:
            data = self._fetch()
            received = int(data["bytesReceived"])
            viewers = len(data.get("readers") or [])
        except (OSError, ValueError, KeyError, TypeError):
            self._last = None
            return None
        previous, self._last = self._last, (now, received)
        if previous is None or now <= previous[0] or received < previous[1]:
            return VideoStats(bitrate_kbps=0.0, viewers=viewers)
        kbps = (received - previous[1]) * 8 / 1000 / (now - previous[0])
        return VideoStats(bitrate_kbps=round(kbps, 1), viewers=viewers)
