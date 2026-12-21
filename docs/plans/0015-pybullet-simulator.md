# 0015 — Simulation environment for agent testing (MuJoCo; planned as PyBullet)

Status: done (2026-12-21; extended and then stopped by plan 0016)
Created: 2026-12-21
Prototype: none (the simulator IS the prototype for the agent's test world)
Branch: plan/0014-langgraph-agent-loop (built alongside the agent loop)

## Goal

A PyBullet-backed simulation that serves the same WS + camera interface as the real robot, so the
agent loop (0014) can drive in a 3D world with two rooms and a doorway — testing "drive toward open
space", "avoid obstacles", and "go to the other room" with no robot, no camera, no mediamtx.

## Scope

- In:
  - `packages/robot/src/lancelot_robot/hal/sim.py`: a PyBullet-backed `Hardware` implementation.
    Skid-steer tank robot, ultrasonic ray-cast, camera frame render. Implements the same
    `Hardware` interface as `hal/fake.py`.
  - Two-room world: two rooms, a doorway, a few obstacles (box, chair-like). Loaded from a
    simple scene description (JSON or Python).
  - `GET /api/frame` on the robot server: returns the current camera frame as JPEG. The agent
    client grabs from HTTP when in simulation (no RTSP/mediamtx needed).
  - `LANCELOT_HARDWARE=sim` mode for the robot server: uses the sim HAL instead of fake.
  - Agent client `frame()` supports HTTP frame source in addition to RTSP.
  - `make sim`: runs the robot server with the sim HAL + the agent runner against it.
- Out:
  - Photorealistic rendering (PyBullet's renderer is basic OpenGL; good enough for YOLO
    person/chair/box detection, not for room aesthetics). Blender for eval fixtures is a later
    option.
  - The real robot. The sim runs entirely on the Mac.
  - A full house. Two rooms and a doorway for now.

## Boundaries

- Owns:
  - `packages/robot/src/lancelot_robot/hal/sim.py`
  - `packages/robot/src/lancelot_robot/hal/sim_world.py` (scene description + loader)
  - `packages/robot/src/lancelot_robot/server/` changes (the `/api/frame` endpoint)
  - `packages/client/src/lancelot_client/__init__.py` (HTTP frame source)
  - `scripts/sim.py` or `make sim` runner
- Interfaces:
  - No `packages/protocol` changes. The sim serves the same WS telemetry.
  - New: `GET /api/frame` → JPEG. This is a server-route addition, not a protocol change.
- Depends on:
  - Plan 0014 (agent loop) — this is its test harness.
  - `pybullet` added as a dependency (Mac-only; not installed on the Pi).

## Approach

### Another HAL, not a separate server

The sim is a `Hardware` implementation (`hal/sim.py`) that PyBullet backs, behind the same FastAPI
server. The server, governor, WS protocol, and telemetry are unchanged. `LANCELOT_HARDWARE=sim`
selects it. The agent connects the same way it connects to `make dev` — it doesn't know it's in a
simulation. This is the same pattern as `hal/fake.py`, with physics.

### Camera frames over HTTP

PyBullet renders frames in-process. The server serves them at `GET /api/frame` as JPEG. The agent
client's `frame()` method gains an HTTP source (configurable). No mediamtx, no RTSP, no ffmpeg.

### Two-room world

A simple scene file (Python dict or JSON) describes: room dimensions, wall positions, a doorway,
obstacle positions and shapes, the robot's start pose. PyBullet loads it as collision shapes. The
camera renders from the robot's position and heading. The world is deterministic for evals.

## Tasks

- [ ] Add `pybullet` to `packages/robot` dev dependencies (Mac-only).
- [x] `hal/sim.py`: PyBullet-backed `Hardware`
      camera (`getCameraImage`).
- [x] `hal/sim_world.py`: two-room scene (rooms, doorway, obstacles, robot start pose).
- [x] `GET /api/frame` endpoint on the server.
- [x] `LANCELOT_HARDWARE=sim` mode in `__main__.py`.
- [x] Agent client `frame()` HTTP source.
- [ ] `make sim` target: robot server (sim HAL) + agent runner.
- [x] Run the agent loop against the sim: "drive toward open space", "avoid obstacles",
      "go to the other room".
- [ ] Tests: sim HAL produces telemetry, frame endpoint returns JPEG, robot stops at a wall.

## Acceptance criteria

- [ ] `make sim` runs the robot server with PyBullet and serves WS telemetry + camera frames.
- [x] The agent loop (0014) drives the sim robot toward open space and stops at a wall.
- [x] The ultrasonic range in telemetry reflects the sim distance to the nearest obstacle.
- [x] `GET /api/frame` returns a JPEG rendered from the robot's camera.
- [ ] YOLO detects objects in the sim frame (box, chair-class object).
- [ ] The sim is deterministic: same scene + same commands → same telemetry (testable).

## Evals affected

The sim becomes the test harness for agent evals (0014). Scenarios are sim world states + directives.

## Docs to update

- `RUNNING.md` — `make sim` command, example output.
- `docs/design.md` — simulation environment note.

## Log

- 2026-12-21: Alex asked about building a world model to test in, suggested Blender. Interviewed:
  chose PyBullet (3D, real-time, lightweight) over Blender (photorealistic but slow to render) and
  a 2D top-down sim. Two rooms with a doorway as the first world. Blender kept as a later option
  for generating photorealistic eval fixtures.
- 2026-12-21: Built, as MuJoCo not PyBullet (no working PyBullet wheel on macOS ARM + Python 3.13;
  ADR owed). The world grew past the plan: walls are real-room height (2.4 m), the camera sits at
  15 cm, and the scenarios have scripted people at Alex's sizes (adult 1.5 m, child 1.0 m) plus a
  dog, patrolling as mocap bodies. Four scenarios, picked by `LANCELOT_SIM_SCENARIO`. Beyond the
  planned scope: `/api/frame/overhead` + MJPEG streams + the `/sim` live viewer page, ground-truth
  detections at `/api/sim/detections` (fake YOLO, replacing the "real YOLO on sim frames"
  acceptance criterion — cheaper and exactly the shape plan 0011's size-discriminator will
  produce), and ground-truth pose at `/api/sim/pose` for test instrumentation. Verified: doorway
  transit to x=3.0, wall clamp at x=1.675, occlusion in five cases, detections discriminating
  child from adult by height. Not done: `make sim` target, tests, gate run. The sim's first live
  runs surfaced two findings now recorded in prototype 0014 (the deadman feeder stub — fixed;
  goal-completion hallucination — open) plus the echo-free trap behaviour. See
  `docs/handover-2026-12-21-agent-loop-and-sim.md`.
- 2026-12-21: Taken over and verified (`docs/reviews/2026-12-21-verification-0014-0015.md`). Alex: "1) approved the fix" — in order: isolate the sim from the robot package, fix agent safety, gate green without ignores, ADRs and `make sim`. Scope expansion, in order, as new plans after the fix: "C b a" = realistic sim, scored scenario evals, family directives in the sim.
- 2026-12-21: Alex: "1) approved 2) a 3) b 4) drop it 5) approved". Point 5 approves plans 0014 and 0015 as they now stand, with the scope changes listed in the verification review.
