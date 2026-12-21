"""The control loop step: ask the governor what the hardware should do, then tell the hardware.

Synchronous and clock-free, so tests drive it with exact timestamps. The server calls `step`
on a timer.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from lancelot_protocol.config import JointName
from lancelot_protocol.messages import EventCode, TrackSpeeds

from lancelot_robot.hal.ports import Hardware
from lancelot_robot.safety import Outputs, SafetyGovernor
from lancelot_robot.sensors import RangeFilter


@dataclass
class ControlLoop:
    """Applies the governor's outputs to the hardware, one step at a time."""

    governor: SafetyGovernor
    hardware: Hardware
    range_filter: RangeFilter | None = None
    pending_events: list[EventCode] = field(default_factory=list)
    _last_drive: TrackSpeeds | None = None
    _last_joints: dict[JointName, float] = field(default_factory=dict)
    latest: Outputs | None = None

    def step(self, now_seconds: float) -> Outputs:
        """Advance the governor to `now_seconds` and write any changed outputs."""
        if self.hardware.range and self.range_filter:
            self.range_filter.add(now_seconds, self.hardware.range.read())
            self.governor.observe_range(self.range_filter.nearest(now_seconds))
        outputs = self.governor.tick(now_seconds)
        self.pending_events.extend(outputs.events)
        self._apply_drive(outputs.drive)
        self._apply_joints(outputs.joints)
        self.latest = outputs
        return outputs

    def _apply_drive(self, speeds: TrackSpeeds | None) -> None:
        # Only write on change: the real driver touches GPIO, and repeats add nothing.
        if self.hardware.drive and speeds is not None and speeds != self._last_drive:
            self.hardware.drive.set_speeds(speeds)
            self._last_drive = speeds

    def _apply_joints(self, joints: dict[JointName, float]) -> None:
        if not self.hardware.servos:
            return
        for name, deg in joints.items():
            if self._last_joints.get(name) != deg:
                self.hardware.servos.set_angle(name, deg)
                self._last_joints[name] = deg

    def take_events(self) -> list[EventCode]:
        """Events since the last call (obstacle stop and clear), for the history and session log."""
        events, self.pending_events = self.pending_events, []
        return events

    def range_display(self, now_seconds: float) -> float | None:
        """The distance to show people (median of recent readings), if a range sensor is fitted."""
        return self.range_filter.display(now_seconds) if self.range_filter else None
