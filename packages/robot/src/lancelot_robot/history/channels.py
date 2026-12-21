"""Telemetry → named numeric channels.

Every number or flag in a telemetry message becomes a channel named by its path (`drive.left`,
`joint.camera_tilt`, `power.under_voltage_now`). Fields added to telemetry later become channels
on their own: that is the room for new sensors (plan 0009). Units and chart groups come from a
small table; anything unknown is grouped by its first name segment with no unit.
"""

from __future__ import annotations

from dataclasses import dataclass

from lancelot_protocol.messages import LeaseHolder, Telemetry

Sample = dict[str, float | None]

# Fields that aren't measurements: the message tag, its counter, and the per-viewer lease view.
SKIPPED = frozenset({"type", "seq", "lease", "obstacle"})
RENAMED_PREFIXES = {"joints": "joint"}
# Latched statuses, on all day once set: they belong on the control screen, not on a timeline.
NOT_CHANNELS = frozenset({"power.under_voltage_since_boot", "power.throttled_since_boot"})


@dataclass(frozen=True)
class ChannelInfo:
    unit: str
    group: str


KNOWN: dict[str, ChannelInfo] = {
    "drive.": ChannelInfo("speed", "tracks"),
    "joint.": ChannelInfo("°", "joints"),
    "cpu_temp_c": ChannelInfo("°C", "system"),
    "power.": ChannelInfo("flag", "power"),
    "estop": ChannelInfo("flag", "control"),
    "lease.held": ChannelInfo("flag", "control"),
    "video.bitrate_kbps": ChannelInfo("kbit/s", "video"),
    "video.viewers": ChannelInfo("viewers", "video"),
    "range.distance_m": ChannelInfo("m", "range"),
    "line.": ChannelInfo("flag", "line"),
    "obstacle": ChannelInfo("flag", "control"),
}


def channel_info(name: str) -> ChannelInfo:
    """Unit and group for a channel; unknown names group by their first segment."""
    for key, info in KNOWN.items():
        if name == key or (key.endswith(".") and name.startswith(key)):
            return info
    return ChannelInfo("", name.split(".", maxsplit=1)[0])


def flatten(telemetry: Telemetry) -> Sample:
    """Turn one telemetry message into channel values (flags as 0/1, missing parts skipped)."""
    sample: Sample = {"lease.held": 0.0 if telemetry.lease is LeaseHolder.NONE else 1.0}
    if telemetry.range is not None:  # a fitted sensor: the stop flag is meaningful, 0 or 1
        sample["obstacle"] = 0.0 if telemetry.obstacle is None else 1.0
    _walk(telemetry.model_dump(mode="python"), "", sample)
    return {name: value for name, value in sample.items() if name not in NOT_CHANNELS}


def _walk(value: object, path: str, out: Sample) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if not path and key in SKIPPED:
                continue
            name = RENAMED_PREFIXES.get(key, key) if not path else key
            _walk(child, f"{path}{name}." if isinstance(child, dict) else f"{path}{name}", out)
    elif isinstance(value, bool):
        out[path] = 1.0 if value else 0.0
    elif isinstance(value, int | float):
        out[path] = float(value)
