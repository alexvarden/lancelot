"""FastAPI app: REST for state, a WebSocket for control and telemetry, static files for the UI."""

from __future__ import annotations

import asyncio
import itertools
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from lancelot_protocol.config import RobotConfig
from lancelot_protocol.inventory import Inventory, inventory_from_config
from lancelot_protocol.messages import (
    Acquire,
    ClearEStop,
    ClientMessage,
    Drive,
    EStop,
    Event,
    EventCode,
    Move,
    MoveJoint,
    PowerStatus,
    Release,
    Telemetry,
    client_message_adapter,
)
from pydantic import BaseModel, ValidationError

from lancelot_robot.control import ControlLoop
from lancelot_robot.hal.ports import Hardware
from lancelot_robot.safety import ClientId, Decision, SafetyGovernor

Clock = Callable[[], float]
TemperatureReader = Callable[[], float | None]
PowerReader = Callable[[], PowerStatus | None]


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
    web_dir: Path | None = None
    run_loops: bool = True


@dataclass
class _Session:
    """One connected client. Telemetry is per client because `lease` says you/other."""

    client: ClientId
    socket: WebSocket


@dataclass
class _Robot:
    deps: AppDeps
    governor: SafetyGovernor
    loop: ControlLoop
    sessions: dict[ClientId, _Session] = field(default_factory=dict)
    seq: itertools.count[int] = field(default_factory=itertools.count)
    ids: itertools.count[int] = field(default_factory=lambda: itertools.count(1))

    def handle(self, client: ClientId, message: ClientMessage) -> Decision:
        """Pass one client message to the governor."""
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
        )


async def _control_loop(robot: _Robot) -> None:
    period = 1 / robot.deps.config.safety.control_hz
    while True:
        robot.loop.step(robot.deps.clock())
        await asyncio.sleep(period)


async def _telemetry_loop(robot: _Robot) -> None:
    period = 1 / robot.deps.config.safety.telemetry_hz
    while True:
        seq = next(robot.seq)
        for session in list(robot.sessions.values()):
            message = robot.telemetry_for(session.client, seq)
            try:
                await session.socket.send_text(message.model_dump_json())
            except (WebSocketDisconnect, RuntimeError):
                robot.sessions.pop(session.client, None)
                robot.governor.disconnect(session.client)
        await asyncio.sleep(period)


def create_app(deps: AppDeps) -> FastAPI:
    """Build the robot's FastAPI app around one governor and control loop."""
    governor = SafetyGovernor(deps.config, deps.clock())
    robot = _Robot(deps, governor, ControlLoop(governor, deps.hardware))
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
        return Health(ok=True, estop=True)

    @app.websocket("/ws")
    async def control_socket(socket: WebSocket) -> None:
        """One client: commands in; telemetry and events out."""
        await socket.accept()
        client = ClientId(f"c{next(robot.ids)}")
        robot.sessions[client] = _Session(client, socket)
        try:
            while True:
                await _receive_one(robot, client, socket)
        except WebSocketDisconnect:
            pass
        finally:
            robot.sessions.pop(client, None)
            governor.disconnect(client)

    if deps.web_dir and deps.web_dir.is_dir():
        app.mount("/", StaticFiles(directory=deps.web_dir, html=True), name="web")
    return app


async def _receive_one(robot: _Robot, client: ClientId, socket: WebSocket) -> None:
    raw = await socket.receive_text()
    try:
        message = client_message_adapter.validate_json(raw)
    except ValidationError as error:
        reply = Event(code=EventCode.BAD_MESSAGE, detail=str(error.errors()[0]["msg"]))
        await socket.send_text(reply.model_dump_json())
        return
    decision = robot.handle(client, message)
    if decision.code is not None:
        reply = Event(code=decision.code, detail=decision.detail)
        await socket.send_text(reply.model_dump_json())
    if isinstance(message, EStop):
        robot.loop.step(robot.deps.clock())
