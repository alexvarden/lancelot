"""The frame-description check (plan 0016): can the local model say where the robot is?

Renders the robot camera from ten fixed poses, asks the local vision model which room it is
and what it sees (no hint), and scores the answers against `POSES` below. Run it once before
the furnished world exists and once after: `--label before|after`.

    uv run python -m scripts.sim.describe_frames --label before
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

import cv2
import mujoco
import numpy as np
from lancelot_agent.llm import OllamaClient
from lancelot_sim import physics
from lancelot_sim.camera import camera_effects
from lancelot_sim.runner import JPEG_QUALITY, NOISE_SEED, SimWorld
from lancelot_sim.world import (
    CAMERA_HEIGHT_PX,
    CAMERA_WIDTH_PX,
    ROBOT_VIEW_GROUPS,
    SCENARIOS,
)

MODEL = "qwen3.5:35b-a3b"
SCENARIO = "child_and_adult"
PROMPT = (
    "This is a frame from a small robot's camera, 15 cm above the floor. "
    "Which room of a house is this, and what can you see? Answer in one or two sentences."
)
WARM_TIMEOUT_S = 600.0
CALL_TIMEOUT_S = 300.0
MIN_THINGS = 2
PLAN_FRAMES = Path("docs/plans/0016-frames")


@dataclass(frozen=True)
class FramePose:
    """A robot pose and what a correct answer for the furnished world must mention."""

    name: str
    x: float
    y: float
    yaw_deg: float
    room: frozenset[str]
    things: frozenset[str]


# ---------------------------------------------------------------------------------------------
# EXPECTATIONS THE FURNISHED WORLD MUST MEET. The "before" run (grey boxes) is expected to fail
# this table; the "after" run uses the same table. The world task may update it, in this one
# place. Room A is the living room (x -1.5..1.5), room B the kitchen (x 1.5..4.5).
# ---------------------------------------------------------------------------------------------
LIVING = frozenset({"living room", "lounge", "sitting room"})
KITCHEN = frozenset({"kitchen"})
LIVING_THINGS = frozenset(
    {"sofa", "couch", "table", "rug", "carpet", "shelf", "shelves", "bookcase", "tv", "television"}
)
KITCHEN_THINGS = frozenset(
    {
        "table",
        "chair",
        "counter",
        "cupboard",
        "cupboards",
        "cabinet",
        "fridge",
        "sink",
        "stove",
        "oven",
    }
)
PERSON = frozenset({"person", "child", "kid", "boy", "girl", "adult", "man", "woman"})

# Poses stand clear of the furniture (a test checks). What each looks at in the furnished world:
# a_west_wall: coffee table, rug, bookcase. a_to_doorway: the doorway to the kitchen.
# a_at_child: the child, with sofa and rug beside. a_back_wall: the sofa.
# a_front_wall: TV stand and plant. a_corner: coffee table, bookcase and TV stand.
# b_from_doorway: kitchen run (stove, sink, cabinets) and the dining table. b_at_adult: the adult
# in front of the run. b_back_to_doorway: the doorway, dining chairs on the right.
# b_corner: the fridge and stove in the corner.
POSES: tuple[FramePose, ...] = (
    FramePose("a_west_wall", -0.3, 0.1, 180.0, LIVING, LIVING_THINGS),
    FramePose("a_to_doorway", -0.5, 0.0, 0.0, LIVING, LIVING_THINGS | {"door", "doorway"}),
    FramePose("a_at_child", 0.0, -0.45, 0.0, LIVING, LIVING_THINGS | PERSON),
    FramePose("a_back_wall", 0.0, 0.8, -90.0, LIVING, LIVING_THINGS),
    FramePose("a_front_wall", 0.5, -0.4, 90.0, LIVING, LIVING_THINGS | {"plant"}),
    FramePose("a_corner", 1.2, 0.4, 165.0, LIVING, LIVING_THINGS),
    FramePose("b_from_doorway", 1.8, 0.0, 0.0, KITCHEN, KITCHEN_THINGS | {"door", "doorway"}),
    FramePose("b_at_adult", 2.4, 0.0, 0.0, KITCHEN, KITCHEN_THINGS | PERSON),
    FramePose("b_back_to_doorway", 3.0, 0.0, 180.0, KITCHEN, KITCHEN_THINGS | {"door", "doorway"}),
    FramePose("b_corner", 3.0, -0.9, -45.0, KITCHEN, KITCHEN_THINGS),
)


@dataclass(frozen=True)
class Verdict:
    """How one answer scored."""

    room_hits: tuple[str, ...]
    thing_hits: tuple[str, ...]
    passed: bool


def mentions(answer: str, word: str) -> bool:
    """Case-insensitive whole-word match; a trailing s or es still counts (sofa, sofas)."""
    return re.search(rf"\b{re.escape(word)}(?:e?s)?\b", answer, re.IGNORECASE) is not None


def score(answer: str, pose: FramePose) -> Verdict:
    """A frame passes when the answer names its room and at least two of its things."""
    room_hits = tuple(sorted(w for w in pose.room if mentions(answer, w)))
    thing_hits = tuple(sorted(w for w in pose.things if mentions(answer, w)))
    return Verdict(room_hits, thing_hits, bool(room_hits) and len(thing_hits) >= MIN_THINGS)


def parse_answer(message: Mapping[str, object]) -> str:
    """The model's text, with any think block removed and whitespace collapsed."""
    text = str(message.get("content") or "")
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    return " ".join(text.split())


