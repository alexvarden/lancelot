# 0007 — The robot mixes forward/turn into track speeds

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0005-control-ui.md

## Context

The joystick gives forward and turn. Tracks need left and right speeds. Spin turns need more power
than rolling (Alex: "painfully slow when turning" at the 60% cap). The mixing could live in the
page or on the robot.

## Decision

A `move{forward, turn}` command. The robot mixes it: left = forward + turn, right = forward − turn,
scaled back into −1..1. The cap blends from `max_speed` (straight) to `max_turn_speed` (spinning)
by the turn's share of the command. It is deadman-bound and lease-checked like `drive`, which
stays for scripts that want direct track control.

## Alternatives

Mix in the browser and send `drive`: every client (page, scripts, a future agent) would repeat
the maths and the cap rules, and a client bug could bypass the turn cap logic.

## Consequences

One tested rule (hand-worked cases in `test_safety.py`) for every client. Changing how the robot
turns is a robot change, not a UI release.
