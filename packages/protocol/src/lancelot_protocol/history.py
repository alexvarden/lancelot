"""History and saved sessions, as `/api/history` and `/api/sessions` serve them (plan 0009)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class _Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, json_schema_serialization_defaults_required=True
    )


class Channel(_Model):
    """One named numeric series. `group` decides which chart it is drawn on."""

    unit: str
    group: str
    values: list[float | None]


class HistoryEvent(_Model):
    t: float
    code: str
    detail: str


class HistoryResponse(_Model):
    """Column-oriented: `t` (unix seconds) and one value list per channel, aligned with `t`.

    `seq` is the last sample's sequence number: pass it back as `since` to get only newer samples.
    """

    seq: int
    t: list[float]
    channels: dict[str, Channel]
    events: list[HistoryEvent]


class SessionSummary(_Model):
    id: str
    started_at: float
    duration_seconds: float
    size_bytes: int
