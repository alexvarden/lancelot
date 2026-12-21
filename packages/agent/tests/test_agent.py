"""Tests for the agent loop contract checks (plan 0014 acceptance criteria).

- The LLM never emits raw track speeds in `gentle` mode (contract test).
- `check_goal` overrides a false "met" where the harness can verify objectively.
- The loop pursues a directive and stops, with every command through the client.
"""

from __future__ import annotations

import json

import pytest
from lancelot_agent.fakes import FakeRobotClient, make_telemetry
from lancelot_agent.graph import LoopConfig, run_loop
from lancelot_agent.llm import FakeLLMClient
from lancelot_agent.perceive import Detection, FakeDetector, perceive
from lancelot_agent.tools import GentleParams, Tier
from lancelot_protocol.messages import ObstacleReason


def _tool_call(name: str, args: dict[str, object]) -> dict[str, object]:
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"function": {"name": name, "arguments": json.dumps(args)}}],
    }


@pytest.mark.asyncio
async def test_gentle_tier_never_exceeds_cap() -> None:
    """The LLM picks behaviours; the harness fixes speeds in gentle. No raw track speeds."""
    client = FakeRobotClient(telemetry=make_telemetry())
    llm = FakeLLMClient(
        script=[
            _tool_call("approach", {"heading_deg": 0}),
            _tool_call("scan", {}),
            _tool_call("goal_met", {"objective": "obstacle_cleared", "reason": "done"}),
        ],
    )
    detector = FakeDetector(script=[[], [], []])
    config = LoopConfig(
        directive="test",
        tier=Tier.GENTLE,
        params=GentleParams(approach_speed=0.3, scan_turn_speed=0.3),
        max_steps=5,
        heartbeat_s=0.0,
    )
    results = await run_loop(client, llm, detector, config)

    assert len(results) == 3
    # Every move used the gentle-tier fixed speed, not a raw LLM speed.
    params = GentleParams()
    client.assert_gentle_speeds(params)
    # The approach sent forward=0.3 (the fixed gentle speed), not whatever the LLM might have set.
    assert client.moves[0].forward == pytest.approx(0.3)


@pytest.mark.asyncio
async def test_assertive_tier_lets_llm_set_speed() -> None:
    """In assertive, the LLM sets speed, clamped by the harness max."""
    client = FakeRobotClient(telemetry=make_telemetry())
    llm = FakeLLMClient(
        script=[
            _tool_call("approach", {"heading_deg": 0, "speed": 0.9, "seconds": 1.0}),
            _tool_call("goal_met", {"reason": "done"}),
        ],
    )
    detector = FakeDetector(script=[[], []])
    config = LoopConfig(
        directive="test",
        tier=Tier.ASSERTIVE,
        params=GentleParams(assertive_max_speed=0.6),
        max_steps=5,
        heartbeat_s=0.0,
    )
    results = await run_loop(client, llm, detector, config)

    assert len(results) == 2
    # The LLM asked for 0.9; the harness clamped to 0.6.
    assert client.moves[0].forward == pytest.approx(0.6)


@pytest.mark.asyncio
async def test_check_goal_overrides_false_met() -> None:
    """LLM says obstacle_cleared, but telemetry shows obstacle → harness overrides to not-met."""
    client = FakeRobotClient(
        telemetry=make_telemetry(obstacle=ObstacleReason.NEAR, distance_m=0.2),
    )
    llm = FakeLLMClient(
        script=[
            _tool_call("goal_met", {"objective": "obstacle_cleared", "reason": "all clear"}),
            _tool_call("halt", {"reason": "stuck"}),
        ],
    )
    detector = FakeDetector(script=[[], []])
    config = LoopConfig(
        directive="clear the obstacle",
        tier=Tier.GENTLE,
        max_steps=5,
        heartbeat_s=0.0,
    )
    results = await run_loop(client, llm, detector, config)

    # Step 0: LLM said met, harness overrode (obstacle still near) → not met, continues.
    assert results[0].goal_met is False
    assert "OVERRIDDEN" in results[0].action_summary
    # Step 1: halt → not met, loop ends (max steps or halt).
    assert len(results) >= 2


@pytest.mark.asyncio
async def test_check_goal_accepts_vision_only_met() -> None:
    """LLM says met with objective=none (vision-only) → harness can't verify, accepts."""
    client = FakeRobotClient(telemetry=make_telemetry())
    llm = FakeLLMClient(
        script=[_tool_call("goal_met", {"objective": "none", "reason": "I see the other room"})],
    )
    detector = FakeDetector(script=[[]])
    config = LoopConfig(
        directive="go to the other room", tier=Tier.GENTLE, max_steps=3, heartbeat_s=0.0
    )
    results = await run_loop(client, llm, detector, config)

    assert len(results) == 1
    assert results[0].goal_met is True
    assert "I see the other room" in results[0].action_summary


@pytest.mark.asyncio
async def test_loop_stops_on_goal_met() -> None:
    """The loop stops sending moves once the directive is met."""
    client = FakeRobotClient(telemetry=make_telemetry())
    llm = FakeLLMClient(
        script=[
            _tool_call("approach", {"heading_deg": 0}),
            _tool_call("goal_met", {"objective": "obstacle_cleared", "reason": "done"}),
            _tool_call("approach", {"heading_deg": 90}),  # should never run
        ],
    )
    detector = FakeDetector(script=[[], []])
    config = LoopConfig(directive="test", tier=Tier.GENTLE, max_steps=10, heartbeat_s=0.0)
    results = await run_loop(client, llm, detector, config)

    assert len(results) == 2  # stopped after goal_met
    assert results[1].goal_met is True
    # Only one move sent (the approach before goal_met).
    assert len(client.moves) == 1


@pytest.mark.asyncio
async def test_perceive_pre_digests_telemetry_and_detections() -> None:
    """The observation text contains telemetry + detections, not raw pixels."""
    dets = [
        Detection(
            cls="person", confidence=0.9, cx=0.5, cy=0.5, width=0.2, height=0.4, distance_m=1.5
        )
    ]
    detector = FakeDetector(script=[dets])
    obs = perceive(
        directive="follow the person",
        telemetry=make_telemetry(distance_m=1.5),
        frame=None,
        detector=detector,
    )
    text = obs.text
    assert "obstacle" in text
    assert "range: 1.50m" in text
    assert "person at centre" in text
    assert "follow the person" in obs.to_message()["content"]
