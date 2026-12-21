"""The simulator's physics, senses, runner and endpoints (review 2026-12-21: it had no tests).

Expected numbers come from the world's geometry: room A x -1.5..1.5, the dividing wall's near
face at x 1.45 with a doorway for |y| < 0.38, room B x 1.5..4.5, the robot's nose 0.17 m ahead
of its centre. No rendering here: CI has no GL, and rendering only happens on the sim thread.
"""

from __future__ import annotations

import math
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from lancelot_agent.perceive import SIM_HFOV_RAD, SIM_VFOV_RAD
from lancelot_protocol.config import RobotConfig
from lancelot_protocol.messages import TrackSpeeds
from lancelot_robot.server.app import AppDeps, create_app
from lancelot_robot.settings import load_robot_config
from lancelot_sim import physics, server
from lancelot_sim.hardware import sim_hardware
from lancelot_sim.runner import SimRunner, SimWorld, Snapshot
from lancelot_sim.server import sim_routes
from lancelot_sim.world import (
    CAMERA_HFOV_DEG,
    CAMERA_VFOV_DEG,
    SCENARIOS,
    Scenario,
    SimObject,
)

DEV_CONFIG = Path(__file__).parents[3] / "config" / "robot.dev.toml"
DT = 0.02


def _world(
    scenario: Scenario | None = None, x: float = 0.0, y: float = 0.0, yaw_deg: float = 0.0
) -> SimWorld:
    world = SimWorld.load(scenario or SCENARIOS["empty"])
    world.rig.data.qpos[0], world.rig.data.qpos[1] = x, y
    world.rig.data.qpos[3:7] = physics.quat_from_yaw(math.radians(yaw_deg))
    world.advance(0.0, 0.0, 0.0)
    return world


def _drive(world: SimWorld, left: float, right: float, seconds: float) -> None:
    for _ in range(round(seconds / DT)):
        world.advance(left, right, DT)


# --- movement -------------------------------------------------------------------------------


def test_driving_straight_through_the_doorway_reaches_room_b() -> None:
    world = _world()
    _drive(world, 1.0, 1.0, 8.0)  # 0.5 m/s
    assert world.sense()[0].x > 3.0


def test_forward_travel_stops_at_a_wall_nose_first() -> None:
    world = _world(SCENARIOS["bare"], yaw_deg=90)  # room A's front wall, inner face at y = 1.5
    _drive(world, 1.0, 1.0, 6.0)
    pose = world.sense()[0]
    assert pose.y == pytest.approx(1.5 - physics.ROBOT_NOSE_M, abs=0.02)


def test_the_dividing_wall_beside_the_doorway_stops_the_robot() -> None:
    # Beside the doorway, facing the divider (near face x = 1.45), with room A's back wall 0.6 m to
    # the right. Fanned clearance rays counted that side wall and stopped at 0.89 m, not 1.28 m.
    world = _world(SCENARIOS["bare"], y=-0.9)
    _drive(world, 1.0, 1.0, 6.0)
    assert world.sense()[0].x == pytest.approx(1.45 - physics.ROBOT_NOSE_M, abs=0.02)


def test_turning_on_the_spot_is_always_free() -> None:
    world = _world(x=1.25, y=-0.9)  # nose nearly at the divider
    _drive(world, -1.0, 1.0, 0.5)  # turn left for half a second at TURN_RATE_SCALE rad/s
    pose = world.sense()[0]
    assert pose.yaw_deg == pytest.approx(math.degrees(physics.TURN_RATE_SCALE * 0.5), abs=1.0)
    assert (pose.x, pose.y) == (1.25, -0.9)


# --- the ultrasonic --------------------------------------------------------------------------


def test_ultrasonic_reads_the_nearest_wall_in_its_cone() -> None:
    world = _world(SCENARIOS["bare"], yaw_deg=90)  # front wall 1.5 m away
    assert world.sense()[1] == pytest.approx(1.5, abs=0.02)


def test_echo_free_trap_facing_open_doorway() -> None:
    # Every ray in the 15 degree cone passes through the doorway; room B's far wall is 3.5 m away,
    # beyond the sensor's 2.5 m: no echo at all. The robot-side stop then blocks forward after 1 s
    # (handover finding 2). This is what the real sensor would do too.
    world = _world(x=0.27)  # where the handover's live run stalled
    assert world.sense()[1] is None


# --- detections ------------------------------------------------------------------------------


def _detected(objects: tuple[SimObject, ...]) -> list[physics.Detection]:
    return list(_world(Scenario(name="test", objects=objects)).look())


def test_detections_tell_child_adult_and_dog_apart_by_class_and_height() -> None:
    found = _detected(
        (
            SimObject(kind="child", x=1.0, y=0.0),
            SimObject(kind="adult", x=1.2, y=0.4),
            SimObject(kind="dog", x=0.8, y=-0.3),
        )
    )
    by_height = {d.est_height_m: d for d in found}
    assert by_height[1.0].cls == "person"
    assert by_height[1.75].cls == "person"
    assert by_height[0.35].cls == "dog"
    assert [d.distance_m for d in found] == sorted(d.distance_m for d in found)


def test_a_person_is_not_hidden_by_their_own_body_parts() -> None:
    # Every mesh part is its own geom; none of them may count as something in the way.
    world = _world(Scenario(name="t", objects=(SimObject(kind="adult", x=1.0, y=0.0),)))
    model = world.rig.model
    body = world.patrols[0].body_id
    parts = [g for g in range(model.ngeom) if int(model.geom_bodyid[g]) == body]
    assert len(parts) >= 5  # skin, shirt, pants, shoes, hair, and the proxy
    assert [d.cls for d in world.look()] == ["person"]


