"""The furnished rooms: layout against walls, the clear path and patrols, and ray-cast blocking.

No GL. Footprints come from the manifest sizes and each placement's yaw.
"""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET

import mujoco
import numpy as np
import pytest
from lancelot_sim import physics
from lancelot_sim.furniture import FURNITURE, Placement, footprint, has_proxy, is_floor_covering
from lancelot_sim.runner import SimWorld
from lancelot_sim.world import (
    OBJECT_SPECS,
    RAY_GEOMGROUP,
    SCENARIOS,
    SHELL,
    STUB_GROUP,
    build_world_xml,
)

Rect = tuple[float, float, float, float]  # x_min, x_max, y_min, y_max
ROOMS: tuple[Rect, ...] = ((-1.5, 1.5, -1.5, 1.5), (1.5, 4.5, -1.5, 1.5))
# From behind the robot's start to the middle of room B, 0.8 m wide, along y = 0.
CLEAR_PATH: Rect = (-0.2, 3.0, -0.4, 0.4)
DT = 0.02
SOLID = tuple(i for i in FURNITURE if not is_floor_covering(i))


def _overlaps(a: Rect, b: Rect) -> bool:
    return a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]


def _inside(rect: Rect, room: Rect) -> bool:
    return room[0] <= rect[0] and rect[1] <= room[1] and room[2] <= rect[2] and rect[3] <= room[3]


def _world(x: float, y: float, yaw_deg: float) -> SimWorld:
    world = SimWorld.load(SCENARIOS["empty"])
    world.rig.data.qpos[0], world.rig.data.qpos[1] = x, y
    world.rig.data.qpos[3:7] = physics.quat_from_yaw(math.radians(yaw_deg))
    world.advance(0.0, 0.0, 0.0)
    return world


def _swept(waypoints: tuple[tuple[float, float], ...], radius: float) -> list[Rect]:
    """Boxes along a patrol: a point every 5 cm of each leg, grown by the body's radius."""
    legs = zip(waypoints, waypoints[1:] + waypoints[:1], strict=True)
    boxes = []
    for (x0, y0), (x1, y1) in legs:
        steps = max(1, round(math.hypot(x1 - x0, y1 - y0) / 0.05))
        for k in range(steps + 1):
            x, y = x0 + (x1 - x0) * k / steps, y0 + (y1 - y0) * k / steps
            boxes.append((x - radius, x + radius, y - radius, y + radius))
    return boxes


def test_the_furnished_scene_compiles_with_a_mesh_geom_per_part() -> None:
    model = mujoco.MjModel.from_xml_string(build_world_xml(SCENARIOS["empty"]))
    root = ET.fromstring(build_world_xml(SCENARIOS["empty"]))
    names = {g.attrib["name"] for g in root.iter("geom") if g.attrib.get("type") == "mesh"}
    assert {"sofa_carpet", "sofa_wood", "stove_metalDark", "tv_metalDark"} <= names
    assert model.nmesh > 20
    assert {i.name for i in FURNITURE} >= {"sofa", "coffee_table", "tv_stand", "dining_table"}


def test_furniture_is_in_the_ray_and_robot_camera_groups() -> None:
    model = mujoco.MjModel.from_xml_string(build_world_xml(SCENARIOS["empty"]))
    furniture_geoms = [
        g for g in range(model.ngeom) if model.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH
    ]
    assert len(furniture_geoms) >= len(FURNITURE)
    for g in furniture_geoms:
        group = int(model.geom_group[g])
        assert group == 0
        assert RAY_GEOMGROUP[group] == 1
        assert group != STUB_GROUP


def test_floors_and_walls_use_their_textures() -> None:
    root = ET.fromstring(build_world_xml(SCENARIOS["empty"]))
    geoms = {g.attrib["name"]: g for g in root.iter("geom") if "name" in g.attrib}
    assert geoms["floor_a"].attrib["material"] == "floor_mat"  # wood
    assert geoms["floor_b"].attrib["material"] == "tile_mat"
    walls = [g for n, g in geoms.items() if n.startswith("wall_")]
    assert len(walls) == 2 * len(SHELL)  # each wall and its stub
    assert {g.attrib["material"] for g in walls} == {"wall_mat"}


@pytest.mark.parametrize("item", FURNITURE, ids=lambda i: i.name)
def test_each_piece_stands_inside_one_room_and_clear_of_every_wall(item: Placement) -> None:
    rect = footprint(item)
    assert any(_inside(rect, room) for room in ROOMS)
    for wall in SHELL:
        wall_rect = (
            wall.x - wall.half_x,
            wall.x + wall.half_x,
            wall.y - wall.half_y,
            wall.y + wall.half_y,
        )
        assert not _overlaps(rect, wall_rect), f"{item.name} overlaps {wall.name}"


