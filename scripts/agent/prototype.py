"""Prototype runner for the agent loop (plan 0014).

Runs the loop against `make dev` (fake hardware + test pattern) or fully offline with a fake
robot client and a scripted LLM. Prints each perceive/reason/check_goal/act step.

Usage:
    # Fully offline (no robot, no Ollama, no camera): scripted LLM, scripted detections.
    uv run python -m scripts.agent.prototype --offline --directive "drive toward open space"

    # Against make dev (fake robot on :8000, test-pattern RTSP on :8554), real Ollama LLM.
    uv run python -m scripts.agent.prototype --directive "drive toward open space"

    # Against make dev with a scripted LLM (no Ollama needed), to see the loop mechanics.
    uv run python -m scripts.agent.prototype --scripted --directive "drive toward open space"
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from lancelot_agent.fakes import FakeRobotClient, make_telemetry
from lancelot_agent.graph import LoopConfig, LoopResult, run_loop
from lancelot_agent.llm import FakeLLMClient, LLMClient, Manifest, OllamaClient
from lancelot_agent.perceive import Detection, Detector, FakeDetector, SimDetector
from lancelot_agent.tools import GentleParams, Tier
from lancelot_agent.yolo import YoloDetector  # loads torch: ~0.6 s warm, ~8 s cold
from lancelot_client import RobotClient
from lancelot_protocol.messages import ObstacleReason


def _print_step(result: LoopResult) -> None:
    print(f"\n--- step {result.step} ---")
    print(f"observation:\n{result.observation_text}")
    print(f"tool: {result.tool_name}")
    print(f"action: {result.action_summary}")
    print(f"goal_met: {result.goal_met}")
    if result.usage:
        print(
            f"usage: {result.usage['model']} {result.usage['tokens']}t"
            f" {result.usage['latency_s']:.2f}s"
        )


def _scripted_llm() -> FakeLLMClient:
    """A canned LLM that approaches, scans, then declares the goal met."""

    def tool_call(name: str, args: dict[str, object]) -> dict[str, object]:
        return {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"function": {"name": name, "arguments": json.dumps(args)}}],
        }

    script = [
        tool_call("scan", {}),
        tool_call("approach", {"heading_deg": 0}),
        tool_call("approach", {"heading_deg": -30}),
        tool_call("goal_met", {"objective": "obstacle_cleared", "reason": "open space ahead"}),
    ]
    return FakeLLMClient(script=script, model="fake-scripted")


def _scripted_detector() -> FakeDetector:
    """Detections that change per step: nothing, a chair to the left, then clear."""
    return FakeDetector(
        script=[
            [],  # step 0: nothing
            [Detection(cls="chair", confidence=0.8, cx=0.2, cy=0.5, width=0.2, height=0.4)],
            [Detection(cls="chair", confidence=0.7, cx=0.15, cy=0.5, width=0.2, height=0.4)],
            [],  # step 2: clear ahead
        ]
    )


async def run_offline(directive: str, context: str, max_steps: int) -> int:
    """Fully offline: fake robot client with scripted telemetry, scripted LLM, fake detector."""
    print("=== prototype (offline: scripted LLM, scripted detections, fake robot) ===")
    print(f"directive: {directive!r}")
    if context:
        print(f"context: {context!r}")

    client = FakeRobotClient()
    # Scripted telemetry: obstacle on step 0-1, clear on step 2.
    client.telemetry = make_telemetry(obstacle=ObstacleReason.NEAR, distance_m=0.3)
    # Update telemetry as the loop runs: clear after step 1.
    step_counter = [0]

    async def counting_frame(width: int = 320) -> None:
        client.frame_calls += 1
        step_counter[0] += 1
        if step_counter[0] >= 3:
            client.telemetry = make_telemetry(obstacle=None, distance_m=2.0)

    client.frame = counting_frame  # type: ignore[method-assign]

    config = LoopConfig(
        directive=directive,
        context=context,
        tier=Tier.GENTLE,
        params=GentleParams(),
        max_steps=max_steps,
        heartbeat_s=0.05,
    )
    results = await run_loop(
        client=client,
        llm=_scripted_llm(),
        detector=_scripted_detector(),
        config=config,
        on_step=_print_step,
    )
    met = results[-1].goal_met if results else False
    print(f"\n=== done: {len(results)} steps, goal_met={met} ===")
    print(f"moves sent: {len(client.moves)}")
    for m in client.moves:
        print(f"  move(forward={m.forward:.2f}, turn={m.turn:.2f})")
    client.assert_gentle_speeds(GentleParams())
    print("gentle-tier speed check: passed (no raw track speeds exceeded the cap)")
    return 0


@dataclass(frozen=True)
class LiveOptions:
    """What a live run talks to and pursues."""

    directive: str
    context: str
    max_steps: int
    scripted_llm: bool
    model: str
    frame_source: str = "rtsp"  # "http" for the sim's /api/frame
    host: str = "127.0.0.1"
    port: int = 8000
    detector: str = "yolo"  # "truth" (the sim's ground truth) or "yolo"


def pick_brain(options: LiveOptions) -> tuple[LLMClient, Detector]:
    """The scripted pair, or Ollama with the chosen detector (the sim's ground truth, or YOLO)."""
    if options.scripted_llm:
        return _scripted_llm(), _scripted_detector()
    llm = OllamaClient(
        model=options.model, manifest=Manifest(path=Path("evals/agent/prototype-usage.jsonl"))
    )
    if options.detector == "truth":
        return llm, SimDetector(base_url=f"http://{options.host}:{options.port}")
    return llm, YoloDetector()


async def _await_telemetry(client: RobotClient, seconds: float = 2.0) -> bool:
    """Wait for the first telemetry (the client's read loop fills it in the background)."""
    deadline = asyncio.get_running_loop().time() + seconds
    while client.telemetry is None and asyncio.get_running_loop().time() < deadline:
        await asyncio.sleep(0.1)
    return client.telemetry is not None


async def run_live(options: LiveOptions) -> int:
    """Against a running robot server: real WS client, real (or scripted) LLM, YOLO or fake."""
    mode = "scripted LLM" if options.scripted_llm else f"Ollama {options.model}"
    print(f"=== prototype (live: {mode}, frames: {options.frame_source}) ===")
    print(f"directive: {options.directive!r}")
    llm, detector = pick_brain(options)
    config = LoopConfig(
        directive=options.directive, context=options.context, max_steps=options.max_steps
    )
    client = RobotClient(host=options.host, ws_port=options.port, frame_source=options.frame_source)
    async with client:
        if not await _await_telemetry(client):
            print(f"warning: no telemetry after 2 s (is a server on :{options.port}?)")
        results = await run_loop(client, llm, detector, config, on_step=_print_step)
    met = results[-1].goal_met if results else False
    print(f"\n=== done: {len(results)} steps, goal_met={met} ===")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prototype runner for the Lancelot agent loop.")
    parser.add_argument(
        "--directive", default="drive toward open space", help="The directive to pursue."
    )
    parser.add_argument(
        "--context", default="", help="Optional context (a map description, prior notes)."
    )
    parser.add_argument("--max-steps", type=int, default=10, help="Max loop steps.")
    parser.add_argument(
        "--offline", action="store_true", help="Fully offline: no robot, no Ollama."
    )
    parser.add_argument("--scripted", action="store_true", help="Use a scripted LLM (no Ollama).")
    parser.add_argument("--model", default="qwen3.5:35b-a3b", help="Ollama model name.")
    parser.add_argument(
        "--sim", action="store_true", help="Use HTTP frames from the sim (not RTSP)."
    )
    parser.add_argument(
        "--detector",
        choices=["truth", "yolo"],
        default=None,
        help="Where detections come from: truth (the sim's ground truth; the default with --sim,"
        " and only valid with it) or yolo (the default without --sim). --scripted always uses"
        " its fake detector.",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Robot server host.")
    parser.add_argument("--port", type=int, default=8000, help="Robot server port.")
    return parser


def options_from_args(parser: argparse.ArgumentParser, args: argparse.Namespace) -> LiveOptions:
    """Parsed args as `LiveOptions`; exits with a usage error if the detector can't apply."""
    if args.detector == "truth" and not args.sim:
        parser.error("--detector truth needs --sim: only the sim has ground truth")
    default = "truth" if args.sim else "yolo"
    return LiveOptions(
        directive=args.directive,
        context=args.context,
        max_steps=args.max_steps,
        scripted_llm=args.scripted,
        model=args.model,
        frame_source="http" if args.sim else "rtsp",
        host=args.host,
        port=args.port,
        detector=args.detector or default,
    )


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.offline:
        return asyncio.run(run_offline(args.directive, args.context, args.max_steps))
    return asyncio.run(run_live(options_from_args(parser, args)))


if __name__ == "__main__":
    sys.exit(main())