def test_a_person_behind_furniture_is_hidden_and_in_front_of_it_is_seen() -> None:
    # The sofa's back is 0.65 m south of the robot's spot and its proxy is 0.4 m tall.
    def seen(y: float) -> list[str]:
        scenario = Scenario(name="t", objects=(SimObject(kind="child", x=-0.49, y=y),))
        return [d.cls for d in _world(scenario, x=-0.49, y=0.2, yaw_deg=-90).look()]

    assert seen(-0.2) == ["person"]
    assert seen(-1.1) == []


def test_the_meshes_are_not_hit_by_rays_only_the_proxy_is() -> None:
    world = _world(Scenario(name="t", objects=(SimObject(kind="adult", x=1.0, y=0.0),)))
    # The proxy capsule (radius 0.18) at x = 1.0; the ray at 5 cm meets its rounded base 0.88 m
    # away. Hitting a mesh part (waist, shoes) would give a different number.
    assert physics.cast(world.rig, 3.0) == pytest.approx(0.876, abs=0.01)


def test_out_of_frame_and_behind_walls_are_not_seen() -> None:
    found = _detected(
        (
            SimObject(kind="adult", x=-1.0, y=0.0),  # behind the robot
            SimObject(kind="adult", x=3.0, y=1.2),  # in frame, but the divider is in the way
        )
    )
    assert found == []


def test_bearing_and_side_follow_the_object() -> None:
    (child,) = _detected((SimObject(kind="child", x=1.0, y=0.3),))
    assert child.bearing_deg == pytest.approx(math.degrees(math.atan2(0.3, 1.0)), abs=0.2)
    assert child.side == "left"


def test_patrols_walk_their_waypoints_and_loop() -> None:
    walker = SimObject(kind="child", x=0.0, y=1.0, patrol=((0.0, 1.0), (1.0, 1.0)), speed=0.5)
    world = _world(Scenario(name="walk", objects=(walker,)))
    for _ in range(round(3.0 / DT)):  # 1 m each way at 0.5 m/s: out and back within 3 s
        physics.pace_patrols(world.rig, world.patrols, DT)
    assert world.patrols[0].target in (0, 1)
    position = world.rig.data.mocap_pos[world.patrols[0].mocap_id]
    assert 0.0 <= float(position[0]) <= 1.0


# --- runner, hardware ports and endpoints ----------------------------------------------------


def test_hardware_ports_drive_the_runner_and_read_its_snapshot() -> None:
    runner = SimRunner(_world(SCENARIOS["bare"], yaw_deg=90))
    hardware = sim_hardware(load_robot_config(DEV_CONFIG), runner)
    assert hardware.drive is not None
    assert hardware.range is not None
    hardware.drive.set_speeds(TrackSpeeds(left=1.0, right=1.0))
    for _ in range(50):
        runner.step(DT, sense_cameras=False)
    assert runner.snapshot.pose.y == pytest.approx(0.5, abs=0.02)
    assert hardware.range.read() == pytest.approx(1.0, abs=0.03)
    hardware.close()
    runner.step(DT, sense_cameras=False)
    stopped_at = runner.snapshot.pose.y
    runner.step(DT, sense_cameras=False)
    assert runner.snapshot.pose.y == stopped_at


def test_sim_routes_serve_ground_truth_and_say_when_no_frame() -> None:
    config = RobotConfig()
    runner = SimRunner(_world(Scenario(name="t", objects=(SimObject(kind="child", x=1.0, y=0.0),))))
    runner.step(DT, sense_cameras=True)  # thread not running: no renderers, so no frames
    deps = AppDeps(
        config=config,
        hardware=sim_hardware(config, runner),
        clock=time.monotonic,
        read_cpu_temp=lambda: None,
        run_loops=False,
    )
    with TestClient(create_app(deps, sim_routes(runner))) as client:
        assert client.get("/api/sim/pose").json() == {"x": 0.0, "y": 0.0, "yaw_deg": 0.0}
        (child,) = client.get("/api/sim/detections").json()
        assert child["est_height_m"] == 1.0
        assert client.get("/api/frame").status_code == 503
        assert "overhead" in client.get("/sim").text


def test_the_sim_thread_runs_in_real_time_without_cameras() -> None:
    runner = SimRunner(_world(yaw_deg=90), render=False)
    runner.start()
    assert runner.ready.wait(2)
    runner.set_speeds(1.0, 1.0)
    time.sleep(0.3)
    runner.stop()
    runner.join(2)
    assert not runner.is_alive()
    assert 0.05 < runner.snapshot.pose.y < 0.3  # about 0.15 m at 0.5 m/s, allowing for jitter
    assert runner.snapshot.robot_jpeg is None


async def test_the_mjpeg_stream_sends_the_cached_frame() -> None:
    runner = SimRunner(_world())
    runner._snapshot = Snapshot(runner.snapshot.pose, None, robot_jpeg=b"JPEG")
    response = server._mjpeg(runner, lambda s: s.robot_jpeg)
    chunk = await anext(aiter(response.body_iterator))
    assert chunk == b"--frame\r\nContent-Type: image/jpeg\r\n\r\nJPEG\r\n"


def test_an_unknown_scenario_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANCELOT_SIM_SCENARIO", "moon_base")
    with pytest.raises(SystemExit, match="unknown scenario 'moon_base'"):
        server.main()


def test_the_agents_camera_constants_match_the_sims() -> None:
    assert math.degrees(SIM_HFOV_RAD) == pytest.approx(CAMERA_HFOV_DEG)
    assert math.degrees(SIM_VFOV_RAD) == pytest.approx(CAMERA_VFOV_DEG)