def test_no_two_pieces_overlap_except_chairs_pushed_under_the_table() -> None:
    flat = [i for i in SOLID if i.z == 0.0 and not i.name.startswith("chair")]
    for n, a in enumerate(flat):
        for b in flat[n + 1 :]:
            assert not _overlaps(footprint(a), footprint(b)), f"{a.name} overlaps {b.name}"


@pytest.mark.parametrize("item", SOLID, ids=lambda i: i.name)
def test_nothing_stands_on_the_clear_path_or_the_robot_start(item: Placement) -> None:
    assert not _overlaps(footprint(item), CLEAR_PATH)


DOG_HALF_WIDTH_M = 0.08


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_scenario_people_and_dogs_walk_clear_of_the_furniture(scenario: str) -> None:
    for obj in SCENARIOS[scenario].objects:
        radius = DOG_HALF_WIDTH_M if obj.kind == "dog" else OBJECT_SPECS[obj.kind].radius
        waypoints = obj.patrol or ((obj.x, obj.y),)
        for box in _swept(waypoints, radius):
            for item in SOLID:
                assert not _overlaps(box, footprint(item)), f"{obj.kind} meets {item.name}"


def _drive_for(world: SimWorld, seconds: float) -> physics.Pose:
    for _ in range(round(seconds / DT)):
        world.advance(1.0, 1.0, DT)
    return world.sense()[0]


def _piece(name: str) -> Rect:
    return footprint(next(i for i in FURNITURE if i.name == name))


def test_driving_at_the_tv_stand_from_the_start_stops_nose_at_its_front() -> None:
    pose = _drive_for(_world(0.0, 0.0, 90), 6.0)
    assert pose.y == pytest.approx(_piece("tv_stand")[2] - physics.ROBOT_NOSE_M, abs=0.02)


def test_driving_at_the_sofas_end_from_the_doorway_side_stops_at_it() -> None:
    pose = _drive_for(_world(1.0, -0.9, 180), 6.0)
    assert pose.x == pytest.approx(_piece("sofa")[1] + physics.ROBOT_NOSE_M, abs=0.02)


def test_driving_at_the_sofas_front_from_the_middle_of_room_a_stops_short() -> None:
    pose = _drive_for(_world(-0.5, 0.0, -90), 6.0)
    assert pose.y == pytest.approx(_piece("sofa")[3] + physics.ROBOT_NOSE_M, abs=0.02)


def test_the_ultrasonic_reads_the_tv_stand_and_the_sofa_when_facing_them() -> None:
    assert _world(0.0, 0.0, 90).sense()[1] == pytest.approx(_piece("tv_stand")[2], abs=0.02)
    assert _world(-0.5, 0.0, -90).sense()[1] == pytest.approx(-_piece("sofa")[3], abs=0.02)


def test_driving_straight_along_y_0_reaches_room_b_past_the_dining_chairs() -> None:
    assert _drive_for(_world(0.0, 0.0, 0), 8.0).x > 3.0


def test_every_solid_piece_blocks_rays_from_all_four_sides() -> None:
    world = _world(0.0, 0.0, 0)
    mask = np.array(RAY_GEOMGROUP, dtype=np.uint8)
    geom = np.zeros(1, dtype=np.int32)
    for item in (i for i in FURNITURE if has_proxy(i)):
        x0, x1, y0, y1 = footprint(item)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        edges = {(1, 0): x0, (-1, 0): -x1, (0, 1): y0, (0, -1): -y1}
        for (dx, dy), edge in edges.items():
            gap = 0.05  # start 5 cm outside that face, at the middle of it
            start = np.array(
                [
                    cx if dx == 0 else edge * dx - gap * dx,
                    cy if dy == 0 else edge * dy - gap * dy,
                    0.05,
                ]
            )
            if not any(_inside((start[0], start[0], start[1], start[1]), room) for room in ROOMS):
                continue  # that face is against a wall
            direction = np.array([float(dx), float(dy), 0.0])
            model, data = world.rig.model, world.rig.data
            dist = mujoco.mj_ray(model, data, start, direction, mask, True, world.rig.body_id, geom)
            name = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, int(geom[0]))
            assert dist == pytest.approx(gap, abs=0.02), f"{item.name} from ({dx}, {dy}): {name}"


def test_a_ray_at_the_robots_height_passes_under_the_dining_table_between_its_legs() -> None:
    # Along y = 1.2 the 5 cm ray runs under the table top and past the legs to the right wall.
    world = _world(1.62, 1.2, 0)
    assert physics.cast(world.rig, 5.0) == pytest.approx(4.5 - 1.62, abs=0.05)
