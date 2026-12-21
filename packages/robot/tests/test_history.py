from __future__ import annotations

import os
from pathlib import Path

from lancelot_protocol.messages import LeaseHolder, PowerStatus, Telemetry, TrackSpeeds, VideoStats
from lancelot_robot.history.buffer import HistoryBuffer
from lancelot_robot.history.channels import channel_info, flatten
from lancelot_robot.history.sessions import (
    SessionLogger,
    enforce_retention,
    list_sessions,
    read_session,
    session_path,
)

T0 = 1_766_318_400.0  # 2025-12-21 12:00:00 UTC

TELEMETRY = Telemetry(
    seq=7,
    lease=LeaseHolder.OTHER,
    estop=False,
    drive=TrackSpeeds(left=0.6, right=-0.6),
    joints={"camera_tilt": 40.0},
    cpu_temp_c=57.4,
    power=PowerStatus(
        under_voltage_now=False,
        throttled_now=False,
        under_voltage_since_boot=True,
        throttled_since_boot=True,
    ),
    video=VideoStats(bitrate_kbps=2010.5, viewers=2),
)


def test_flatten_names_every_number_and_flag() -> None:
    assert flatten(TELEMETRY) == {
        "lease.held": 1.0,
        "estop": 0.0,
        "drive.left": 0.6,
        "drive.right": -0.6,
        "joint.camera_tilt": 40.0,
        "cpu_temp_c": 57.4,
        "power.under_voltage_now": 0.0,
        "power.throttled_now": 0.0,
        "video.bitrate_kbps": 2010.5,
        "video.viewers": 2.0,
    }


def test_missing_parts_are_skipped_not_zeroed() -> None:
    bare = TELEMETRY.model_copy(
        update={"drive": None, "power": None, "video": None, "cpu_temp_c": None}
    )
    sample = flatten(bare)
    assert "drive.left" not in sample
    assert "power.throttled_now" not in sample
    assert "cpu_temp_c" not in sample


def test_a_new_telemetry_field_becomes_a_channel_without_code_changes() -> None:
    # Plan 0009 acceptance: a sensor added to telemetry shows up in history on its own.
    class WithRange(Telemetry):
        range: dict[str, float]

    extended = WithRange(**TELEMETRY.model_dump(), range={"distance_m": 0.42})
    assert flatten(extended)["range.distance_m"] == 0.42
    assert channel_info("range.distance_m").group == "range"


def test_units_and_groups_for_known_channels() -> None:
    assert channel_info("drive.left").group == "tracks"
    assert channel_info("joint.camera_tilt").unit == "°"
    assert channel_info("power.throttled_now").group == "power"
    assert channel_info("video.bitrate_kbps").unit == "kbit/s"


def test_buffer_serves_columns_and_only_newer_samples() -> None:
    buffer = HistoryBuffer(seconds=60, hz=10)
    buffer.add(T0, {"a": 1.0})
    seq = buffer.add(T0 + 0.1, {"a": 2.0, "b": 5.0})
    buffer.add(T0 + 0.2, {"a": 3.0})
    full = buffer.snapshot()
    assert full.t == [T0, T0 + 0.1, T0 + 0.2]
    assert full.channels["a"].values == [1.0, 2.0, 3.0]
    assert full.channels["b"].values == [None, 5.0, None]
    newer = buffer.snapshot(since=seq)
    assert newer.t == [T0 + 0.2]
    assert newer.seq == 3


def test_buffer_keeps_only_its_window() -> None:
    buffer = HistoryBuffer(seconds=2, hz=10)  # 20 samples
    buffer.add_event(T0, "lease_granted")
    for i in range(50):
        buffer.add(T0 + i / 10, {"a": float(i)})
    snapshot = buffer.snapshot()
    assert len(snapshot.t) == 20
    assert snapshot.channels["a"].values[0] == 30.0
    assert snapshot.events == []  # older than the window


def test_session_round_trip_with_batched_writes(tmp_path: Path) -> None:
    logger = SessionLogger(tmp_path, header=lambda: {"commit": "abc123"})
    logger.start(T0)
    path = session_path(tmp_path, "2025-12-21-120000")
    for i in range(30):  # 3 seconds: under the 5 s batch, nothing written yet
        logger.sample(T0 + i / 10, i, {"a": float(i)})
    assert not path.exists()
    for i in range(30, 60):  # crosses 5 s: one flush
        logger.sample(T0 + i / 10, i, {"a": float(i)})
    assert path.exists()
    logger.event(T0 + 6, "estop_set", "")
    logger.stop(T0 + 6.5)
    records = read_session(path)
    assert records[0] == {"type": "header", "started_at": T0, "commit": "abc123"}
    samples = [r for r in records if r["type"] == "sample"]
    assert [r["values"] for r in samples] == [{"a": float(i)} for i in range(60)]
    assert records[-2]["code"] == "estop_set"
    assert records[-1] == {"type": "footer", "ended_at": T0 + 6.5}
    (summary,) = list_sessions(tmp_path)
    assert summary.id == "2025-12-21-120000"
    assert summary.duration_seconds == 6.0


def test_retention_drops_old_then_oldest_until_small_enough(tmp_path: Path) -> None:
    def make(sid: str, size: int, age_days: float) -> Path:
        path = session_path(tmp_path, sid)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * size)
        mtime = T0 - age_days * 86400
        os.utime(path, (mtime, mtime))
        return path

    ancient = make("2025-10-01-090000", 10, age_days=81)
    old = make("2025-12-01-090000", 400, age_days=20)
    mid = make("2025-12-10-090000", 400, age_days=11)
    new = make("2025-12-21-110000", 400, age_days=0.1)
    deleted = enforce_retention(tmp_path, now=T0, max_days=30, max_bytes=900)
    assert deleted == [ancient, old]
    assert mid.exists()
    assert new.exists()
