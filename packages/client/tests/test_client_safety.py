"""A stop, from this client or any other, drops the motion the client was still feeding, so
clearing the stop never restarts an old move by itself (review 2026-12-21)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from lancelot_client import RobotClient


@dataclass
class FakeSocket:
    sent: list[dict[str, object]] = field(default_factory=list)
    incoming: list[str] = field(default_factory=list)

    async def send(self, message: str) -> None:
        self.sent.append(json.loads(message))

    async def recv(self) -> str:
        if not self.incoming:
            raise ConnectionError("closed")
        return self.incoming.pop(0)

    async def close(self) -> None:
        pass


def _client() -> tuple[RobotClient, FakeSocket]:
    client = RobotClient()
    socket = FakeSocket()
    client._ws = socket
    return client, socket


async def test_own_estop_and_clear_drop_pending_motion() -> None:
    client, socket = _client()
    await client.move(1.0, 0.0, duration_s=5.0)
    await client.estop()
    assert client._motion_command is None
    await client.move(1.0, 0.0, duration_s=5.0)
    await client.clear_estop()
    assert client._motion_command is None
    assert socket.sent[-1] == {"type": "clear_estop"}


async def test_a_stop_pressed_elsewhere_drops_pending_motion() -> None:
    client, socket = _client()
    await client.move(1.0, 0.0, duration_s=5.0)
    stopped = {
        "type": "telemetry", "seq": 1, "lease": "you", "estop": True, "drive": None,
        "joints": {}, "cpu_temp_c": None, "power": None,
    }  # fmt: skip
    socket.incoming.append(json.dumps(stopped))
    await client._read_loop()  # reads the one message, then the fake socket closes
    assert client._motion_command is None
