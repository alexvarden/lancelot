"""The agent loop for Lancelot (plan 0014).

The real YOLO detector lives in `lancelot_agent.yolo`, imported only where a camera is used.
"""

from __future__ import annotations

from lancelot_agent.behaviours import CompiledMove, compile_tool, send_compiled
from lancelot_agent.graph import LoopConfig, LoopResult, run_loop
from lancelot_agent.llm import FakeLLMClient, LLMClient, Manifest, OllamaClient, Usage
from lancelot_agent.perceive import (
    Detection,
    Detector,
    FakeDetector,
    Observation,
    perceive,
)
from lancelot_agent.tools import (
    Approach,
    GoalMet,
    Halt,
    Look,
    Retreat,
    Scan,
    Tier,
    Tool,
)

__all__ = [
    "Approach",
    "CompiledMove",
    "Detection",
    "Detector",
    "FakeDetector",
    "FakeLLMClient",
    "GoalMet",
    "Halt",
    "LLMClient",
    "Look",
    "LoopConfig",
    "LoopResult",
    "Manifest",
    "Observation",
    "OllamaClient",
    "Retreat",
    "Scan",
    "Tier",
    "Tool",
    "Usage",
    "compile_tool",
    "perceive",
    "run_loop",
    "send_compiled",
]
