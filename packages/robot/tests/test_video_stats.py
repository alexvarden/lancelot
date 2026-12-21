from __future__ import annotations

from typing import Any

from lancelot_protocol.messages import VideoStats
from lancelot_robot.video_stats import VideoStatsReader


def test_bitrate_from_bytes_received_between_reads() -> None:
    now = [0.0]
    received = [1_000_000]

    def fetch() -> dict[str, Any]:
        return {"bytesReceived": received[0], "readers": [{"type": "webRTCSession"}]}

    reader = VideoStatsReader(fetch, lambda: now[0])
    assert reader() == VideoStats(bitrate_kbps=0.0, viewers=1)  # first read: no rate yet
    now[0], received[0] = 2.0, 1_500_000  # 500 kB in 2 s = 2000 kbit/s
    assert reader() == VideoStats(bitrate_kbps=2000.0, viewers=1)


def test_cached_between_refreshes_and_none_when_mediamtx_is_down() -> None:
    calls = []
    now = [0.0]

    def fetch() -> dict[str, Any]:
        calls.append(now[0])
        raise ConnectionRefusedError

    reader = VideoStatsReader(fetch, lambda: now[0])
    for step in range(25):
        now[0] = step * 0.1
        assert reader() is None
    assert calls == [0.0, 2.0]


def test_restarted_stream_does_not_report_a_negative_rate() -> None:
    now = [0.0]
    received = [9_000_000]
    reader = VideoStatsReader(
        lambda: {"bytesReceived": received[0], "readers": None}, lambda: now[0]
    )
    reader()
    now[0], received[0] = 2.0, 100
    assert reader() == VideoStats(bitrate_kbps=0.0, viewers=0)
