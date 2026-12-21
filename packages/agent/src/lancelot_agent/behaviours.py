"""Behaviour compilers: a behaviour tool call → a bounded `ClientMessage` sequence.

The LLM picks a behaviour; the harness compiles it. In `gentle` mode the harness fixes speed,
duration and step size, so the LLM never emits raw track speeds. In `assertive` the LLM may set
them, clamped here and again by the governor on the robot. Every message goes through the client
→ WS → `SafetyGovernor`; nothing reaches hardware directly.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from lancelot_protocol.messages import Move

from lancelot_agent.tools import (
    Approach,
    GentleParams,
    GoalMet,
    Halt,
    Look,
    Retreat,
    Scan,
    Tier,
    Tool,
)

if TYPE_CHECKING:
    from lancelot_agent.graph import ClientProtocol


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _heading_to_turn(forward: float, heading_deg: float) -> Move:
    """Mix a relative heading into a `move(forward, turn)` command.

    A heading of 0° is straight ahead; ±90° is a turn on the spot; ±180° reverses. The turn
    component is the sine of the heading scaled so a full side-on is ±1. Forward is cosine,
    clamped to ≥ 0 — we don't reverse blind (no rear sensor); a heading past 90° turns first.
    """
    rad = math.radians(heading_deg)
    turn = math.sin(rad)  # -1..1
    fwd = max(0.0, math.cos(rad) * forward)  # never negative, whatever the speed's sign
    return Move(forward=fwd, turn=turn)


@dataclass
class CompiledMove:
    """A compiled behaviour: the messages to send, plus a human-readable summary."""

    messages: list[Move]
    summary: str
    # How long the motion should run for. The client re-sends at 5 Hz for this long;
    # the robot's deadman stops it after that (or sooner if the client dies).
    duration_s: float = 0.0


def compile_tool(tool: Tool, tier: Tier, params: GentleParams) -> CompiledMove:
    """Compile one behaviour tool call into the messages to send. Pure: no side effects.

    The caller sends the messages through `RobotClient`. `GoalMet` and `Halt` compile to an
    empty list (the harness holds the robot by not sending; the deadman stops it).
    """
    if isinstance(tool, Halt):
        return CompiledMove([], f"halt: {tool.reason}")
    if isinstance(tool, GoalMet):
        return CompiledMove([], f"goal_met ({tool.objective}): {tool.reason}")
    if isinstance(tool, Look):
        # `Look` sends a joint command, not a move. Handled by the caller via `client.joint`.
        return CompiledMove([], f"look {tool.joint} -> {tool.deg} deg")
    if isinstance(tool, Approach):
        speed, seconds = _resolve(
            tier,
            params,
            Timing(tool.speed, tool.seconds),
            Timing(params.approach_speed, params.approach_seconds),
        )
        speed = max(0.0, speed)  # approach only ever drives forwards, where the sensor looks
        move = _heading_to_turn(speed, tool.heading_deg)
        return CompiledMove(
            [move],
            f"approach heading {tool.heading_deg}° @ {speed:.2f} for {seconds:.1f}s",
            duration_s=seconds,
        )
    if isinstance(tool, Retreat):
        speed, seconds = _resolve(
            tier,
            params,
            Timing(tool.speed, tool.seconds),
            Timing(params.retreat_turn_speed, params.retreat_seconds),
        )
        # Turn away on the spot. No rear sensor, so retreat never reverses (plan 0011 safety rule).
        return CompiledMove(
            [Move(forward=0.0, turn=speed)],
            f"retreat: turn {speed:+.2f} for {seconds:.1f}s",
            duration_s=seconds,
        )
    if isinstance(tool, Scan):
        speed, seconds = _resolve(
            tier,
            params,
            Timing(tool.turn_speed, tool.seconds),
            Timing(params.scan_turn_speed, params.scan_seconds),
        )
        return CompiledMove(
            [Move(forward=0.0, turn=speed)],
            f"scan @ turn {speed:.2f} for {seconds:.1f}s",
            duration_s=seconds,
        )
    # Unreachable: Tool is a closed union.
    raise TypeError(f"unknown tool: {tool!r}")


@dataclass(frozen=True)
class Timing:
    """A speed and how long to hold it.

    Either what the LLM asked for (each may be unset) or the harness's gentle default.
    """

    speed: float | None
    seconds: float | None


def _resolve(
    tier: Tier, params: GentleParams, asked: Timing, gentle: Timing
) -> tuple[float, float]:
    """In `gentle` the harness fixes both. In `assertive` the LLM sets them, clamped."""
    default_speed = gentle.speed or 0.0
    default_seconds = gentle.seconds or 0.0
    if tier is Tier.GENTLE:
        return default_speed, default_seconds
    cap = params.assertive_max_speed
    speed = _clamp(asked.speed if asked.speed is not None else default_speed, -cap, cap)
    seconds = _clamp(asked.seconds if asked.seconds is not None else default_seconds, 0.1, 5.0)
    return speed, seconds


async def send_compiled(
    client: ClientProtocol, compiled: CompiledMove, look: Look | None = None
) -> None:
    """Send a compiled behaviour's messages through the client. `look` sends a joint command."""
    for move in compiled.messages:
        await client.move(move.forward, move.turn, duration_s=compiled.duration_s or None)
    if look is not None:
        await client.joint(look.joint, look.deg)


__all__ = ["CompiledMove", "compile_tool", "send_compiled"]
