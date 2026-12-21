"""Write a `RobotConfig` as `robot.toml`. Only fields that differ from defaults are written."""

from __future__ import annotations

from lancelot_protocol.config import (
    CameraConfig,
    DriveConfig,
    LineConfig,
    MotorPins,
    RangeConfig,
    RobotConfig,
    ServoBoardConfig,
    ServoJoint,
)

HEADER = "# Written by `make scan`. Re-run the scan rather than editing by hand where you can.\n"


def robot_toml(config: RobotConfig) -> str:
    """Render the config as TOML that `load_robot_config` reads back to an equal config."""
    parts = [HEADER, f'name = "{config.name}"\n']
    if config.drive:
        parts.append(_drive(config.drive))
    if config.servos:
        parts.append(_servos(config.servos))
    if config.camera:
        parts.append(_camera(config.camera))
    if config.range:
        parts.append(_range(config.range))
    if config.line:
        parts.append(_line(config.line))
    return "\n".join(parts)


def _pins(pins: MotorPins) -> str:
    return f"{{ enable = {pins.enable}, forward = {pins.forward}, backward = {pins.backward} }}"


def _drive(drive: DriveConfig) -> str:
    return (
        "[drive]\n"
        f"left = {_pins(drive.left)}\n"
        f"right = {_pins(drive.right)}\n"
        f"pwm_hz = {drive.pwm_hz}\n"
        f"max_speed = {drive.max_speed}\n"
        f"max_turn_speed = {drive.max_turn_speed}\n"
    )


def _servos(servos: ServoBoardConfig) -> str:
    head = (
        "[servos]\n"
        f"i2c_bus = {servos.i2c_bus}\n"
        f"address = 0x{servos.address:02x}\n"
        f"frequency_hz = {servos.frequency_hz}\n"
    )
    return head + "".join("\n" + _joint(joint) for joint in servos.joints)


def _joint(joint: ServoJoint) -> str:
    return (
        "[[servos.joints]]\n"
        f'name = "{joint.name}"\n'
        f"channel = {joint.channel}\n"
        f"min_deg = {joint.min_deg}\n"
        f"max_deg = {joint.max_deg}\n"
        f"centre_deg = {joint.centre_deg}\n" + ("inverted = true\n" if joint.inverted else "")
    )


def _camera(camera: CameraConfig) -> str:
    return f'[camera]\ndevice = "{camera.device}"\npath = "{camera.path}"\n'


def _range(range_config: RangeConfig) -> str:
    return (
        "[range]\n"
        f"trigger = {range_config.trigger}\n"
        f"echo = {range_config.echo}\n"
        f"max_distance_m = {range_config.max_distance_m}\n"
    )


def _line(line: LineConfig) -> str:
    return (
        "[line]\n"
        f"left = {line.left}\n"
        f"middle = {line.middle}\n"
        f"right = {line.right}\n"
        f'line_level = "{line.line_level}"\n'
    )
