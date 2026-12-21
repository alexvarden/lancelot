"""History, sessions and ping through the running server (loops on, fake hardware)."""

from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient
from lancelot_protocol.history import HistoryResponse
from lancelot_robot.hal.fake import build_fake_hardware
from lancelot_robot.history.sessions import read_session
from lancelot_robot.server.app import AppDeps, create_app
from lancelot_robot.settings import load_robot_config

DEV_CONFIG = Path(__file__).parents[3] / "config" / "robot.dev.toml"


def _app(sessions_root: Path | None = None) -> TestClient:
    config = load_robot_config(DEV_CONFIG)
    deps = AppDeps(
        config=config,
        hardware=build_fake_hardware(config, time.monotonic),
        clock=time.monotonic,
        read_cpu_temp=lambda: 51.0,
        sessions_root=sessions_root,
        session_header=lambda: {"commit": "test"},
    )
    return TestClient(create_app(deps))


def _wait_for_samples(client: TestClient, count: int) -> HistoryResponse:
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        body = HistoryResponse.model_validate(client.get("/api/history").json())
        if len(body.t) >= count:
            return body
        time.sleep(0.05)
    raise AssertionError("history did not fill")


def test_ping_gets_pong_with_the_same_id() -> None:
    with _app() as client, client.websocket_connect("/ws") as socket:
        socket.send_text(json.dumps({"type": "ping", "id": 41}))
        while (message := socket.receive_json())["type"] != "pong":
            pass
        assert message == {"type": "pong", "id": 41}


def test_history_fills_from_telemetry_and_records_events() -> None:
    with _app() as client, client.websocket_connect("/ws") as socket:
        socket.send_text(json.dumps({"type": "acquire"}))
        socket.receive_json()
        body = _wait_for_samples(client, 3)
        assert body.channels["cpu_temp_c"].unit == "°C"
        assert body.channels["drive.left"].group == "tracks"
        assert body.channels["joint.cam_tilt"].group == "joints"
        assert any(e.code == "lease_granted" for e in body.events)
        raw = client.get("/api/history", params={"since": body.seq}).json()
        newer = HistoryResponse.model_validate(raw)
        assert all(t > body.t[-1] for t in newer.t)


def test_taking_and_releasing_control_saves_a_session(tmp_path: Path) -> None:
    with _app(tmp_path) as client:
        with client.websocket_connect("/ws") as socket:
            socket.send_text(json.dumps({"type": "acquire"}))
            socket.receive_json()
            _wait_for_samples(client, 3)
            socket.send_text(json.dumps({"type": "release"}))
            socket.receive_json()
        (summary,) = client.get("/api/sessions").json()
        download = client.get(f"/api/sessions/{summary['id']}")
        assert download.status_code == 200
        assert download.headers["content-type"] == "application/gzip"
    (path,) = tmp_path.glob("*/*.jsonl.gz")
    records = read_session(path)
    assert records[0]["type"] == "header"
    assert records[0]["commit"] == "test"
    assert any(r["type"] == "sample" for r in records)
    assert records[-1]["type"] == "footer"


def test_session_download_refuses_anything_but_a_session_id(tmp_path: Path) -> None:
    with _app(tmp_path) as client:
        for bad in [
            "..%2F..%2Fetc%2Fpasswd",
            "2026-12-21-12000",
            "robot.toml",
            "2026-12-21-120000",
        ]:
            assert client.get(f"/api/sessions/{bad}").status_code == 404


def test_no_sessions_root_means_no_sessions() -> None:
    with _app() as client:
        assert client.get("/api/sessions").json() == []
