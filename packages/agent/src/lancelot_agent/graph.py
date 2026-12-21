"""The agent loop: observe → perceive → reason → check_goal → act, once per heartbeat.

The harness orchestrates; the LLM decides at decision points. Each cycle reads the latest
telemetry (the client keeps it current in the background), grabs a frame, pre-digests both into
an observation, makes one LLM call, validates the tool call against the tool models, checks any
"goal met" claim against what the harness can verify, and sends the compiled behaviour. Invalid
output becomes a `Halt`: rejected and recorded, never repaired.

Waking on telemetry events instead of a fixed heartbeat is plan 0014 work not yet done.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

import numpy as np
from lancelot_client import encode_image_png_b64
from lancelot_protocol.messages import Telemetry
from pydantic import ValidationError

from lancelot_agent.behaviours import compile_tool, send_compiled
from lancelot_agent.llm import LLMClient, Usage
from lancelot_agent.perceive import Detector, Observation, perceive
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

log = logging.getLogger("lancelot.agent")

SYSTEM_PROMPT = (
    "You are a robot control agent. You receive a directive and a pre-digested observation "
    "(telemetry + detections). You pick ONE action: approach a heading, retreat (turn away), "
    "scan, halt, or declare the goal met. The harness compiles your choice into safe motion "
    "commands. You never set raw track speeds. Be decisive: one tool call per turn."
)

# The tools the LLM may call, by the name it calls them. `look` needs the joint names from the
# robot's config before it can be offered; until then the LLM can't aim the camera.
LLM_TOOLS: dict[str, type[Halt | Approach | Retreat | Scan | GoalMet]] = {
    "halt": Halt,
    "approach": Approach,
    "retreat": Retreat,
    "scan": Scan,
    "goal_met": GoalMet,
}


@runtime_checkable
class ClientProtocol(Protocol):
    """The client interface the loop needs.

    The real `RobotClient` and `FakeRobotClient` satisfy it.
    """

    @property
    def telemetry(self) -> Telemetry | None: ...

    async def move(self, forward: float, turn: float, duration_s: float | None = None) -> None: ...
    async def joint(self, name: str, deg: float) -> None: ...
    async def frame(self, width: int = 320) -> np.ndarray | None: ...


@dataclass
class LoopConfig:
    """Static config for a loop run."""

    directive: str
    context: str = ""
    tier: Tier = Tier.GENTLE
    params: GentleParams = field(default_factory=GentleParams)
    frame_width: int = 320
    max_steps: int = 50
    heartbeat_s: float = 1.0


@dataclass
class LoopResult:
    """One cycle's outcome, for the runner to print or log."""

    step: int
    observation_text: str
    tool_name: str
    action_summary: str
    goal_met: bool
    usage: dict[str, Any] | None = None  # Any: JSON-ready values for the usage log


@dataclass(frozen=True)
class GoalCheck:
    """The harness's verdict on a tool call: is the directive met, and was the LLM overruled?"""

    met: bool
    override_reason: str = ""


def tool_schema_for_llm() -> list[dict[str, Any]]:  # Any: JSON Schema for Ollama
    """The Ollama tool definitions, generated from the same models that validate the replies."""
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": model.__doc__ or name,
                "parameters": _parameters(model),
            },
        }
        for name, model in LLM_TOOLS.items()
    ]


def _parameters(model: type[Tool]) -> dict[str, Any]:  # Any: JSON Schema
    schema = model.model_json_schema()
    properties = {k: v for k, v in schema.get("properties", {}).items() if k != "type"}
    required = [k for k in schema.get("required", []) if k != "type"]
    return {"type": "object", "properties": properties, "required": required}


