"""The agent's edges, through mock transports (no Ollama, no sim, no YOLO weights): the request
Ollama gets, the usage log it leaves, and how detections are re-framed for the LLM."""

from __future__ import annotations

import json
import math
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from lancelot_agent.llm import Manifest, OllamaClient, chat_payload
from lancelot_agent.perceive import SIM_HFOV_RAD, Detection, SimDetector, sim_item_to_detection
from lancelot_agent.yolo import box_to_detection

# A child the sim reported in the handover's live run.
CHILD = {"cls": "person", "est_height_m": 1.0, "bearing_deg": 15.5, "side": "left",
         "distance_m": 0.73, "conf": 0.94}  # fmt: skip


def test_images_ride_on_the_last_message_only() -> None:
    messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "obs"}]
    payload = chat_payload("m", messages, tools=None, images=["png"])
    assert payload["messages"][0] == {"role": "system", "content": "s"}
    assert payload["messages"][1]["images"] == ["png"]
    assert "images" not in messages[1]  # the conversation itself is untouched
    assert "tools" not in payload
    assert payload["stream"] is False


def test_an_ollama_call_returns_the_reply_and_logs_its_usage(tmp_path: Path) -> None:
    seen: list[dict[str, object]] = []

    def ollama(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        reply = {
            "role": "assistant",
            "tool_calls": [{"function": {"name": "scan", "arguments": {}}}],
        }
        return httpx.Response(
            200, json={"message": reply, "prompt_eval_count": 900, "eval_count": 40}
        )

    log = tmp_path / "usage.jsonl"
    client = OllamaClient(
        model="qwen", manifest=Manifest(path=log), transport=httpx.MockTransport(ollama)
    )
    message, usage = client.call([{"role": "user", "content": "go"}], tools=[{"type": "function"}])
    assert seen[0]["model"] == "qwen"
    assert seen[0]["tools"] == [{"type": "function"}]
    assert message["tool_calls"][0]["function"]["name"] == "scan"
    assert (usage.prompt_tokens, usage.completion_tokens, usage.total_tokens) == (900, 40, 940)
    (line,) = log.read_text().splitlines()
    assert json.loads(line)["usage"]["model"] == "qwen"


def test_an_ollama_error_is_raised_not_swallowed() -> None:
    client = OllamaClient(
        model="qwen", transport=httpx.MockTransport(lambda _: httpx.Response(500))
    )
    with pytest.raises(httpx.HTTPStatusError):
        client.call([{"role": "user", "content": "go"}])


def test_a_sim_detection_becomes_the_box_yolo_would_draw() -> None:
    child = sim_item_to_detection(CHILD)
    assert child.cx == pytest.approx(0.5 - math.radians(15.5) / SIM_HFOV_RAD)
    assert child.position_word() == "left"
    assert child.est_height_m == 1.0
    assert child.distance_m == 0.73
    assert 0.0 <= child.cy <= 0.5  # the middle of a 1 m child is above a 0.15 m camera
    assert child.to_text() == "person at left (conf 0.94 ~0.7m, height ~1.0m)"


def test_a_very_close_person_fills_the_frame_without_overflowing() -> None:
    near = sim_item_to_detection({**CHILD, "distance_m": 0.05, "bearing_deg": -80})
    assert (near.width, near.height, near.cx) == (1.0, 1.0, 1.0)


def test_the_sim_detector_reads_ground_truth_and_sees_nothing_if_the_sim_is_down() -> None:
    up = httpx.MockTransport(lambda _: httpx.Response(200, json=[CHILD]))
    assert [d.cls for d in SimDetector(transport=up).detect(None)] == ["person"]
    down = httpx.MockTransport(lambda _: httpx.Response(503))
    assert SimDetector(transport=down).detect(None) == []


def test_a_yolo_box_in_pixels_becomes_fractions_of_the_frame() -> None:
    box = SimpleNamespace(cls=[0], conf=[0.8], xyxy=[[160.0, 60.0, 320.0, 240.0]])
    found = box_to_detection({0: "person"}, box, (240, 320))
    assert found == Detection(
        cls="person", confidence=0.8, cx=0.75, cy=0.625, width=0.5, height=0.75
    )
    assert found.position_word() == "right"
