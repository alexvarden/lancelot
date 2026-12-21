"""Motion safety rules the harness must keep, whatever the LLM asks (review 2026-12-21).

The robot has no rear sensor, so nothing may reverse: forward only through `approach` (where
the ultrasonic and obstacle stop look), and `retreat` turns away on the spot.
"""

from __future__ import annotations

import pytest
from lancelot_agent.behaviours import compile_tool
from lancelot_agent.tools import Approach, GentleParams, Retreat, Scan, Tier
from pydantic import ValidationError

PARAMS = GentleParams()


@pytest.mark.parametrize("tier", [Tier.GENTLE, Tier.ASSERTIVE])
@pytest.mark.parametrize("speed", [-1.0, -0.3, 0.0, 0.4, 1.0])
@pytest.mark.parametrize("heading", [-180, -120, -90, -30, 0, 45, 90, 135, 180])
def test_approach_never_reverses(tier: Tier, speed: float, heading: float) -> None:
    # model_construct skips validation (which already rejects a negative speed), to prove the
    # compiler holds the rule on its own too.
    tool = Approach.model_construct(heading_deg=heading, speed=speed, seconds=None)
    compiled = compile_tool(tool, tier, PARAMS)
    assert all(m.forward >= 0 for m in compiled.messages), compiled.summary


@pytest.mark.parametrize("tier", [Tier.GENTLE, Tier.ASSERTIVE])
@pytest.mark.parametrize("speed", [None, -1.0, -0.4, 0.4, 1.0])
def test_retreat_turns_away_and_never_moves_forward_or_back(
    tier: Tier, speed: float | None
) -> None:
    compiled = compile_tool(Retreat(speed=speed), tier, PARAMS)
    (move,) = compiled.messages
    assert move.forward == 0
    assert move.turn != 0
    assert abs(move.turn) <= max(PARAMS.assertive_max_speed, PARAMS.retreat_turn_speed)


@pytest.mark.parametrize("speed", [-1.0, 1.0])
def test_assertive_turn_speeds_are_capped_both_ways(speed: float) -> None:
    for tool in (Scan(turn_speed=speed), Retreat(speed=speed)):
        (move,) = compile_tool(tool, Tier.ASSERTIVE, PARAMS).messages
        assert abs(move.turn) <= PARAMS.assertive_max_speed


def test_a_negative_approach_speed_is_rejected_at_the_contract() -> None:
    with pytest.raises(ValidationError):
        Approach(heading_deg=0, speed=-0.5)
