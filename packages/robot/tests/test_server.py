from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from lancelot_protocol.config import RobotConfig
from lancelot_protocol.messages import TrackSpeeds
from lancelot_robot.hal.fake import FakeDrive, build_fake_hardware
from lancelot_robot.server.app import AppDeps, create_app
from lancelot_robot.settings import load_robot_config

DEV_CONFIG = Path(__file__).parents[3] / "config" / "robot.dev.toml"


def _client(config: RobotConfig) -> tuple[TestClient, AppDeps]:
    deps = AppDeps(
        config=config,
        hardware=build_fake_hardware(config, lambda: 0.0),
        clock=lambda: 0.0,
        read_cpu_temp=lambda: 48.5,
        run_loops=False,
    )
    return TestClient(create_app(deps)), deps


def test_inventory_lists_fitted_parts() -> None:
    client, _ = _client(load_robot_config(DEV_CONFIG))
    with client:
        body = client.get("/api/inventory").json()
    assert body["drive"] == {"max_speed": 0.6}
    assert [j["name"] for j in body["joints"]] == ["cam_pan", "cam_tilt"]
    assert body["video"]["whep_port"] == 8889


def test_robot_with_nothing_fitted_still_serves() -> None:
    client, _ = _client(RobotConfig())
    with client:
        body = client.get("/api/inventory").json()
        assert client.get("/api/health").json() == {"ok": True, "estop": False}
    assert body["drive"] is None
    assert body["joints"] == []
    assert body["video"] is None


def test_websocket_lease_flow_and_refusal() -> None:
    client, _ = _client(load_robot_config(DEV_CONFIG))
    with (
        client,
        client.websocket_connect("/ws") as first,
        client.websocket_connect("/ws") as second,
    ):
        first.send_text(json.dumps({"type": "acquire"}))
        assert first.receive_json()["code"] == "lease_granted"
        second.send_text(json.dumps({"type": "acquire"}))
        assert second.receive_json()["code"] == "lease_refused"
        second.send_text(json.dumps({"type": "drive", "left": 1, "right": 1}))
        assert second.receive_json()["code"] == "not_lease_holder"


def test_bad_message_gets_an_event_not_a_disconnect() -> None:
    client, _ = _client(load_robot_config(DEV_CONFIG))
    with client, client.websocket_connect("/ws") as socket:
        socket.send_text(json.dumps({"type": "drive", "left": 5, "right": 0}))
        assert socket.receive_json()["code"] == "bad_message"
        socket.send_text(json.dumps({"type": "acquire"}))
        assert socket.receive_json()["code"] == "lease_granted"


def test_rest_estop_stops_hardware_immediately() -> None:
    client, deps = _client(load_robot_config(DEV_CONFIG))
    with client:
        assert client.post("/api/estop").json() == {"ok": True, "estop": True}
        assert client.get("/api/health").json()["estop"] is True
    assert isinstance(deps.hardware.drive, FakeDrive)
    assert deps.hardware.drive.history[0].speeds == TrackSpeeds(left=0, right=0)
    assert deps.hardware.drive.closed
