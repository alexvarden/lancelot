"""Entry point: `lancelot-robot` (or `python -m lancelot_robot`). Wires settings to the app."""

from __future__ import annotations

import time
from pathlib import Path

import uvicorn
from lancelot_protocol.config import RobotConfig

from lancelot_robot.hal.fake import build_fake_hardware
from lancelot_robot.hal.ports import Hardware
from lancelot_robot.hal.real import build_real_hardware
from lancelot_robot.power import PowerReader, run_vcgencmd
from lancelot_robot.server.app import AppDeps, create_app
from lancelot_robot.settings import Settings, load_robot_config

CPU_TEMP_PATH = Path("/sys/class/thermal/thermal_zone0/temp")


def read_cpu_temp() -> float | None:
    """Return the SoC temperature in °C, or None off a Pi."""
    try:
        return int(CPU_TEMP_PATH.read_text()) / 1000
    except (OSError, ValueError):
        return None


def build_hardware(settings: Settings, config: RobotConfig) -> Hardware:
    """Build the fitted parts, real or fake, from the config."""
    if settings.hardware == "real":
        return build_real_hardware(config)
    return build_fake_hardware(config, time.monotonic)


def main() -> None:
    """Run the robot server with settings from the environment."""
    settings = Settings()
    config = load_robot_config(settings.config_path)
    deps = AppDeps(
        config=config,
        hardware=build_hardware(settings, config),
        clock=time.monotonic,
        read_cpu_temp=read_cpu_temp,
        read_power=PowerReader(run_vcgencmd, time.monotonic),
        web_dir=settings.web_dir,
    )
    uvicorn.run(create_app(deps), host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
