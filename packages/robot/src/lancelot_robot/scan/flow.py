"""The guided hardware scan: ask the hardware what answers, ask Alex what moved, build `robot.toml`.

Talks to the person through `ScanIO` and to the robot through `ScanHardware`, so the whole flow is
tested with scripted answers and a fake robot. Candidate pins and channels are Adeept's wiring and
are only candidates: this is the one place they appear in code, because the scan's job is to
confirm them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Protocol

from lancelot_protocol.config import (
    CameraConfig,
    DriveConfig,
    JointName,
    LineConfig,
    MotorPins,
    RangeConfig,
    RobotConfig,
    ServoBoardConfig,
    ServoJoint,
)

SERVO_BOARD_ADDRESS = 0x40
OLED_ADDRESS = 0x3C
SERVO_CHANNELS = range(16)
WIGGLE_DEGREES = (90, 85, 80, 85, 90, 95, 100, 95, 90)  # +-10 deg at about 30 deg/s
WIGGLE_STEP_SECONDS = 0.17
MAX_NUDGE_DEG = 20
JOINT_NAME = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


@dataclass(frozen=True)
class MotorChannel:
    """One L298 channel as Adeept wired it. `pin_a` is driven during the test pulse."""

    label: str
    enable: int
    pin_a: int
    pin_b: int


RANGE_CANDIDATE = (11, 8)  # trigger, echo: Adeept's wiring
LINE_CANDIDATES = (20, 16, 19)  # Adeept's left, middle, right: confirmed by the scan
HAND_RANGE_M = (0.10, 0.40)

MOTOR_CHANNELS = (
    MotorChannel("A", enable=4, pin_a=14, pin_b=15),
    MotorChannel("B", enable=17, pin_a=27, pin_b=18),
)


@dataclass(frozen=True)
class Webcam:
    """A video capture device found on the robot."""

    device: str
    name: str


class ScanIO(Protocol):
    """The person at the robot."""

    def ask(self, prompt: str) -> str:
        """Ask a question and return the typed answer."""
        ...

    def say(self, text: str) -> None:
        """Tell them something."""
        ...


class ScanHardware(Protocol):
    """What the scan needs from the robot."""

    def i2c_addresses(self) -> list[int]:
        """Return every address that answers on the I2C bus."""
        ...

    def webcams(self) -> list[Webcam]:
        """Return the capture devices, one per physical camera."""
        ...

    def move_servo(self, channel: int, deg: float) -> None:
        """Pulse a servo channel for an angle on the default 500-2500 us range."""
        ...

    def relax_servo(self, channel: int) -> None:
        """Stop pulsing a servo channel."""
        ...

    def pulse_motor(self, channel: MotorChannel) -> None:
        """Drive `pin_a` of one L298 channel at 30% for 0.5 s, then stop."""
        ...

    def pause(self, seconds: float) -> None:
        """Wait, so servo motion stays slow."""
        ...

    def range_reading(self, trigger: int, echo: int) -> float | None:
        """A settled distance from the ultrasonic on these pins (median of a few pings)."""
        ...

    def input_levels(self, pins: tuple[int, ...]) -> tuple[int, ...]:
        """The current level (0/1) of each pin."""
        ...


@dataclass(frozen=True)
class JointLimits:
    """A joint being calibrated: where it is and what has been marked."""

    position: float = 90
    min_deg: float | None = None
    max_deg: float | None = None
    centre_deg: float | None = None
    inverted: bool = False


def run_scan(io: ScanIO, hw: ScanHardware) -> RobotConfig:
    """Walk through every step and return the config for what is fitted."""
    addresses = scan_i2c(io, hw)
    camera = scan_webcam(io, hw)
    servos = None
    if SERVO_BOARD_ADDRESS in addresses:
        servos = ServoBoardConfig(joints=scan_servos(io, hw))
    drive = scan_tracks(io, hw)
    return RobotConfig(
        drive=drive,
        servos=servos,
        camera=camera,
        range=scan_range(io, hw),
        line=scan_line(io, hw),
    )


def scan_range(io: ScanIO, hw: ScanHardware) -> RangeConfig | None:
    """Check the ultrasonic sees a hand at about 20 cm."""
    trigger, echo = RANGE_CANDIDATE
    for _ in range(2):
        io.ask("Ultrasonic: hold your hand about 20 cm in front of it, then press Enter: ")
        reading = hw.range_reading(trigger, echo)
        shown = "no echo" if reading is None else f"{reading * 100:.0f} cm"
        if reading is not None and HAND_RANGE_M[0] <= reading <= HAND_RANGE_M[1]:
            io.say(f"Ultrasonic: {shown}. Fitted.")
            return RangeConfig(trigger=trigger, echo=echo)
        io.say(f"Ultrasonic read {shown}, expected 10-40 cm.")
    io.say("Ultrasonic not confirmed: not fitted in this config (the obstacle stop is off).")
    return None


def scan_line(io: ScanIO, hw: ScanHardware) -> LineConfig | None:
    """Find which pin is which line sensor, and whether a line reads high or low."""
    if not confirm(
        io, "Line tracker: robot on a light surface, with something dark to hand? Type yes"
    ):
        io.say("Line tracker skipped: not fitted in this config.")
        return None
    baseline = hw.input_levels(LINE_CANDIDATES)
    found: dict[str, tuple[int, int]] = {}
    for side in ("left", "middle", "right"):
        io.ask(f"Put something dark under the {side.upper()} sensor only, then press Enter: ")
        levels = hw.input_levels(LINE_CANDIDATES)
        changed = [
            (pin, level)
            for pin, level, was in zip(LINE_CANDIDATES, levels, baseline, strict=True)
            if level != was
        ]
        if len(changed) != 1:
            io.say(f"{side}: expected one sensor to change, saw {len(changed)}.")
            continue
        found[side] = changed[0]
    if set(found) != {"left", "middle", "right"} or len({pin for pin, _ in found.values()}) != 3:
        io.say("Line tracker not confirmed: not fitted in this config.")
        return None
    line_level = "high" if found["left"][1] else "low"
    io.say(f"Line tracker fitted; a line reads {line_level}.")
    return LineConfig(
        left=found["left"][0],
        middle=found["middle"][0],
        right=found["right"][0],
        line_level=line_level,
    )


def scan_i2c(io: ScanIO, hw: ScanHardware) -> list[int]:
    """Report what answers on the I2C bus."""
    addresses = hw.i2c_addresses()
    io.say("I2C: " + (", ".join(f"0x{a:02x}" for a in addresses) or "nothing answered"))
    if SERVO_BOARD_ADDRESS not in addresses:
        io.say(
            "No servo board at 0x40. Is the HAT switch on with the batteries in? Skipping servos."
        )
    if OLED_ADDRESS in addresses:
        io.say("OLED found at 0x3c (not used yet).")
    return addresses


def scan_webcam(io: ScanIO, hw: ScanHardware) -> CameraConfig | None:
    """Pick the first webcam, if any."""
    cams = hw.webcams()
    if not cams:
        io.say("Webcam: none found.")
        return None
    io.say("Webcam: " + "; ".join(f"{c.name} at {c.device}" for c in cams))
    return CameraConfig(device=cams[0].device)


def scan_servos(io: ScanIO, hw: ScanHardware) -> tuple[ServoJoint, ...]:
    """Wiggle each channel, name what moved, then calibrate each named joint."""
    if not confirm(io, "Nothing on the servos that could bind or pinch? Type yes to wiggle each"):
        io.say("Servo scan skipped.")
        return ()
    named: list[tuple[int, JointName]] = []
    for channel in SERVO_CHANNELS:
        wiggle(hw, channel)
        name = ask_joint_name(io, channel, {n for _, n in named})
        if name:
            named.append((channel, name))
    return tuple(calibrate_joint(io, hw, channel, name) for channel, name in named)


def wiggle(hw: ScanHardware, channel: int) -> None:
    """Move a channel +-10 degrees around 90, slowly, then relax it."""
    for deg in WIGGLE_DEGREES:
        hw.move_servo(channel, deg)
        hw.pause(WIGGLE_STEP_SECONDS)
    hw.relax_servo(channel)


def ask_joint_name(io: ScanIO, channel: int, taken: set[JointName]) -> JointName | None:
    """Ask what moved on a channel. Empty means nothing."""
    while True:
        answer = io.ask(
            f"Channel {channel}: what moved? Name it (e.g. cam_tilt), Enter for nothing: "
        )
        answer = answer.strip().lower()
        if not answer:
            return None
        if JOINT_NAME.match(answer) and answer not in taken:
            return JointName(answer)
        io.say("Use lower-case letters, digits and _, not already used.")


def calibrate_joint(io: ScanIO, hw: ScanHardware, channel: int, name: JointName) -> ServoJoint:
    """Nudge a joint to find its safe min, max and centre."""
    io.say(f"Calibrating {name}: nudge with +5 / -5, mark with min, max, centre, then done.")
    state = JointLimits()
    hw.move_servo(channel, state.position)
    while True:
        state, message, finished = next_limits(state, io.ask(f"{name} at {state.position:g}°: "))
        if message:
            io.say(message)
        if finished:
            break
        hw.move_servo(channel, state.position)
    hw.relax_servo(channel)
    # `next_limits` only reports finished once all three marks are set.
    assert state.min_deg is not None
    assert state.max_deg is not None
    assert state.centre_deg is not None
    return ServoJoint(
        name=name,
        channel=channel,
        min_deg=state.min_deg,
        max_deg=state.max_deg,
        centre_deg=state.centre_deg,
        inverted=state.inverted,
    )


def next_limits(state: JointLimits, command: str) -> tuple[JointLimits, str | None, bool]:
    """Apply one calibration command. Returns the new state, a message, and whether done."""
    command = command.strip().lower()
    marks = {"min": "min_deg", "max": "max_deg", "centre": "centre_deg"}
    if command in marks:
        return _mark(state, marks[command]), None, False
    if command == "done":
        return _finish(state)
    try:
        nudge = float(command)
    except ValueError:
        return state, "Try +5, -5, min, max, centre or done.", False
    if abs(nudge) > MAX_NUDGE_DEG:
        return state, f"Nudges are at most {MAX_NUDGE_DEG}°.", False
    return replace(state, position=min(180, max(0, state.position + nudge))), None, False


def _mark(state: JointLimits, field_name: str) -> JointLimits:
    if field_name == "min_deg":
        return replace(state, min_deg=state.position)
    if field_name == "max_deg":
        return replace(state, max_deg=state.position)
    return replace(state, centre_deg=state.position)


def _finish(state: JointLimits) -> tuple[JointLimits, str | None, bool]:
    """Check the marks. `min` above `max` means the servo runs backwards for this joint."""
    low, mid, high = state.min_deg, state.centre_deg, state.max_deg
    if low is None or mid is None or high is None:
        return state, "Mark min, max and centre first.", False
    if low > high:
        state = replace(state, min_deg=high, max_deg=low, inverted=True)
        low, high = high, low
    if not low <= mid <= high:
        return state, "Centre must lie between min and max. Re-mark them.", False
    message = "Servo runs backwards for this joint: saved as inverted." if state.inverted else None
    return state, message, True


def scan_tracks(io: ScanIO, hw: ScanHardware) -> DriveConfig | None:
    """Pulse each motor channel and ask which track moved, and which way."""
    if not confirm(io, "Are BOTH tracks off the ground? Type yes to pulse each at 30% for 0.5 s"):
        io.say("Track scan skipped: drive not fitted in this config.")
        return None
    sides: dict[str, MotorPins] = {}
    for channel in MOTOR_CHANNELS:
        hw.pulse_motor(channel)
        side = choose(io, f"Motor {channel.label}: which track moved? l / r / n: ", "lrn")
        if side == "n" or side in sides:
            io.say("Ignored: nothing moved, or that side is already assigned.")
            continue
        sides[side] = pins_for(channel, choose(io, "Which way did it turn? f / b: ", "fb"))
    if set(sides) != {"l", "r"}:
        io.say("Drive needs both tracks confirmed: not fitted in this config.")
        return None
    return DriveConfig(left=sides["l"], right=sides["r"])


def pins_for(channel: MotorChannel, direction_of_pin_a: str) -> MotorPins:
    """Assign forward/backward from which way the track turned when `pin_a` was driven."""
    if direction_of_pin_a == "f":
        return MotorPins(enable=channel.enable, forward=channel.pin_a, backward=channel.pin_b)
    return MotorPins(enable=channel.enable, forward=channel.pin_b, backward=channel.pin_a)


def confirm(io: ScanIO, question: str) -> bool:
    """Only an explicit `yes` counts."""
    return io.ask(f"{question}: ").strip().lower() == "yes"


def choose(io: ScanIO, prompt: str, options: str) -> str:
    """Ask until the answer is one of the single-letter `options`."""
    while True:
        answer = io.ask(prompt).strip().lower()
        if len(answer) == 1 and answer in options:
            return answer
