"""`lancelot-motors-off`: drive every motor pin low, from outside the robot server.

Linux leaves a GPIO at its last level when the process that set it dies (measured on the robot
with `kill -9`, plan 0006). If the server crashed mid-drive the tracks would keep running, and the
deadman and obstacle stop died with it. systemd runs this after the server stops for any reason
(`ExecStopPost=+`, as root), so the motors stop even when the server couldn't stop them itself.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable

from lancelot_protocol.config import RobotConfig

from lancelot_robot.settings import Settings, load_robot_config

PinWriter = Callable[[int], None]


def motor_pins(config: RobotConfig) -> list[int]:
    """Every pin the drive uses (enable and both directions, both tracks)."""
    if config.drive is None:
        return []
    return [
        pin
        for side in (config.drive.left, config.drive.right)
        for pin in (side.enable, side.forward, side.backward)
    ]


def drive_low(pins: list[int], write_low: PinWriter) -> list[int]:
    """Drive each pin low; carry on past a failure so one bad pin can't leave the rest running."""
    done = []
    for pin in pins:
        try:
            write_low(pin)
        except Exception as error:
            print(f"motors-off: pin {pin} failed: {error}")
            continue
        done.append(pin)
    return done


def pinctrl_low(pin: int) -> None:  # robot only: needs root and the Pi's pinctrl tool
    """Make the pin an output driven low, directly in the pin hardware.

    Not gpiozero: releasing a pin there turns it back into a floating input (measured), which an
    L298 can read as "on". `pinctrl` sets the pin and leaves it set after this process exits.
    """
    subprocess.run(["pinctrl", "set", str(pin), "op", "dl"], check=True, timeout=2)


def main() -> None:
    """Stop the motors using the pins in `robot.toml`."""
    pins = motor_pins(load_robot_config(Settings().config_path))
    done = drive_low(pins, pinctrl_low)
    print(f"motors-off: drove {len(done)}/{len(pins)} motor pins low: {done}")


if __name__ == "__main__":
    main()
