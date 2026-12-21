"""Behaviour tools: the LLM-facing contract.

The LLM picks a behaviour (approach, scan, retreat, halt, look); the harness compiles it into a
bounded sequence of `ClientMessage`s sent through the client → WS → `SafetyGovernor`. The LLM
never emits raw track speeds. This is the safety boundary (ADR 0013).

`gentle` (default): speed, duration, step size are fixed by the harness. `assertive`: the LLM
may set speed/duration, clamped by the governor. UI-gated.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Speed = Annotated[float, Field(ge=-1, le=1)]
# Approach only drives forwards, where the ultrasonic looks; there is no rear sensor.
ForwardSpeed = Annotated[float, Field(ge=0, le=1)]
Deg = Annotated[float, Field(ge=-180, le=180)]
HeadingDeg = Annotated[float, Field(ge=-180, le=180, description="Relative heading, 0 = ahead")]


class Tier(StrEnum):
    """Autonomy tier. `gentle` fixes params; `assertive` lets the LLM set them (clamped)."""

    GENTLE = "gentle"
    ASSERTIVE = "assertive"


class _Tool(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Halt(_Tool):
    """Stop and hold. No motion until the next directive."""

    type: Literal["halt"] = "halt"
    reason: str = Field(description="Why the loop is halting, in one short clause.")


class Approach(_Tool):
    """Move toward a relative heading (0 = ahead, 90 = right, -90 = left). Forwards only."""

    type: Literal["approach"] = "approach"
    heading_deg: HeadingDeg
    speed: ForwardSpeed | None = None
    seconds: float | None = Field(default=None, ge=0.1, le=5.0)


class Retreat(_Tool):
    """Turn away on the spot (speed > 0 turns right). Never reverses: no rear sensor.

    To get away from something, retreat, then approach in the new direction.
    """

    type: Literal["retreat"] = "retreat"
    # Turn speed; positive turns right, negative left. Its size is capped in every tier.
    speed: Speed | None = None
    seconds: float | None = Field(default=None, ge=0.1, le=5.0)


class Scan(_Tool):
    """Turn on the spot to look around, then hold."""

    type: Literal["scan"] = "scan"
    turn_speed: Speed | None = None
    seconds: float | None = Field(default=None, ge=0.1, le=5.0)


class Look(_Tool):
    """Aim a camera joint (cam_pan / cam_tilt) at a target angle."""

    type: Literal["look"] = "look"
    joint: str
    deg: Deg


class GoalMet(_Tool):
    """The loop declares the directive met. `check_goal` validates this.

    `objective` is what the harness can verify (obstacle_cleared, distance_reached, estop,
    lease, none). `reason` is the LLM's verbatim judgement, recorded, for what only vision can
    tell.
    """

    type: Literal["goal_met"] = "goal_met"
    objective: Literal["obstacle_cleared", "distance_reached", "none"] = "none"
    reason: str = Field(description="Verbatim reason the directive is met.")


Tool = Halt | Approach | Retreat | Scan | Look | GoalMet


# --- harness params: the `gentle`-tier fixed values -----------------------------------------


@dataclass
class GentleParams:
    """Fixed-safe motion params for `gentle` mode. The LLM picks *what*, not *how*.

    Values are conservative; `robot.toml` and the governor clamp further. Tuned in the prototype.
    """

    approach_speed: float = 0.5
    approach_seconds: float = 2.0
    retreat_turn_speed: float = 0.5
    retreat_seconds: float = 1.5
    scan_turn_speed: float = 0.3
    scan_seconds: float = 1.5
    # Maximum speed in `assertive` (LLM-set, clamped by the governor on the robot anyway).
    assertive_max_speed: float = 0.6
