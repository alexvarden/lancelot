"""The server with its control and telemetry loops running, as on the robot.

These use the real clock, because the loops sleep on it; timings are asserted with margins.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient
from lancelot_protocol.messages import TrackSpeeds
from lancelot_robot.hal.fake import FakeDrive, build_fake_hardware
from lancelot_robot.server.app import AppDeps, create_app
from lancelot_robot.settings import load_robot_config
from starlette.testclient import WebSocketTestSession

DEV_CONFIG = Path(__file__).parents[3] / "config" / "robot.dev.toml"
STOPPED = TrackSpeeds(left=0, right=0)


def _live_app() -> tuple[TestClient, AppDeps]:
    config = load_robot_config(DEV_CONFIG)
    deps = AppDeps(
        config=config,
        hardware=build_fake_hardware(config, time.monotonic),
        clock=time.monotonic,
        read_cpu_temp=lambda: 50.0,
    )
    return TestClient(create_app(deps)), deps


def _next_telemetry(socket: WebSocketTestSession) -> dict[str, object]:
    while True:
        message: dict[str, object] = socket.receive_json()
        if message["type"] == "telemetry":
            return message


def test_every_client_gets_telemetry_with_its_own_lease_view() -> None:
    client, _ = _live_app()
    with (
        client,
        client.websocket_connect("/ws") as first,
        client.websocket_connect("/ws") as second,
    ):
        first.send_text(json.dumps({"type": "acquire"}))
        assert first.receive_json()["code"] == "lease_granted"
        assert _next_telemetry(first)["lease"] == "you"
        assert _next_telemetry(second)["lease"] == "other"


def test_one_client_leaving_does_not_stop_telemetry_for_others() -> None:
    client, _ = _live_app()
    with client, client.websocket_connect("/ws") as staying:
        with client.websocket_connect("/ws") as leaving:
            _next_telemetry(leaving)
        first = _next_telemetry(staying)["seq"]
        later = _next_telemetry(staying)["seq"]
        assert isinstance(first, int)
        assert isinstance(later, int)
        assert later > first


def test_closing_the_page_mid_drive_stops_the_motors() -> None:
    client, deps = _live_app()
    assert isinstance(deps.hardware.drive, FakeDrive)
    drive = deps.hardware.drive
    with client:
        with client.websocket_connect("/ws") as socket:
            socket.send_text(json.dumps({"type": "acquire"}))
            socket.receive_json()
            socket.send_text(json.dumps({"type": "drive", "left": 1, "right": 1}))
            while _next_telemetry(socket)["drive"] == {"left": 0.0, "right": 0.0}:
                pass
        closed_at = time.monotonic()
        while drive.history[-1].speeds != STOPPED and time.monotonic() - closed_at < 1:
            time.sleep(0.01)
    moving = [r for r in drive.history if r.speeds != STOPPED]
    stop = next(r for r in drive.history if r.at_seconds > moving[-1].at_seconds)
    assert stop.speeds == STOPPED
    assert stop.at_seconds - closed_at < 0.35
