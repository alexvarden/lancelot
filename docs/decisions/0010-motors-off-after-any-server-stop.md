# 0010 — Drive the motor pins low after any server stop

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0006-deploy-and-autostart.md

## Context

Measured on the robot with spare pins:
- A process killed with `kill -9` leaves its GPIO outputs at their last level (driven high stayed
  high).
- Releasing pins through gpiozero turns them back into floating inputs, which an L298 can read as
  "on".

So if the server crashed mid-drive, the tracks would keep running. The deadman and obstacle stop
die with the process.

## Decision

The `lancelot-robot` systemd unit runs `lancelot-motors-off` as `ExecStopPost=+` (as root) after
the server stops for any reason: a clean stop, a crash, or `kill -9`. It reads the drive pins from
`robot.toml` and sets each one to output, driven low, with `pinctrl`, which writes the pin
hardware and leaves it set after the command exits. Provision also turns off the serial console,
because GPIO 14/15 are motor pins.

## Alternatives

- Rely on the server's shutdown path: it doesn't run on `kill -9` or a hard crash.
- gpiozero to drive low: it leaves the pins floating when it exits.
- A hardware watchdog that cuts motor power: no such circuit on this HAT.

## Consequences

Verified with the real service: after `kill -9`, the journal shows "motors-off: drove 6/6 motor
pins low" and all six pins read output-low. A *hung* (not dead) server isn't covered; systemd only
acts when the process exits. If that ever happens, add a systemd watchdog ping from the control
loop.
