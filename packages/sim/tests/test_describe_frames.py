"""The frame-description check's pure parts: the pose table, scoring, parsing, output.

No GL and no Ollama: rendering and the model are replaced by fakes.
"""

from __future__ import annotations

import json
from pathlib import Path

from lancelot_sim.furniture import FURNITURE, footprint, is_floor_covering
from lancelot_sim.world import SCENARIOS

from scripts.sim import describe_frames as df


def _pose(name: str = "p") -> df.FramePose:
    return df.FramePose(
        name, 0.0, 0.0, 0.0, frozenset({"living room"}), frozenset({"sofa", "table", "tv"})
    )


def test_ten_distinct_poses_inside_the_two_rooms_in_both_rooms() -> None:
    assert len(df.POSES) == 10
    assert len({p.name for p in df.POSES}) == 10
    assert all(-1.5 < p.x < 4.5 and -1.5 < p.y < 1.5 for p in df.POSES)
    assert {p.room for p in df.POSES} == {df.LIVING, df.KITCHEN}
    assert df.SCENARIO in SCENARIOS


def test_mentions_is_case_insensitive_whole_word_with_plurals() -> None:
    assert df.mentions("A grey SOFA.", "sofa")
    assert df.mentions("two sofas", "sofa")
    assert df.mentions("a Living Room", "living room")
    assert not df.mentions("a sofabed", "sofa")
    assert not df.mentions("a grey wall", "sofa")


def test_passes_with_room_and_two_things() -> None:
    verdict = df.score("This is a living room with a sofa and a table.", _pose())
    assert verdict.passed
    assert verdict.room_hits == ("living room",)
    assert verdict.thing_hits == ("sofa", "table")


def test_fails_without_the_room_word() -> None:
    assert not df.score("A sofa and a table in a hall.", _pose()).passed


def test_fails_with_only_one_thing() -> None:
    assert not df.score("A living room with a sofa.", _pose()).passed


def test_wrong_room_fails() -> None:
    assert not df.score("A kitchen with a sofa and a table.", _pose()).passed


def test_parse_answer_strips_think_block_and_whitespace() -> None:
    message = {"content": "<think>hmm\nok</think>\n A  grey\nroom. "}
    assert df.parse_answer(message) == "A grey room."
    assert df.parse_answer({}) == ""


def test_table_and_summary_lines() -> None:
    good = df.answer_row(
        _pose("a"), "living room sofa table", df.score("living room sofa table", _pose()), 1.0, "m"
    )
    bad = df.answer_row(_pose("b"), "a grey box", df.score("a grey box", _pose()), 2.0, "m")
    assert df.table_line(good).startswith("a")
    assert "PASS" in df.table_line(good)
    assert "FAIL" in df.table_line(bad)
    assert df.summary_line([good, bad]) == "1/2 frames pass"


def test_out_dir_defaults_to_the_plan_frames_folder() -> None:
    assert df.out_dir_for("before", None) == Path("docs/plans/0016-frames/before")
    assert df.out_dir_for("after", Path("x")) == Path("x")


def test_run_writes_frames_and_answers(tmp_path: Path) -> None:
    poses = (_pose("one"), _pose("two"))
    rows = df.run(
        poses,
        lambda pose: pose.name.encode(),
        lambda jpeg: ("a living room with a sofa and a tv", 1.5),
        tmp_path,
        "fake",
    )
    assert (tmp_path / "one.jpg").read_bytes() == b"one"
    lines = [json.loads(x) for x in (tmp_path / "answers.jsonl").read_text().splitlines()]
    assert [x["pose"]["name"] for x in lines] == ["one", "two"]
    assert all(x["pass"] and x["model"] == "fake" and x["latency_s"] == 1.5 for x in lines)
    assert len(rows) == 2


def test_every_pose_stands_clear_of_the_furniture() -> None:
    half = 0.17  # the robot's reach from its centre, whatever way it faces
    for pose in df.POSES:
        for item in (i for i in FURNITURE if not is_floor_covering(i)):
            x0, x1, y0, y1 = footprint(item)
            inside = x0 - half < pose.x < x1 + half and y0 - half < pose.y < y1 + half
            assert not inside, f"{pose.name} is inside {item.name}"
