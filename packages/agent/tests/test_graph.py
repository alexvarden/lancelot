"""The loop's contract with the LLM: the schema it sees, how replies are validated, and when the
harness overrules a "goal met" (review 2026-12-21: none of this was tested directly)."""

from __future__ import annotations

import json

import pytest
from lancelot_agent.fakes import make_telemetry
from lancelot_agent.graph import LLM_TOOLS, check_goal, parse_tool, tool_schema_for_llm
from lancelot_agent.tools import Approach, GoalMet, Halt, Retreat, Scan
from lancelot_protocol.messages import ObstacleReason


def _reply(name: str, arguments: object) -> dict[str, object]:
    return {
        "role": "assistant",
        "tool_calls": [{"function": {"name": name, "arguments": arguments}}],
    }


def test_the_schema_offers_every_llm_tool_without_the_type_tag() -> None:
    schema = {t["function"]["name"]: t["function"] for t in tool_schema_for_llm()}
    assert set(schema) == {"halt", "approach", "retreat", "scan", "goal_met"}
    for function in schema.values():
        assert "type" not in function["parameters"]["properties"]
        assert function["description"]
    assert schema["approach"]["parameters"]["required"] == ["heading_deg"]


def test_the_schema_tells_the_llm_approach_is_forwards_only() -> None:
    (approach,) = [t for t in tool_schema_for_llm() if t["function"]["name"] == "approach"]
    speed = approach["function"]["parameters"]["properties"]["speed"]
    assert {"minimum": 0, "maximum": 1}.items() <= speed["anyOf"][0].items()


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        (_reply("approach", {"heading_deg": 30}), Approach(heading_deg=30)),
        (
            _reply("approach", json.dumps({"heading_deg": -10, "speed": 0.4})),
            Approach(heading_deg=-10, speed=0.4),
        ),
        (_reply("retreat", {"speed": -0.5}), Retreat(speed=-0.5)),
        (_reply("scan", "{}"), Scan()),
        (_reply("goal_met", {"objective": "none", "reason": "here"}), GoalMet(reason="here")),
        (_reply("halt", {"reason": "unsure", "type": "halt"}), Halt(reason="unsure")),
    ],
)
def test_valid_tool_calls_parse_to_tools(reply: dict[str, object], expected: object) -> None:
    assert parse_tool(reply) == expected


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        ({"role": "assistant", "content": "I think I'll go left"}, "no tool call"),
        (_reply("fly", {}), "unknown tool fly"),
        (_reply("look", {"joint": "cam_pan", "deg": 10}), "unknown tool look"),
        (_reply("approach", "{not json"), "bad approach args"),
        (_reply("approach", "[1, 2]"), "bad approach args"),
        (_reply("approach", {"heading_deg": 0, "speed": -1}), "bad approach args"),
        (_reply("approach", {"heading_deg": 0, "warp": 9}), "bad approach args"),
        (_reply("scan", {"seconds": 60}), "bad scan args"),
    ],
)
def test_invalid_replies_fail_safe_to_halt(reply: dict[str, object], reason: str) -> None:
    assert parse_tool(reply) == Halt(reason=reason)


def test_only_goal_met_can_meet_the_goal() -> None:
    assert not check_goal(Approach(heading_deg=0), make_telemetry()).met


def test_obstacle_cleared_is_overruled_while_telemetry_shows_an_obstacle() -> None:
    claim = GoalMet(objective="obstacle_cleared", reason="clear now")
    verdict = check_goal(claim, make_telemetry(obstacle=ObstacleReason.NEAR, distance_m=0.2))
    assert not verdict.met
    assert verdict.override_reason == "harness override: obstacle still near"
    assert check_goal(claim, make_telemetry()).met


@pytest.mark.parametrize("objective", ["distance_reached", "none"])
def test_unverifiable_claims_stand_for_now(objective: str) -> None:
    # Handover finding 3: the harness has no distance or room signal to check these against.
    claim = GoalMet.model_validate({"objective": objective, "reason": "here"})
    assert check_goal(claim, make_telemetry(obstacle=ObstacleReason.NEAR, distance_m=0.2)).met


def test_every_llm_tool_is_a_distinct_model() -> None:
    assert len(set(LLM_TOOLS.values())) == len(LLM_TOOLS)
