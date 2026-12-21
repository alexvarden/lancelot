"""`lancelot-scan`: run the guided hardware scan on the robot and write `robot.toml`."""

from __future__ import annotations

import argparse
import difflib
from pathlib import Path

from lancelot_protocol.config import RobotConfig

from lancelot_robot.scan.flow import ScanHardware, ScanIO, confirm, run_scan, scan_line, scan_range
from lancelot_robot.scan.hardware import RobotScanHardware
from lancelot_robot.scan.toml import robot_toml
from lancelot_robot.settings import Settings, load_robot_config


class TerminalIO:
    """`ScanIO` on the terminal."""

    def ask(self, prompt: str) -> str:
        """Read a line."""
        return input(prompt)

    def say(self, text: str) -> None:
        """Print a line."""
        print(text)


def scan_sensors_only(io: ScanIO, hw: ScanHardware, existing: RobotConfig) -> RobotConfig:
    """Re-scan just the ultrasonic and line tracker, keeping everything else (plan 0007)."""
    return existing.model_copy(update={"range": scan_range(io, hw), "line": scan_line(io, hw)})


def main() -> None:
    """Scan, show the result (and a diff against any existing file), and write on a yes."""
    parser = argparse.ArgumentParser(description="Guided hardware scan; writes robot.toml.")
    parser.add_argument("--only", choices=["all", "sensors"], default="all")
    only = parser.parse_args().only
    io = TerminalIO()
    target = Settings().config_path
    hardware = RobotScanHardware()
    try:
        if only == "sensors":
            existing = load_robot_config(target) if target.exists() else RobotConfig()
            config = scan_sensors_only(io, hardware, existing)
        else:
            config = run_scan(io, hardware)
    finally:
        hardware.close()
    text = robot_toml(config)
    io.say(_diff(target, text))
    if confirm(io, f"Write {target}? Type yes"):
        target.write_text(text)
        io.say(f"Wrote {target}.")


def _diff(target: Path, text: str) -> str:
    if not target.exists():
        return text
    old = target.read_text().splitlines(keepends=True)
    diff = difflib.unified_diff(old, text.splitlines(keepends=True), str(target), "scan")
    return "".join(diff) or "No change from the existing file."


if __name__ == "__main__":
    main()
