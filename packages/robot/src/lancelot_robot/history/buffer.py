"""The rolling history the robot keeps in memory and serves at `/api/history`."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from lancelot_protocol.history import Channel, HistoryEvent, HistoryResponse

from lancelot_robot.history.channels import Sample, channel_info

DEFAULT_SECONDS = 600
DEFAULT_HZ = 10


@dataclass(frozen=True)
class StoredSample:
    seq: int
    t: float
    values: Sample


class HistoryBuffer:
    """The last `seconds` of samples at `hz`, plus events in that window. Time is passed in."""

    def __init__(self, seconds: int = DEFAULT_SECONDS, hz: int = DEFAULT_HZ) -> None:
        self._seconds = seconds
        self._samples: deque[StoredSample] = deque(maxlen=seconds * hz)
        self._events: deque[HistoryEvent] = deque()
        self._seq = 0

    def add(self, t: float, values: Sample) -> int:
        """Store a sample and return its sequence number."""
        self._seq += 1
        self._samples.append(StoredSample(self._seq, t, values))
        self._drop_old_events(t)
        return self._seq

    def add_event(self, t: float, code: str, detail: str = "") -> None:
        """Record an event on the timeline."""
        self._events.append(HistoryEvent(t=t, code=code, detail=detail))

    def snapshot(self, since: int = 0) -> HistoryResponse:
        """Samples newer than `since`, column by column; channels are the union of their keys."""
        rows = [s for s in self._samples if s.seq > since]
        names = sorted({name for row in rows for name in row.values})
        channels = {
            name: Channel(
                unit=channel_info(name).unit,
                group=channel_info(name).group,
                values=[row.values.get(name) for row in rows],
            )
            for name in names
        }
        first_t = rows[0].t if rows else float("inf")
        return HistoryResponse(
            seq=self._seq,
            t=[row.t for row in rows],
            channels=channels,
            events=[e for e in self._events if e.t >= first_t],
        )

    def _drop_old_events(self, now: float) -> None:
        while self._events and self._events[0].t < now - self._seconds:
            self._events.popleft()
