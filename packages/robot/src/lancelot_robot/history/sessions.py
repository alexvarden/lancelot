"""Session logs: one gzip JSON-lines file per driving session, kept within a time and size limit.

A session runs from a client taking control to control being released (or the client leaving).
Lines are buffered and written every few seconds, not ten times a second, to spare the SD card.
Each flush appends a gzip member; Python's gzip reads multi-member files as one stream.
"""

from __future__ import annotations

import gzip
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from lancelot_protocol.history import SessionSummary

from lancelot_robot.history.channels import Sample

FLUSH_SECONDS = 5.0
RETENTION_DAYS = 30
RETENTION_BYTES = 2 * 1024**3
SESSION_ID = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{6}$")


def session_id(started_at: float) -> str:
    """`YYYY-MM-DD-HHMMSS` in UTC: sortable, and safe to use in a URL and a path."""
    return time.strftime("%Y-%m-%d-%H%M%S", time.gmtime(started_at))


def session_path(root: Path, sid: str) -> Path:
    """Where a session's file lives: `root/YYYY-MM-DD/HHMMSS.jsonl.gz`."""
    return root / sid[:10] / f"{sid[11:]}.jsonl.gz"


@dataclass
class _Open:
    sid: str
    path: Path
    started_at: float
    pending: list[str] = field(default_factory=list)
    last_flush: float = 0.0


class SessionLogger:
    """Writes sessions under `root`. Time comes in as arguments; only `flush` touches the disk."""

    def __init__(self, root: Path, header: Callable[[], dict[str, object]]) -> None:
        self._root = root
        self._header = header
        self._open: _Open | None = None

    @property
    def active(self) -> bool:
        """Whether a session is being recorded."""
        return self._open is not None

    def start(self, now: float) -> None:
        """Begin a session (ends any open one first)."""
        self.stop(now)
        sid = session_id(now)
        self._open = _Open(sid, session_path(self._root, sid), now, last_flush=now)
        self._line({"type": "header", "started_at": now, **self._header()})

    def sample(self, t: float, seq: int, values: Sample) -> None:
        """Queue a sample; flush if the batch is due."""
        if self._open:
            self._line({"type": "sample", "t": t, "seq": seq, "values": values})
            if t - self._open.last_flush >= FLUSH_SECONDS:
                self.flush(t)

    def event(self, t: float, code: str, detail: str) -> None:
        """Queue an event."""
        if self._open:
            self._line({"type": "event", "t": t, "code": code, "detail": detail})

    def stop(self, now: float) -> None:
        """Close the open session, writing what is left."""
        if self._open:
            self._line({"type": "footer", "ended_at": now})
            self.flush(now)
            self._open = None

    def flush(self, now: float) -> None:
        """Append the queued lines as one gzip member."""
        session = self._open
        if not session or not session.pending:
            return
        session.path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(session.path, "at", encoding="utf-8") as handle:
            handle.write("".join(session.pending))
        session.pending.clear()
        session.last_flush = now

    def _line(self, record: dict[str, object]) -> None:
        assert self._open is not None
        self._open.pending.append(json.dumps(record, separators=(",", ":")) + "\n")


def read_session(path: Path) -> list[dict[str, object]]:
    """Every record in a session file, in order."""
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def list_sessions(root: Path) -> list[SessionSummary]:
    """Saved sessions, newest first. Length comes from the file's first and last timestamps."""
    summaries = []
    for path in sorted(root.glob("*/*.jsonl.gz"), reverse=True):
        sid = f"{path.parent.name}-{path.name.removesuffix('.jsonl.gz')}"
        records = read_session(path)
        times = [float(t) for r in records if isinstance(t := r.get("t"), int | float)]
        started = float(str(records[0].get("started_at", 0))) if records else 0.0
        summaries.append(
            SessionSummary(
                id=sid,
                started_at=started,
                duration_seconds=round(max(times, default=started) - started, 1),
                size_bytes=path.stat().st_size,
            )
        )
    return summaries


def enforce_retention(
    root: Path, now: float, max_days: int = RETENTION_DAYS, max_bytes: int = RETENTION_BYTES
) -> list[Path]:
    """Delete sessions older than `max_days`, then the oldest until under `max_bytes`."""
    files = sorted(root.glob("*/*.jsonl.gz"))  # names sort oldest first
    deleted = [f for f in files if f.stat().st_mtime < now - max_days * 86400]
    kept = [f for f in files if f not in deleted]
    total = sum(f.stat().st_size for f in kept)
    while kept and total > max_bytes:
        oldest = kept.pop(0)
        total -= oldest.stat().st_size
        deleted.append(oldest)
    for path in deleted:
        path.unlink()
    return deleted
