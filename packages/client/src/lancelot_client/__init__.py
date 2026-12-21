"""Python client for Lancelot. Minimal: enough for the agent loop (plan 0014).

Sends `ClientMessage`s over the robot's WebSocket and reads `Telemetry` / `Event` back. Takes
the control lease and feeds the deadman while active. Grabs a frame from the RTSP stream for
vision. Plan 0008 formalises this; 0014 owns it until then.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

import cv2
import httpx
import numpy as np
import websockets.asyncio.client as ws_client
from lancelot_protocol.messages import (
    Acquire,
    ClearEStop,
    ClientMessage,
    EStop,
    Move,
    MoveJoint,
    Release,
    ServerMessage,
    Telemetry,
    client_message_adapter,
    server_message_adapter,
)
from websockets.exceptions import WebSocketException


class Socket(Protocol):
    """The parts of a websocket connection the client uses (a test double can stand in)."""

    async def send(self, message: str) -> None:
        """Send one text message."""
        ...

    async def recv(self) -> str | bytes:
        """Receive one message."""
        ...

    async def close(self) -> None:
        """Close the connection."""
        ...


# How often an active move is re-sent: well inside the robot's 300 ms deadman.
FEED_SECONDS = 0.2


async def _open_websocket(url: str) -> Socket:
    return await ws_client.connect(url)


@dataclass(frozen=True)
class ClientPorts:
    """The client's outside world, swappable in tests: the WebSocket, HTTP and the clock."""

    open_socket: Callable[[str], Awaitable[Socket]] = _open_websocket
    http_transport: httpx.AsyncBaseTransport | None = None  # None: the network
    clock: Callable[[], float] = time.monotonic


