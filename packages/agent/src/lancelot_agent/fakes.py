"""A fake robot client for tests and the prototype: no WS, no RTSP, scripted telemetry.

Records the `Move`/`joint` commands it receives so a test can assert the loop never sends raw
track speeds in `gentle` mode, and that every command went through this client (not hardware).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from lancelot_protocol.messages import (
    LeaseHolder,
    ObstacleReason,
    RangeReading,
    Telemetry,
    TrackSpeeds,
)

from lancelot_agent.tools import GentleParams


@dataclass
class RecordedMove:
    """One move the fake client received."""

    forward: float
    turn: float


@dataclass
class FakeRobotClient:
    """A scripted robot client. `telemetry` is set by the test; `moves` records what was sent."""

    telemetry: Telemetry | None = None
    moves: list[RecordedMove] = field(default_factory=list)
    joints: list[tuple[str, float]] = field(default_factory=list)
    connected: bool = True
    _closed: bool = False
    # The frame to return from `frame()`, or None.
    frame_image: np.ndarray | None = None
    frame_calls: int = 0

    async def __aenter__(self) -> FakeRobotClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.close()

    async def connect(self) -> None:
        self.connected = True

    async def close(self) -> None:
        self._closed = True

    async def move(self, forward: float, turn: float, duration_s: float | None = None) -> None:
        self.moves.append(RecordedMove(forward, turn))

    async def joint(self, name: str, deg: float) -> None:
        self.joints.append((name, deg))

    async def estop(self) -> None:
        pass

    async def clear_estop(self) -> None:
        pass

    async def frame(self, width: int = 320) -> np.ndarray | None:
        self.frame_calls += 1
        return self.frame_image

    async def frame_png_b64(self, width: int = 320) -> str | None:
        return None

    def assert_gentle_speeds(self, params: GentleParams) -> None:
        """Assert every move used gentle-tier speeds (the LLM never set raw speeds)."""
        for m in self.moves:
            assert abs(m.forward) <= params.assertive_max_speed, f"forward {m.forward} too fast"
            assert abs(m.turn) <= params.assertive_max_speed, f"turn {m.turn} too fast"


def make_telemetry(
    *,
    obstacle: ObstacleReason | None = None,
    distance_m: float | None = 1.0,
    lease: LeaseHolder = LeaseHolder.YOU,
    estop: bool = False,
    joints: dict[str, float] | None = None,
) -> Telemetry:
    """Build a telemetry sample for tests."""
    return Telemetry(
        seq=0,
        lease=lease,
        estop=estop,
        drive=TrackSpeeds(left=0.0, right=0.0),
        joints=joints or {},
        cpu_temp_c=None,
        power=None,
        video=None,
        range=RangeReading(distance_m=distance_m),
        line=None,
        obstacle=obstacle,
    )


__all__ = ["FakeRobotClient", "RecordedMove", "make_telemetry"]
