"""The safety governor: every command passes through here before it reaches hardware.

Pure logic. Time comes in as an argument, so tests drive it with exact timestamps. The rules:

- Only the lease holder may drive or move joints. E-stop is open to every client.
- Drive commands expire after `deadman_seconds`. Silence, or a dropped link, means stop.
- E-stop latches: motion is refused until it is cleared.
- Speeds are capped by `max_speed`; joint targets are clamped to their limits and approached no
  faster than `max_deg_per_second`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import NewType

from lancelot_protocol.config import DriveConfig, JointName, RobotConfig, ServoJoint
from lancelot_protocol.messages import (
    Drive,
    EventCode,
    LeaseHolder,
    Move,
    MoveJoint,
    TrackSpeeds,
)

ClientId = NewType("ClientId", str)

STOPPED = TrackSpeeds(left=0, right=0)


@dataclass(frozen=True)
class Decision:
    """The governor's answer to one command."""

    accepted: bool
    code: EventCode | None = None
    detail: str = ""


ACCEPTED = Decision(accepted=True)


@dataclass(frozen=True)
class Outputs:
    """What the hardware should be doing right now."""

    drive: TrackSpeeds | None
    joints: dict[JointName, float]


class SafetyGovernor:
    """Owns every rule between a command and the hardware. See the module docstring."""

    def __init__(self, config: RobotConfig, now_seconds: float) -> None:
        self._config = config
        self._joints: dict[JointName, ServoJoint] = {
            j.name: j for j in (config.servos.joints if config.servos else ())
        }
        self._holder: ClientId | None = None
        self._estop = False
        self._drive_target = STOPPED
        self._drive_updated_at: float | None = None
        self._joint_targets = {name: j.centre_deg for name, j in self._joints.items()}
        self._joint_positions = dict(self._joint_targets)
        self._last_tick = now_seconds

    @property
    def holder(self) -> ClientId | None:
        """Who holds the lease, if anyone."""
        return self._holder

    @property
    def estop_active(self) -> bool:
        """Whether an e-stop is latched."""
        return self._estop

    def lease_for(self, client: ClientId) -> LeaseHolder:
        """Who holds the lease, as `client` should see it."""
        if self._holder is None:
            return LeaseHolder.NONE
        return LeaseHolder.YOU if self._holder == client else LeaseHolder.OTHER

    def acquire(self, client: ClientId) -> Decision:
        """Grant the lease if it is free or already `client`'s."""
        if self._holder not in (None, client):
            return Decision(False, EventCode.LEASE_REFUSED, "another client holds the lease")
        self._holder = client
        return Decision(True, EventCode.LEASE_GRANTED)

    def release(self, client: ClientId) -> Decision:
        """Free the lease and stop the drive."""
        if self._holder != client:
            return Decision(False, EventCode.NOT_LEASE_HOLDER)
        self._holder = None
        self._drive_target = STOPPED
        return Decision(True, EventCode.LEASE_RELEASED)

    def disconnect(self, client: ClientId) -> None:
        """Treat a dropped client as releasing its lease."""
        if self._holder == client:
            self.release(client)

    def drive(self, client: ClientId, command: Drive, now_seconds: float) -> Decision:
        """Set capped track speeds, valid until the deadman expires."""
        if self._config.drive is None:
            return Decision(False, EventCode.NOT_FITTED, "no drive fitted")
        refusal = self._motion_refusal(client)
        if refusal:
            return refusal
        drive = self._config.drive
        spinning = command.left * command.right < 0
        cap = drive.max_turn_speed if spinning else drive.max_speed
        self._drive_target = TrackSpeeds(left=command.left * cap, right=command.right * cap)
        self._drive_updated_at = now_seconds
        return ACCEPTED

    def move(self, client: ClientId, command: Move, now_seconds: float) -> Decision:
        """Mix forward and turn into track speeds, then treat it like `drive`."""
        if self._config.drive is None:
            return Decision(False, EventCode.NOT_FITTED, "no drive fitted")
        refusal = self._motion_refusal(client)
        if refusal:
            return refusal
        self._drive_target = mix_move(command, self._config.drive)
        self._drive_updated_at = now_seconds
        return ACCEPTED

    def move_joint(self, client: ClientId, command: MoveJoint) -> Decision:
        """Set a clamped target for a joint."""
        joint = self._joints.get(command.name)
        if joint is None:
            return Decision(False, EventCode.UNKNOWN_JOINT, command.name)
        refusal = self._motion_refusal(client)
        if refusal:
            return refusal
        self._joint_targets[joint.name] = min(max(command.deg, joint.min_deg), joint.max_deg)
        return ACCEPTED

    def estop(self) -> Decision:
        """Stop the drive, freeze joints where they are, and latch."""
        self._estop = True
        self._drive_target = STOPPED
        self._joint_targets = dict(self._joint_positions)
        return Decision(True, EventCode.ESTOP_SET)

    def clear_estop(self, client: ClientId) -> Decision:
        """Unlatch, if `client` holds the lease or nobody does."""
        if self._holder not in (None, client):
            return Decision(False, EventCode.NOT_LEASE_HOLDER)
        self._estop = False
        return Decision(True, EventCode.ESTOP_CLEARED)

    def tick(self, now_seconds: float) -> Outputs:
        """Advance joint slew and the deadman to `now_seconds`; return what hardware should do."""
        elapsed = max(0.0, now_seconds - self._last_tick)
        self._last_tick = now_seconds
        for name, joint in self._joints.items():
            self._joint_positions[name] = _step_towards(
                self._joint_positions[name],
                self._joint_targets[name],
                joint.max_deg_per_second * elapsed,
            )
        drive = self._current_drive(now_seconds) if self._config.drive else None
        return Outputs(drive=drive, joints=dict(self._joint_positions))

    def _current_drive(self, now_seconds: float) -> TrackSpeeds:
        if self._estop or self._drive_updated_at is None:
            return STOPPED
        if now_seconds - self._drive_updated_at > self._config.safety.deadman_seconds:
            return STOPPED
        return self._drive_target

    def _motion_refusal(self, client: ClientId) -> Decision | None:
        if self._estop:
            return Decision(False, EventCode.ESTOP_ACTIVE)
        if self._holder != client:
            return Decision(False, EventCode.NOT_LEASE_HOLDER)
        return None


def mix_move(command: Move, drive: DriveConfig) -> TrackSpeeds:
    """Arcade mix: left = forward + turn, right = forward - turn, scaled back into -1..1.

    The cap blends from `max_speed` (straight) to `max_turn_speed` (turning on the spot) by how
    much of the command is turn, because skid-steer turns need more power than rolling.
    """
    left = command.forward + command.turn
    right = command.forward - command.turn
    largest = max(abs(left), abs(right), 1.0)
    effort = abs(command.forward) + abs(command.turn)
    turn_share = abs(command.turn) / effort if effort else 0.0
    cap = drive.max_speed + (drive.max_turn_speed - drive.max_speed) * turn_share
    return TrackSpeeds(left=left / largest * cap, right=right / largest * cap)


def _step_towards(position: float, target: float, max_step: float) -> float:
    if abs(target - position) <= max_step:
        return target
    return position + max_step if target > position else position - max_step
