"""`lancelot-scan`: run the guided hardware scan on the robot and write `robot.toml`."""

from __future__ import annotations

import difflib
from pathlib import Path

from lancelot_robot.scan.flow import confirm, run_scan
from lancelot_robot.scan.hardware import RobotScanHardware
from lancelot_robot.scan.toml import robot_toml
from lancelot_robot.settings import Settings


class TerminalIO:
    """`ScanIO` on the terminal."""

    def ask(self, prompt: str) -> str:
        """Read a line."""
        return input(prompt)

    def say(self, text: str) -> None:
        """Print a line."""
        print(text)


def main() -> None:
    """Scan, show the result (and a diff against any existing file), and write on a yes."""
    io = TerminalIO()
    target = Settings().config_path
    hardware = RobotScanHardware()
    try:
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
