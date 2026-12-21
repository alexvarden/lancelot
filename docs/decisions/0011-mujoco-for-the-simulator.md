# 0011 — MuJoCo for the simulator, kept off the robot

Status: proposed
Date: 2026-12-21
Plan: docs/plans/0015-pybullet-simulator.md

## Context

Plan 0015 asked for PyBullet. PyBullet 3.2.7 has no wheel for macOS on Apple silicon with
Python 3.13, and building it from source failed. The sim needs ray casts (the ultrasonic, and
whether a person is hidden behind a wall), cameras that render, and bodies we can move by script.

The first version also put the sim inside the robot package. That pulled MuJoCo into the robot's
dependencies, made the production server import it, and rendered frames inside the 50 Hz safety
loop.

## Decision

- MuJoCo 4.2.0 (wheels for macOS arm64 and Python 3.13), as its own package, `lancelot-sim`.
- The sim runs the real robot server (governor, API, UI) with sim hardware ports. A sim-only
  hook, `create_app(..., add_routes=...)`, adds the viewer and ground-truth endpoints.
- An import contract forbids `lancelot_robot` and `lancelot_protocol` from importing
  `lancelot_sim` or `mujoco`, so it can never reach the Pi.
- One thread owns all MuJoCo state. Physics runs at 50 Hz, cameras and detections at 10 Hz,
  into a cache. The server only reads the cache and sets track speeds.
- The robot is kinematic (moved directly, stopped at walls), not a dynamic body.

## Alternatives

- PyBullet: no wheel; a source build would be a fragile dependency.
- Gazebo or Isaac: far heavier, and Isaac doesn't run on a Mac.
- A 2D grid sim of our own: no camera images, which the LLM needs.

## Consequences

`make sim` runs on the Mac with no robot. The plan file keeps its old name for history. Rendering
needs GL, so CI tests run the sim thread with `render=False`. Kinematic movement means no slip,
inertia or battery sag yet: plan (c) adds them. The plan should be renamed in its title, not its
number.
