"""The client's lifecycle, deadman feeder and frame grabs, through fake ports (no robot, no
network): connect takes the lease, close gives it back once, the feeder re-sends only until the
behaviour's time is up, and a missing or broken frame is None rather than an exception."""

from __future__ import annotations

import asyncio
import base64
import json
from dataclasses import dataclass, field

import cv2
import httpx
import numpy as np
import pytest
from lancelot_client import (
    ClientPorts,
    RobotClient,
    encode_image_png_b64,
    parse_client_message,
    parse_server_message,
    resize_to_width,
)
from lancelot_protocol.messages import Move, Telemetry

TELEMETRY = {
    "type": "telemetry", "seq": 3, "lease": "you", "estop": False, "drive": None,
    "joints": {}, "cpu_temp_c": None, "power": None,
}  # fmt: skip


@dataclass
class FakeSocket:
    sent: list[dict[str, object]] = field(default_factory=list)
    incoming: list[str] = field(default_factory=list)
    closed: bool = False
    fail_sends: bool = False

    async def send(self, message: str) -> None:
        if self.fail_sends:
            raise ConnectionError("gone")
        self.sent.append(json.loads(message))

    async def recv(self) -> str:
        if not self.incoming:
            await asyncio.sleep(3600)  # nothing more: wait like a quiet connection
        return self.incoming.pop(0)

    async def close(self) -> None:
        self.closed = True


@dataclass
class FakeClock:
    now: float = 100.0

    def __call__(self) -> float:
        return self.now


def _client(socket: FakeSocket, clock: FakeClock | None = None, **ports: object) -> RobotClient:
    async def open_socket(url: str) -> FakeSocket:
        assert url == "ws://robot:8000/ws"
        return socket

    return RobotClient(
        host="robot",
        ports=ClientPorts(open_socket=open_socket, clock=clock or FakeClock(), **ports),  # type: ignore[arg-type]
    )


async def test_connect_takes_the_lease_and_reads_telemetry() -> None:
    socket = FakeSocket(incoming=[json.dumps(TELEMETRY)])
    async with _client(socket) as client:
        await asyncio.sleep(0.01)
        assert socket.sent[0] == {"type": "acquire"}
        assert client.telemetry is not None
        assert client.telemetry.seq == 3
    assert socket.sent[-1] == {"type": "release"}
    assert socket.closed


async def test_close_is_once_only_and_tolerates_a_dead_connection() -> None:
    socket = FakeSocket()
    client = _client(socket)
    await client.connect()
    socket.fail_sends = True
    await client.close()  # the release can't be sent: no exception
    await client.close()
    assert not socket.closed  # never reached: the send failed first, and close ran once


async def test_closing_an_unconnected_client_does_nothing() -> None:
    await RobotClient().close()


async def test_the_feeder_resends_a_move_only_until_its_duration_ends() -> None:
    clock = FakeClock()
    client = _client(FakeSocket(), clock)
    client._ws = FakeSocket()
    await client.move(0.5, 0.1, duration_s=2.0)
    assert client._due_move() == Move(forward=0.5, turn=0.1)
    clock.now += 1.9
    assert client._due_move() == Move(forward=0.5, turn=0.1)
    clock.now += 0.2
    assert client._due_move() is None


async def test_a_one_shot_move_is_never_resent() -> None:
    client = _client(FakeSocket())
    client._ws = FakeSocket()
    await client.move(0.5, 0.0)
    assert client._due_move() is None


async def test_the_feeder_task_sends_the_due_move() -> None:
    socket = FakeSocket()
    client = _client(socket)
    async with client:
        await client.move(0.4, 0.0, duration_s=10.0)
        await asyncio.sleep(0.05)
    moves = [m for m in socket.sent if m["type"] == "move"]
    assert len(moves) >= 2  # the move itself, then at least one re-send from the feeder


async def test_joint_sends_a_joint_command() -> None:
    socket = FakeSocket()
    client = _client(socket)
    client._ws = socket
    await client.joint("cam_tilt", 20.0)
    assert socket.sent == [{"type": "joint", "name": "cam_tilt", "deg": 20.0}]


async def test_sending_before_connecting_is_an_error() -> None:
    with pytest.raises(RuntimeError, match="not connected"):
        await RobotClient().joint("cam_tilt", 0.0)


def _jpeg(width: int, height: int) -> bytes:
    ok, buf = cv2.imencode(".jpg", np.zeros((height, width, 3), dtype=np.uint8))
    assert ok
    return buf.tobytes()


def _http_client(handler: httpx.MockTransport) -> RobotClient:
    return RobotClient(frame_source="http", ports=ClientPorts(http_transport=handler))


async def test_a_sim_frame_is_fetched_and_resized() -> None:
    ok = httpx.MockTransport(lambda _: httpx.Response(200, content=_jpeg(640, 480)))
    client = _http_client(ok)
    frame = await client.frame(320)
    assert frame is not None
    assert frame.shape == (240, 320, 3)
    png = await client.frame_png_b64(160)
    assert png is not None
    assert base64.b64decode(png).startswith(b"\x89PNG")


@pytest.mark.parametrize(
    "respond",
    [
        lambda _: httpx.Response(503),
        lambda _: httpx.Response(200, content=b"not a jpeg"),
        lambda request: (_ for _ in ()).throw(httpx.ConnectError("down", request=request)),
    ],
    ids=["no frame yet", "garbage", "sim down"],
)
async def test_no_usable_frame_is_none(respond: object) -> None:
    client = _http_client(httpx.MockTransport(respond))  # type: ignore[arg-type]
    assert await client.frame() is None
    assert await client.frame_png_b64() is None


def test_resizing_keeps_the_aspect_ratio_and_passes_none_through() -> None:
    img = np.zeros((480, 640, 3), dtype=np.uint8)
    resized = resize_to_width(img, 320)
    assert resized is not None
    assert resized.shape == (240, 320, 3)
    assert resize_to_width(img, 640) is img
    assert resize_to_width(None, 320) is None


def test_frames_encode_as_png_for_the_llm() -> None:
    encoded = encode_image_png_b64(np.zeros((4, 4, 3), dtype=np.uint8))
    assert base64.b64decode(encoded).startswith(b"\x89PNG")


def test_messages_parse_or_are_none() -> None:
    assert isinstance(parse_server_message(json.dumps(TELEMETRY)), Telemetry)
    assert parse_server_message("{") is None
    assert parse_client_message('{"type": "estop"}') is not None
    assert parse_client_message('{"type": "warp"}') is None
