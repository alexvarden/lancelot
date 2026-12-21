# 0009 — The obstacle stop lives in the governor and fails safe

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0007-sensors-and-obstacle-stop.md

## Context

Alex asked for the robot to refuse to drive into things. The only range sensor is one forward
HC-SR04. With gpiozero's driver it dropped single readings to the far wall (~2.4 m) dozens of times
a minute, and that driver repeats its last value when echoes stop, which would hide an unplugged
sensor.

## Decision

- The rule sits in `SafetyGovernor`, beside the deadman and lease, so every client gets it, and
  it's applied every control tick, not only when a command arrives.
- Forward motion is removed while the nearest reading over the last 0.5 s is under
  `obstacle_stop_m` (default 15 cm). Turning and reversing still work.
- No valid reading for 1 s also blocks forward (fails safe). `obstacle_stop_m = 0` turns the rule
  off.
- Our own HC-SR04 driver times echoes from pin-edge timestamps and reports `None` for no echo.
  On the robot it read 51.7–56.1 cm with no dropouts.

## Alternatives

- Do it in the UI: scripts and future agents would bypass it.
- Use the latest reading, or a median: one dropout would release the stop.
- Fail open on no reading: an unplugged sensor would silently disable the stop.

## Consequences

Covering the sensor, or a soft surface that absorbs the echo, blocks forward until it reads
again. The stop only protects the front, in a narrow cone. Alex tested it on the robot: "stop test
passed".
