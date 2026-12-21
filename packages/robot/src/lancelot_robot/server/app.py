"""FastAPI app: REST for state, a WebSocket for control and telemetry, static files for the UI."""

from __future__ import annotations

import asyncio
import itertools
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from lancelot_protocol.config import RobotConfig
from lancelot_protocol.history import HistoryResponse, SessionSummary
from lancelot_protocol.inventory import Inventory, inventory_from_config
from lancelot_protocol.messages import (
    Acquire,
    ClearEStop,
    Drive,
    EStop,
    Event,
    EventCode,
    Move,
    MoveJoint,
    Ping,
    Pong,
    PowerStatus,
    RangeReading,
    Release,
    Telemetry,
    VideoStats,
    client_message_adapter,
)
from pydantic import BaseModel, ValidationError

from lancelot_robot.control import ControlLoop
from lancelot_robot.hal.ports import Hardware
from lancelot_robot.history.buffer import HistoryBuffer
from lancelot_robot.history.recorder import Recorder
from lancelot_robot.history.sessions import SESSION_ID, list_sessions, session_path
from lancelot_robot.safety import ClientId, Decision, SafetyGovernor
from lancelot_robot.sensors import RangeFilter

Clock = Callable[[], float]
TemperatureReader = Callable[[], float | None]
PowerReader = Callable[[], PowerStatus | None]
VideoReader = Callable[[], VideoStats | None]

# Robot-wide history is recorded as seen by nobody in particular: lease shows only whether held.
HISTORY_VIEWER = ClientId("history")


class Health(BaseModel):
    """`GET /api/health`."""

    ok: bool
    estop: bool


@dataclass(frozen=True)
class AppDeps:
    """Everything the app needs from outside, injected so tests can swap it."""

    config: RobotConfig
    hardware: Hardware
    clock: Clock
    read_cpu_temp: TemperatureReader
    read_power: PowerReader = lambda: None
    read_video: VideoReader = lambda: None
    wall_clock: Clock = time.time
    sessions_root: Path | None = None
    session_header: Callable[[], dict[str, object]] = dict
    web_dir: Path | None = None
    run_loops: bool = True


@dataclass
class _Connection:
    """One connected client. Telemetry is per client because `lease` says you/other."""

    client: ClientId
    socket: WebSocket


@dataclass
class _Robot:
    deps: AppDeps
    governor: SafetyGovernor
    loop: ControlLoop
    recorder: Recorder
    connections: dict[ClientId, _Connection] = field(default_factory=dict)
    seq: itertools.count[int] = field(default_factory=itertools.count)
    ids: itertools.count[int] = field(default_factory=lambda: itertools.count(1))

    def handle(
        self,
        client: ClientId,
        message: Drive | Move | MoveJoint | Acquire | Release | EStop | ClearEStop,
    ) -> Decision:
        """Pass one client message to the governor, recording lease changes and refusals."""
        held_before = self.governor.holder is not None
        decision = self._dispatch(client, message)
        self.recorder.lease_changed(held_before, self.governor.holder is not None)
        if decision.code is not None:
            self.recorder.event(decision.code.value, decision.detail)
        return decision

    def disconnect(self, client: ClientId) -> None:
        """A client left: drop it, free its lease, and end its session if it was driving."""
        held_before = self.governor.holder is not None
        self.connections.pop(client, None)
        self.governor.disconnect(client)
        self.recorder.lease_changed(held_before, self.governor.holder is not None)

    def _dispatch(
        self,
        client: ClientId,
        message: Drive | Move | MoveJoint | Acquire | Release | EStop | ClearEStop,
    ) -> Decision:
        match message:
            case Drive() | Move() | MoveJoint():
                return self._motion(client, message)
            case Acquire() | Release() | EStop() | ClearEStop():
                return self._control(client, message)

    def _motion(self, client: ClientId, message: Drive | Move | MoveJoint) -> Decision:
        now = self.deps.clock()
        match message:
            case Drive():
                return self.governor.drive(client, message, now)
            case Move():
                return self.governor.move(client, message, now)
            case MoveJoint():
                return self.governor.move_joint(client, message)

    def _control(
        self, client: ClientId, message: Acquire | Release | EStop | ClearEStop
    ) -> Decision:
        match message:
            case Acquire():
                return self.governor.acquire(client)
            case Release():
                return self.governor.release(client)
            case EStop():
                return self.governor.estop()
            case ClearEStop():
                return self.governor.clear_estop(client)

    def telemetry_for(self, client: ClientId, seq: int) -> Telemetry:
        """Build the telemetry message for one client."""
        latest = self.loop.latest
        return Telemetry(
            seq=seq,
            lease=self.governor.lease_for(client),
            estop=self.governor.estop_active,
            drive=latest.drive if latest else None,
            joints=dict(latest.joints) if latest else {},
            cpu_temp_c=self.deps.read_cpu_temp(),
            power=self.deps.read_power(),
            video=self.deps.read_video(),
            range=(
                RangeReading(distance_m=self.loop.range_display(self.deps.clock()))
                if self.deps.config.range
                else None
            ),
            line=self.deps.hardware.line.read() if self.deps.hardware.line else None,
            obstacle=latest.obstacle if latest else None,
        )