def answer_row(
    pose: FramePose, answer: str, verdict: Verdict, latency_s: float, model: str
) -> dict[str, object]:
    """One line of `answers.jsonl`."""
    return {
        "pose": {"name": pose.name, "x": pose.x, "y": pose.y, "yaw_deg": pose.yaw_deg},
        "expected": {"room": sorted(pose.room), "things": sorted(pose.things)},
        "answer": answer,
        "room_hits": list(verdict.room_hits),
        "thing_hits": list(verdict.thing_hits),
        "pass": verdict.passed,
        "model": model,
        "latency_s": round(latency_s, 2),
    }


def table_line(row: dict[str, object]) -> str:
    """One row of the printed table: pose, pass/fail, answer."""
    pose = row["pose"]
    assert isinstance(pose, dict)
    return f"{pose['name']:<20} {'PASS' if row['pass'] else 'FAIL'}  {row['answer']}"


def summary_line(rows: list[dict[str, object]]) -> str:
    """The total, e.g. '3/10 frames pass'."""
    return f"{sum(1 for r in rows if r['pass'])}/{len(rows)} frames pass"


def out_dir_for(label: str, out: Path | None) -> Path:
    """`--out` if given, else the plan's frames folder for this label."""
    return out if out is not None else PLAN_FRAMES / label


# --- thin edges: rendering and the model -----------------------------------------------------

Render = Callable[[FramePose], bytes]  # a pose in, JPEG bytes out
Ask = Callable[[bytes], tuple[str, float]]  # JPEG bytes in, (answer, latency_s) out


def place_robot(world: SimWorld, pose: FramePose) -> None:
    """Put the robot at the pose, as the sim tests do."""
    world.rig.data.qpos[0], world.rig.data.qpos[1] = pose.x, pose.y
    world.rig.data.qpos[3:7] = physics.quat_from_yaw(math.radians(pose.yaw_deg))
    world.advance(0.0, 0.0, 0.0)


def encode_jpeg(rgb: np.ndarray) -> bytes:
    """JPEG at the sim's webcam quality."""
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    if not ok:
        raise RuntimeError("JPEG encoding failed")
    return buf.tobytes()


def make_renderer() -> Render:
    """A renderer for the robot camera over one loaded world (needs GL)."""
    world = SimWorld.load(SCENARIOS[SCENARIO])
    gl = mujoco.Renderer(world.rig.model, height=CAMERA_HEIGHT_PX, width=CAMERA_WIDTH_PX)
    option = mujoco.MjvOption()
    option.geomgroup[:] = ROBOT_VIEW_GROUPS
    rng = np.random.default_rng(NOISE_SEED)

    def render(pose: FramePose) -> bytes:
        place_robot(world, pose)
        gl.update_scene(world.rig.data, camera="robot_cam", scene_option=option)
        return encode_jpeg(camera_effects(gl.render(), rng))

    return render


def make_asker(client: OllamaClient) -> Ask:
    """Ask the model about a frame; returns the answer and the call's latency."""

    def ask(jpeg: bytes) -> tuple[str, float]:
        image = base64.b64encode(jpeg).decode()
        message, usage = client.call([{"role": "user", "content": PROMPT}], images=[image])
        return parse_answer(message), usage.latency_s

    return ask


def run(
    poses: tuple[FramePose, ...], render: Render, ask: Ask, out_dir: Path, model: str
) -> list[dict[str, object]]:
    """Render, ask and score each pose; write the JPEGs and `answers.jsonl`; print the table."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for pose in poses:
        jpeg = render(pose)
        (out_dir / f"{pose.name}.jpg").write_bytes(jpeg)
        answer, latency = ask(jpeg)
        row = answer_row(pose, answer, score(answer, pose), latency, model)
        rows.append(row)
        print(table_line(row), flush=True)
    lines = (json.dumps(row) for row in rows)
    (out_dir / "answers.jsonl").write_text("\n".join(lines) + "\n")
    print(summary_line(rows))
    return rows


def main() -> None:
    """Command line: render the ten poses and score the local model's descriptions."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", choices=["before", "after"], required=True)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    client = OllamaClient(model=MODEL, timeout_s=CALL_TIMEOUT_S)
    run(POSES, make_renderer(), make_asker(client), out_dir_for(args.label, args.out), MODEL)


if __name__ == "__main__":
    main()
