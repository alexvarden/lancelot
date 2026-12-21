"""`lancelot-sim`: the real robot server on simulated hardware.

Same governor, API and UI as the robot, plus a viewer page and ground-truth endpoints that only
exist in the sim.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import asdict
from importlib.resources import files

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from lancelot_robot.server.app import AppDeps, create_app
from lancelot_robot.settings import Settings, load_robot_config
from pydantic_settings import BaseSettings, SettingsConfigDict

from lancelot_sim.hardware import sim_hardware
from lancelot_sim.runner import SimRunner, SimWorld, Snapshot
from lancelot_sim.world import DEFAULT_SCENARIO, SCENARIOS

STREAM_SECONDS = 0.1


class SimSettings(BaseSettings):
    """Which world to load (`LANCELOT_SIM_SCENARIO`)."""

    model_config = SettingsConfigDict(env_prefix="LANCELOT_SIM_")

    scenario: str = DEFAULT_SCENARIO


def sim_routes(runner: SimRunner) -> Callable[[FastAPI], None]:
    """The sim-only endpoints. Ground truth (pose, detections) never exists on a robot."""

    def add(app: FastAPI) -> None:
        @app.get("/sim", response_class=HTMLResponse)
        def viewer() -> str:
            """Robot camera and overhead view side by side."""
            return files("lancelot_sim").joinpath("viewer.html").read_text()

        @app.get("/api/frame")
        def robot_frame() -> Response:
            """The robot camera's latest JPEG."""
            return _jpeg(runner.snapshot.robot_jpeg)

        @app.get("/api/frame/overhead")
        def overhead_frame() -> Response:
            """The overhead camera's latest JPEG."""
            return _jpeg(runner.snapshot.overhead_jpeg)

        @app.get("/api/frame/stream")
        def robot_stream() -> StreamingResponse:
            """MJPEG of the robot camera."""
            return _mjpeg(runner, lambda s: s.robot_jpeg)

        @app.get("/api/frame/overhead/stream")
        def overhead_stream() -> StreamingResponse:
            """MJPEG of the overhead camera."""
            return _mjpeg(runner, lambda s: s.overhead_jpeg)

        @app.get("/api/sim/detections")
        def ground_truth_detections() -> list[dict[str, object]]:
            """What a perfect detector would report now."""
            return [asdict(d) for d in runner.snapshot.detections]

        @app.get("/api/sim/pose")
        def ground_truth_pose() -> dict[str, float]:
            """The robot's true pose, for scoring and tests."""
            return asdict(runner.snapshot.pose)

    return add


def _jpeg(frame: bytes | None) -> Response:
    if frame is None:
        raise HTTPException(status_code=503, detail="no frame yet")
    return Response(content=frame, media_type="image/jpeg")


def _mjpeg(runner: SimRunner, pick: Callable[[Snapshot], bytes | None]) -> StreamingResponse:
    async def frames() -> AsyncIterator[bytes]:
        while True:
            frame = pick(runner.snapshot)
            if frame:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
            await asyncio.sleep(STREAM_SECONDS)

    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


def main() -> None:
    """Run the robot server on the simulated robot."""
    settings = Settings()
    scenario_name = SimSettings().scenario
    if scenario_name not in SCENARIOS:
        raise SystemExit(
            f"unknown scenario {scenario_name!r}; known: {', '.join(sorted(SCENARIOS))}"
        )
    config = load_robot_config(settings.config_path)
    runner = SimRunner(SimWorld.load(SCENARIOS[scenario_name]))
    runner.start()
    runner.ready.wait(5)
    deps = AppDeps(
        config=config,
        hardware=sim_hardware(config, runner),
        clock=time.monotonic,
        read_cpu_temp=lambda: None,
        web_dir=settings.web_dir,
        sessions_root=settings.sessions_dir,
    )
    try:
        uvicorn.run(create_app(deps, sim_routes(runner)), host=settings.host, port=settings.port)
    finally:
        runner.stop()


if __name__ == "__main__":
    main()