class RobotClient:
    """A live robot client: WS control + RTSP frame grab.

    Use as an async context manager. Takes the lease on entry, feeds the deadman while active,
    and releases on exit.
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        ws_port: int = 8000,
        rtsp_port: int = 8554,
        frame_source: str = "rtsp",
        ports: ClientPorts | None = None,
    ) -> None:
        self._host = host
        ports = ports or ClientPorts()
        self._open_socket = ports.open_socket
        self._http_transport = ports.http_transport
        self._clock = ports.clock
        self._ws_url = f"ws://{host}:{ws_port}/ws"
        self._rtsp_url = f"rtsp://{host}:{rtsp_port}/cam"
        self._frame_url = f"http://{host}:{ws_port}/api/frame"
        self._frame_source = frame_source
        self._ws: Socket | None = None
        self._latest_telemetry: Telemetry | None = None
        self._deadman_task: asyncio.Task[None] | None = None
        self._telemetry_task: asyncio.Task[None] | None = None
        self._motion_deadline: float | None = None
        self._motion_command: tuple[float, float] | None = None
        self._closed = False

    async def __aenter__(self) -> RobotClient:
        await self.connect()
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def connect(self) -> None:
        """Open the WS, take the lease, start the deadman feeder and telemetry reader."""
        self._ws = await self._open_socket(self._ws_url)
        await self._send(Acquire())
        self._telemetry_task = asyncio.create_task(self._read_loop())
        self._deadman_task = asyncio.create_task(self._feed_deadman())

    async def close(self) -> None:
        """Release the lease and close the WS. Idempotent."""
        if self._closed:
            return
        self._closed = True
        for task in (self._deadman_task, self._telemetry_task):
            if task:
                task.cancel()
        if self._ws is None:
            return
        with contextlib.suppress(ConnectionError, WebSocketException):  # already gone: fine
            await self._send(Release())
            await self._ws.close()

    @property
    def telemetry(self) -> Telemetry | None:
        """The most recent telemetry, or None before the first arrives."""
        return self._latest_telemetry

    async def move(self, forward: float, turn: float, duration_s: float | None = None) -> None:
        """Send a `move` command. The robot mixes and caps it.

        With `duration_s`, the deadman feeder re-sends the command at 5 Hz until the
        deadline — the robot keeps executing while the agent deliberates, and the
        deadman still stops it within 300 ms if the client dies or the duration ends.
        Without it, the command is one-shot (expires at the deadman, 300 ms).
        """
        self._motion_deadline = self._clock() + duration_s if duration_s is not None else None
        self._motion_command = (forward, turn)
        await self._send(Move(forward=forward, turn=turn))

    async def joint(self, name: str, deg: float) -> None:
        """Set a joint's target angle. The robot clamps and slews."""
        await self._send(MoveJoint(name=name, deg=deg))

    async def estop(self) -> None:
        """Latch the e-stop. Any client may send it. Drops any motion still being fed."""
        self._cancel_motion()
        await self._send(EStop())

    async def clear_estop(self) -> None:
        """Clear a latched e-stop. Only the lease holder. Motion never resumes by itself."""
        self._cancel_motion()
        await self._send(ClearEStop())

    def _cancel_motion(self) -> None:
        self._motion_deadline = None
        self._motion_command = None

    async def frame(self, width: int = 320) -> np.ndarray | None:
        """Grab a frame, resized to `width`. None if the source is down.

        Source: `http` (sim's /api/frame) or `rtsp` (mediamtx), set at construction.
        """
        if self._frame_source == "http":
            return await self._frame_http(width)
        return self._frame_rtsp(width)

    def _frame_rtsp(self, width: int) -> np.ndarray | None:
        """Grab from RTSP (mediamtx)."""
        cap = cv2.VideoCapture(self._rtsp_url, cv2.CAP_FFMPEG)
        try:
            ok, img = cap.read()
            return resize_to_width(img, width) if ok else None
        finally:
            cap.release()

    async def _frame_http(self, width: int) -> np.ndarray | None:
        """Grab from the sim's GET /api/frame (JPEG over HTTP)."""
        try:
            async with httpx.AsyncClient(timeout=5.0, transport=self._http_transport) as http:
                response = await http.get(self._frame_url)
        except httpx.HTTPError:  # the sim is down or slow: no frame this time
            return None
        if response.status_code != httpx.codes.OK:
            return None
        img = cv2.imdecode(np.frombuffer(response.content, dtype=np.uint8), cv2.IMREAD_COLOR)
        return resize_to_width(img, width)

    async def frame_png_b64(self, width: int = 320) -> str | None:
        """Grab a frame and return it as base64 PNG, ready for Ollama's `images` field."""
        img = await self.frame(width)
        if img is None:
            return None
        ok, buf = cv2.imencode(".png", img)
        if not ok:
            return None
        return base64.b64encode(buf.tobytes()).decode()

    async def _send(self, message: ClientMessage) -> None:
        if self._ws is None:
            raise RuntimeError("not connected")
        await self._ws.send(message.model_dump_json())

    async def _read_loop(self) -> None:
        assert self._ws is not None
        while not self._closed:
            try:
                raw = await self._ws.recv()
            except Exception:
                break
            try:
                message = server_message_adapter.validate_json(raw)
            except Exception:
                continue
            if isinstance(message, Telemetry):
                self._latest_telemetry = message
                if message.estop:  # stopped from anywhere (a phone's STOP too): drop our motion
                    self._cancel_motion()
            # Event and Pong are received but not surfaced in this minimal client.

    def _due_move(self) -> Move | None:
        """The move to re-send now, or None once its duration is over (or there isn't one)."""
        if self._motion_command is None or self._motion_deadline is None:
            return None
        if self._clock() >= self._motion_deadline:
            return None
        forward, turn = self._motion_command
        return Move(forward=forward, turn=turn)

    async def _feed_deadman(self) -> None:
        """Re-send the active move every `FEED_SECONDS` until its duration expires.

        A behaviour with a duration keeps executing while the agent thinks; when the deadline
        passes the feeder stops, and the robot's deadman halts it within 300 ms. The robot-side
        obstacle stop and e-stop are independent of what this feeder does.
        """
        while True:
            move = self._due_move()
            if move is not None:
                await self._send(move)
            await asyncio.sleep(FEED_SECONDS)


def resize_to_width(img: np.ndarray | None, width: int) -> np.ndarray | None:
    """Scale a frame to `width`, keeping its aspect ratio. None stays None (no frame)."""
    if img is None:
        return None
    height, current = img.shape[:2]
    if current == width:
        return img
    return cv2.resize(img, (width, int(height * width / current)), interpolation=cv2.INTER_AREA)


def encode_image_png_b64(img: np.ndarray) -> str:
    """Encode a numpy frame (HxWx3 BGR) as base64 PNG for Ollama's `images` field."""
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise ValueError("could not encode frame")
    return base64.b64encode(buf.tobytes()).decode()


def parse_server_message(raw: str) -> ServerMessage | None:
    """Parse one WS text frame into a ServerMessage, or None on failure. For tests/scripts."""
    try:
        return server_message_adapter.validate_json(raw)
    except Exception:
        return None


def parse_client_message(raw: str) -> ClientMessage | None:
    """Parse one WS text frame into a ClientMessage, or None on failure. For tests/scripts."""
    try:
        return client_message_adapter.validate_json(raw)
    except Exception:
        return None


__all__ = [
    "ClientPorts",
    "RobotClient",
    "encode_image_png_b64",
    "parse_client_message",
    "parse_server_message",
    "resize_to_width",
]