def parse_tool(message: dict[str, Any]) -> Tool:  # Any: the LLM's reply, unvalidated
    """The LLM's first tool call as a validated `Tool`. Anything invalid becomes a `Halt`."""
    calls = message.get("tool_calls") or []
    if not calls:
        return Halt(reason="no tool call")
    function = calls[0].get("function", {})
    name = str(function.get("name", ""))
    model = LLM_TOOLS.get(name)
    if model is None:
        log.warning("unknown tool: %s", name)
        return Halt(reason=f"unknown tool {name}")
    arguments = _arguments(function.get("arguments", {}))
    if arguments is None:
        log.warning("bad tool args (not a JSON object) for %s", name)
        return Halt(reason=f"bad {name} args")
    try:
        return model.model_validate({k: v for k, v in arguments.items() if k != "type"})
    except ValidationError as error:
        log.warning("bad tool args for %s: %s", name, error)
        return Halt(reason=f"bad {name} args")


def _arguments(raw: object) -> dict[str, Any] | None:  # Any: JSON values
    """Tool arguments arrive as an object or as a JSON string, depending on the model."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return None
    return raw if isinstance(raw, dict) else None


def check_goal(tool: Tool, telemetry: Telemetry | None) -> GoalCheck:
    """Validate the LLM's `goal_met` against what the harness can verify.

    `obstacle_cleared` with an obstacle still in telemetry is overruled. `distance_reached` and
    `none` are the LLM's judgement, recorded: the harness has no distance or room signal yet
    (handover finding 3: it claimed the other room after 0.2 m of a 3 m trip).
    """
    if not isinstance(tool, GoalMet):
        return GoalCheck(met=False)
    if tool.objective == "obstacle_cleared" and telemetry and telemetry.obstacle is not None:
        return GoalCheck(False, f"harness override: obstacle still {telemetry.obstacle.value}")
    return GoalCheck(met=True)


@dataclass
class _Run:
    """One loop run's collaborators and conversation."""

    client: ClientProtocol
    llm: LLMClient
    detector: Detector
    config: LoopConfig
    messages: list[dict[str, Any]] = field(  # Any: chat messages in Ollama's format
        default_factory=lambda: [{"role": "system", "content": SYSTEM_PROMPT}]
    )

    async def cycle(self, step: int) -> LoopResult:
        """One observe → perceive → reason → check_goal → act cycle."""
        telemetry = self.client.telemetry
        frame = await self.client.frame(self.config.frame_width)
        observation = perceive(
            self.config.directive, telemetry, frame, self.detector, self.config.context
        )
        tool, usage = self._reason(observation, frame)
        verdict = check_goal(tool, telemetry)
        compiled = compile_tool(tool, self.config.tier, self.config.params)
        if not verdict.met:
            await send_compiled(
                self.client, compiled, look=tool if isinstance(tool, Look) else None
            )
        summary = f"OVERRIDDEN: {verdict.override_reason}" if verdict.override_reason else None
        return LoopResult(
            step=step,
            observation_text=observation.text,
            tool_name=tool.type,
            action_summary=summary or compiled.summary,
            goal_met=verdict.met,
            usage={
                "model": usage.model,
                "tokens": usage.total_tokens,
                "latency_s": usage.latency_s,
            },
        )

    def _reason(self, observation: Observation, frame: np.ndarray | None) -> tuple[Tool, Usage]:
        self.messages.append(observation.to_message())
        images = [encode_image_png_b64(frame)] if frame is not None else None
        message, usage = self.llm.call(self.messages, tools=tool_schema_for_llm(), images=images)
        self.messages.append(message)
        return parse_tool(message), usage


async def run_loop(
    client: ClientProtocol,
    llm: LLMClient,
    detector: Detector,
    config: LoopConfig,
    on_step: Callable[[LoopResult], None] | None = None,
) -> list[LoopResult]:
    """Run cycles until the directive is met or `max_steps`; each result goes to `on_step`."""
    run = _Run(client, llm, detector, config)
    results: list[LoopResult] = []
    for step in range(config.max_steps):
        result = await run.cycle(step)
        results.append(result)
        if on_step is not None:
            on_step(result)
        if result.goal_met:
            log.info("directive met at step %d: %s", step, result.action_summary)
            break
        await asyncio.sleep(config.heartbeat_s)
    return results


__all__ = [
    "LLM_TOOLS",
    "GoalCheck",
    "LoopConfig",
    "LoopResult",
    "check_goal",
    "parse_tool",
    "run_loop",
    "tool_schema_for_llm",
]
