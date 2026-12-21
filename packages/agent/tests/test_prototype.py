"""The prototype's offline run end to end: scripted LLM, scripted detections, fake robot."""

from __future__ import annotations

import pytest
from lancelot_agent.perceive import FakeDetector, SimDetector
from lancelot_agent.yolo import YoloDetector

from scripts.agent.prototype import (
    LiveOptions,
    build_parser,
    options_from_args,
    pick_brain,
    run_offline,
)


async def test_the_offline_run_reaches_its_goal_within_the_gentle_caps(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert await run_offline("drive toward open space", "a test room", max_steps=6) == 0
    out = capsys.readouterr().out
    assert "goal_met=True" in out
    assert "moves sent: 3" in out
    assert "gentle-tier speed check: passed" in out


def _options(*argv: str) -> LiveOptions:
    parser = build_parser()
    return options_from_args(parser, parser.parse_args(list(argv)))


def test_a_sim_run_uses_ground_truth_detections_by_default() -> None:
    _, detector = pick_brain(_options("--sim", "--port", "8001"))
    assert isinstance(detector, SimDetector)


def test_a_sim_run_can_use_yolo() -> None:
    _, detector = pick_brain(_options("--sim", "--detector", "yolo"))
    assert isinstance(detector, YoloDetector)


def test_a_camera_run_defaults_to_yolo() -> None:
    _, detector = pick_brain(_options())
    assert isinstance(detector, YoloDetector)


def test_ground_truth_without_the_sim_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        _options("--detector", "truth")
    assert "--detector truth needs --sim" in capsys.readouterr().err


def test_a_scripted_run_ignores_the_detector_flag() -> None:
    _, detector = pick_brain(_options("--sim", "--scripted", "--detector", "yolo"))
    assert isinstance(detector, FakeDetector)