async def _control_loop(robot: _Robot) -> None:
    period = 1 / robot.deps.config.safety.control_hz
    while True:
        robot.loop.step(robot.deps.clock())
        for code in robot.loop.take_events():
            robot.recorder.event(code.value)
        await asyncio.sleep(period)


async def _telemetry_loop(robot: _Robot) -> None:
    period = 1 / robot.deps.config.safety.telemetry_hz
    while True:
        seq = next(robot.seq)
        robot.recorder.sample(robot.telemetry_for(HISTORY_VIEWER, seq))
        for connection in list(robot.connections.values()):
            message = robot.telemetry_for(connection.client, seq)
            try:
                await connection.socket.send_text(message.model_dump_json())
            except (WebSocketDisconnect, RuntimeError):
                robot.disconnect(connection.client)
        await asyncio.sleep(period)


def _no_extra_routes(_: FastAPI) -> None:
    """The robot itself adds nothing beyond its own routes."""


def create_app(deps: AppDeps, add_routes: Callable[[FastAPI], None] = _no_extra_routes) -> FastAPI:
    """Build the robot's FastAPI app around one governor and control loop.

    `add_routes` lets a caller add its own endpoints (the simulator adds its viewer and
    ground-truth routes) before the UI is mounted at `/`, which would otherwise shadow them.
    """
    governor = SafetyGovernor(deps.config, deps.clock())
    recorder = Recorder(HistoryBuffer(), deps.wall_clock, deps.sessions_root, deps.session_header)
    safety = deps.config.safety
    range_filter = (
        RangeFilter(safety.obstacle_window_seconds, safety.range_timeout_seconds)
        if deps.config.range
        else None
    )
    loop = ControlLoop(governor, deps.hardware, range_filter)
    robot = _Robot(deps, governor, loop, recorder)
    inventory = inventory_from_config(deps.config)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Run the control and telemetry loops; close the hardware on the way out."""
        tasks = (
            [asyncio.create_task(_control_loop(robot)), asyncio.create_task(_telemetry_loop(robot))]
            if deps.run_loops
            else []
        )
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            recorder.close()
            deps.hardware.close()

    app = FastAPI(title="Lancelot robot", lifespan=lifespan)
    app.state.robot = robot

    @app.get("/api/health")
    def health() -> Health:
        """Liveness, plus whether an e-stop is latched."""
        return Health(ok=True, estop=governor.estop_active)

    @app.get("/api/inventory")
    def get_inventory() -> Inventory:
        """The fitted parts. The UI builds its controls from this."""
        return inventory

    @app.post("/api/estop")
    def post_estop() -> Health:
        """E-stop over plain HTTP, for when the WebSocket is not available."""
        governor.estop()
        robot.loop.step(deps.clock())
        recorder.event(EventCode.ESTOP_SET.value, "http")
        return Health(ok=True, estop=True)

    _add_history_routes(app, deps, recorder)

    @app.websocket("/ws")
    async def control_socket(socket: WebSocket) -> None:
        """One client: commands in; telemetry and events out."""
        await socket.accept()
        client = ClientId(f"c{next(robot.ids)}")
        robot.connections[client] = _Connection(client, socket)
        try:
            while True:
                await _receive_one(robot, client, socket)
        except WebSocketDisconnect:
            pass
        finally:
            robot.disconnect(client)

    add_routes(app)
    if deps.web_dir and deps.web_dir.is_dir():
        app.mount("/", StaticFiles(directory=deps.web_dir, html=True), name="web")
    return app


def _add_history_routes(app: FastAPI, deps: AppDeps, recorder: Recorder) -> None:
    """`/api/history` and the saved-session endpoints (plan 0009)."""

    @app.get("/api/history")
    def get_history(since: int = 0) -> HistoryResponse:
        """The last 10 minutes (or only samples after `since`), column by column."""
        return recorder.buffer.snapshot(since)

    @app.get("/api/sessions")
    def get_sessions() -> list[SessionSummary]:
        """Saved driving sessions, newest first."""
        return list_sessions(deps.sessions_root) if deps.sessions_root else []

    @app.get("/api/sessions/{sid}")
    def get_session(sid: str) -> FileResponse:
        """Download one session (gzip JSON lines). The id is checked before it touches a path."""
        if not deps.sessions_root or not SESSION_ID.match(sid):
            raise HTTPException(status_code=404)
        path = session_path(deps.sessions_root, sid)
        if not path.is_file():
            raise HTTPException(status_code=404)
        return FileResponse(
            path, media_type="application/gzip", filename=f"lancelot-{sid}.jsonl.gz"
        )


async def _receive_one(robot: _Robot, client: ClientId, socket: WebSocket) -> None:
    raw = await socket.receive_text()
    try:
        message = client_message_adapter.validate_json(raw)
    except ValidationError as error:
        reply = Event(code=EventCode.BAD_MESSAGE, detail=str(error.errors()[0]["msg"]))
        await socket.send_text(reply.model_dump_json())
        return
    if isinstance(message, Ping):
        await socket.send_text(Pong(id=message.id).model_dump_json())
        return
    decision = robot.handle(client, message)
    if decision.code is not None:
        reply = Event(code=decision.code, detail=decision.detail)
        await socket.send_text(reply.model_dump_json())
    if isinstance(message, EStop):
        robot.loop.step(robot.deps.clock())
