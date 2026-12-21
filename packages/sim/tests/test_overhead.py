"""The overhead view: pixel mapping, drawing, bounded trail, and wall stubs (no GL)."""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET

import mujoco
import numpy as np
from lancelot_sim.overhead import (
    FRAME_HEIGHT_PX,
    FRAME_WIDTH_PX,
    PX_PER_M,
    annotate,
    world_to_pixel,
)
from lancelot_sim.physics import Pose
from lancelot_sim.runner import TRAIL_LENGTH, SimRunner, SimWorld
from lancelot_sim.world import RAY_GEOMGROUP, SCENARIOS, STUB_GROUP, build_world_xml


def test_the_point_under_the_camera_is_the_frame_centre() -> None:
    assert world_to_pixel(1.5, 0.0) == (FRAME_WIDTH_PX // 2, FRAME_HEIGHT_PX // 2)


def test_plus_x_is_right_and_plus_y_is_up_by_the_right_number_of_pixels() -> None:
    expected = 240 / math.tan(math.radians(25)) / 6  # about 85.8 px per metre
    assert abs(PX_PER_M - expected) < 1e-9
    col, row = world_to_pixel(2.5, 1.0)
    assert col == round(320 + expected)
    assert row == round(240 - expected)


def test_annotation_draws_a_trail_and_a_heading_arrow_on_a_blank_frame() -> None:
    blank = np.zeros((FRAME_HEIGHT_PX, FRAME_WIDTH_PX, 3), dtype=np.uint8)
    trail = [Pose(0.0, 0.0, 0.0), Pose(1.0, 0.0, 0.0)]
    out = annotate(blank, trail, Pose(1.0, 0.0, 90.0))
    assert not blank.any()  # input untouched
    mid_trail = world_to_pixel(0.5, 0.0)
    assert out[mid_trail[1], mid_trail[0]].any()
    above = world_to_pixel(1.0, 0.3)  # the arrow points to +y, which is up the frame
    assert out[above[1], above[0]].any()
    elsewhere = world_to_pixel(3.0, -1.0)
    assert not out[elsewhere[1], elsewhere[0]].any()


def test_the_trail_is_bounded() -> None:
    world = SimWorld.load(SCENARIOS["empty"])
    runner = SimRunner(world, render=False)
    for _ in range(TRAIL_LENGTH + 50):
        runner.step(0.02, sense_cameras=True)
    assert len(runner.trail) == TRAIL_LENGTH


def test_wall_stubs_are_knee_high_and_never_hit_by_rays() -> None:
    root = ET.fromstring(build_world_xml(SCENARIOS["empty"]))
    stubs = [g for g in root.iter("geom") if g.attrib.get("group") == str(STUB_GROUP)]
    assert stubs
    assert all(g.attrib["contype"] == "0" and g.attrib["conaffinity"] == "0" for g in stubs)
    world = SimWorld.load(SCENARIOS["empty"])
    rig = world.rig
    model = rig.model
    stub_ids = {i for i in range(model.ngeom) if int(model.geom_group[i]) == STUB_GROUP}
    assert stub_ids
    # Cast at stub height (z = 0.2) towards the left wall: it must hit the full wall, not a stub.
    geom = np.zeros(1, dtype=np.int32)
    start = np.array([0.0, 0.0, 0.2])
    direction = np.array([-1.0, 0.0, 0.0])
    mask = np.array(RAY_GEOMGROUP, dtype=np.uint8)
    dist = mujoco.mj_ray(model, rig.data, start, direction, mask, True, rig.body_id, geom)
    assert int(geom[0]) not in stub_ids
    assert abs(dist - 1.5) < 1e-6
    # The stub exists: a ray from above that only sees the stub group hits its top at z = 0.4.
    only_stubs = np.array([0, 0, 0, 0, 1, 0], dtype=np.uint8)
    above = np.array([-1.55, 0.0, 3.0])
    down = np.array([0.0, 0.0, -1.0])
    top = mujoco.mj_ray(model, rig.data, above, down, only_stubs, True, -1, geom)
    assert abs(top - 2.6) < 1e-6
    assert int(geom[0]) in stub_ids
