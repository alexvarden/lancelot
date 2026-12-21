# Prototype 0001 — Control UI

Status: approved
Plan: docs/plans/0005-control-ui.md
Built: 2026-12-21

## What it tests

Whether the instrument-panel look, the responsive dashboard (phone: video, joystick + tilt, status
strip and sheet; ≥ 768 px: telemetry panel on the right; ≥ 1024 px: controls in one row) and the
joystick feel right, and whether every robot state reads clearly, before anything is wired to the
robot.

## How to try it

- On the robot: http://lancelot.local:8000/#/states (phone or Mac, home Wi-Fi). Each link is one
  state on mock data. It's clickable: take control, drag the joystick (the panel shows the track
  speeds it would send), tilt, stop and clear, switch theme.
- Locally: `make dev`, then http://127.0.0.1:5173/#/states.
- The old harness, which still drives the real robot: `#/harness`.

States: in control, not in control, someone else driving, e-stopped, link lost, video lost, power
low now, power dipped since boot, connecting, nothing fitted, hostile (long names, two joints, 40
events).

## Checked before review

All 11 states at 390, 768 and 1280 px in dark and light: no element past the right edge (66
checks), and the screenshots read. Fixed along the way:

- a long robot name widened the phone grid and pushed the controls off-screen
- the tablet controls row overlapped the "someone else is driving" note
- the mock video took on the light theme
- link lost left stale "power ok / you're driving" in the strip
- dangers (link lost, power low) now get an alert bar

## Feedback

Alex (2026-12-21): "yes approved this look implement on the bot". No changes asked for.

## Decision

Approved as built. The build wires the same components to the live robot.
