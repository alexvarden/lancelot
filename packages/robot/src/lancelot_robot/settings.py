"""Process settings, read once from the environment (prefix `LANCELOT_`)."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from lancelot_protocol.config import RobotConfig
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """How this process runs: which config, real or fake hardware, where to listen."""

    model_config = SettingsConfigDict(env_prefix="LANCELOT_")

    config_path: Path = Path("robot.toml")
    hardware: Literal["fake", "real"] = "fake"
    host: str = "127.0.0.1"
    port: int = 8000
    web_dir: Path | None = None
    # Where driving sessions are saved; None turns session logs off (dev and tests).
    sessions_dir: Path | None = None
    # Written by `make sync` so each session records which code was running.
    commit_file: Path = Path(".commit")


def load_robot_config(path: Path) -> RobotConfig:
    """Read and validate a `robot.toml`."""
    with path.open("rb") as handle:
        return RobotConfig.model_validate(tomllib.load(handle))
