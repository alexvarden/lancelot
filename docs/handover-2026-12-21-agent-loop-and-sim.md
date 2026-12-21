# Handover — agent loop and simulator (2026-12-21)

State at the end of the session that built plan 0014 (LangGraph agent loop) and most of plan 0015
(simulation world). Read this first if you are picking the work up.

## Where the work is

- Worktree: `/Users/alexvarden/code/lancelot-0013` (a git worktree of the lancelot repo).
- Branch: `plan/0014-langgraph-agent-loop`.
- **Nothing is committed.** Everything since `e9cb1b9` is working-tree changes only: the whole
  `packages/agent/`, `scripts/agent/`, `evals/` trees, the sim HAL, and modifications to
  `packages/client`, `packages/protocol`, `packages/robot`, plus the two plan files. Do not delete
  or reset the worktree.
- The gate was green when the agent loop was built (111 tests, ruff, mypy 65 files, docs check) but
  **the sim work since then has no tests and the gate has not been re-run**. Measured at handover:
  29 ruff errors across the sim/server/client files, 19 mypy errors in `hal/sim.py` +
  `hal/sim_world.py` alone. The docs check passes (the write-up docs are all indexed).

## How to run it

All commands from the worktree root, in the project venv (`uv run …`).

The sim server (MuJoCo world, two rooms and a doorway):

```console
$ LANCELOT_CONFIG_PATH=config/robot.dev.toml LANCELOT_HARDWARE=sim LANCELOT_PORT=8001 \
    LANCELOT_SIM_SCENARIO=child_and_adult uv run lancelot-robot
```

Port 8001, not 8000 — `make dev` owns 8000. Scenarios: `adult_in_room_b`, `child_in_doorway`,
`dog_in_room_a`, `child_and_adult`. Endpoints:

| URL | What it is |
|---|---|
| `http://127.0.0.1:8001/sim` | Live viewer page: overhead god view + robot camera, MJPEG at 10 fps |
| `/api/frame` | Robot camera JPEG |
| `/api/frame/overhead` | Overhead JPEG |
| `/api/frame/stream`, `/api/frame/overhead/stream` | MJPEG streams |
| `/api/sim/detections` | Fake-YOLO JSON (see below) |
| `/api/sim/pose` | Ground-truth `{x, y, yaw_deg}` — sim-only test instrumentation |

The agent loop against the sim:

```console
$ uv run python scripts/agent/prototype.py --sim --port 8001 \
    --directive "go into the other room" --max-steps 8
```

That uses the real Ollama LLM. `--scripted` swaps in a canned LLM (no Ollama needed, still drives
the sim over WS). `--offline` is fully fake (no robot, no Ollama). The model is
`qwen3.5:35b-a3b` via Ollama; it is 21 GB and takes minutes to load — warm it with a throwaway call
before a live run, and check `ollama ps`. Per-call usage (model, tokens, latency, tool calls,
thinking) appends to `evals/agent/prototype-usage.jsonl`; measured latency was 3.0–5.2 s per call.

## What is verified, with numbers

- Sim physics: driving forward from (0, 0) transits the doorway to x=3.0 in room B; driving at the
  divider wall clamps at x=1.675 (nose at the wall); rotation is always free. Verified in-process.
- Ultrasonic: a ±15° cone of rays like a real HC-SR04. Range decreases steadily while approaching
  the doorway (1.5 → 1.28 m live in telemetry).
- Fake-YOLO detections, fresh capture: child `{"cls":"person","est_height_m":1.0,"bearing_deg":15.5,"side":"left","distance_m":0.73,"conf":0.94}`,
  adult `{"est_height_m":1.5,"bearing_deg":-0.3,"side":"centre","distance_m":3.4,"conf":0.73}`.
  Height estimation is what lets the LLM tell child from adult — the same shape plan 0011's real
  size-discriminator will produce. Occlusion verified in five cases (visible over the chair, hidden
  by walls, found only in frame).
- Motion pipeline: one 2 s behaviour delivers 27 cm then a clean stop at the deadline. Before the
  deadman fix it delivered 2.7 cm — every command died at the 300 ms deadman because the client's
  feeder was a stub that sent nothing.
- Live LLM runs happened: qwen3.5:35b-a3b drove the sim robot in `child_and_adult` and
  `adult_in_room_b` while Alex watched at `/sim`.

## The three findings (the point of the prototype)

**1. The deadman feeder was a stub — fixed.** `RobotClient._feed_deadman` sent nothing, so the
robot's 300 ms deadman killed every motion command after 0.3 s regardless of the behaviour's
duration. Fixed: the feeder re-sends the active move at ~200 ms cadence until the behaviour's
`duration_s` expires. This is the correct layering: the robot keeps executing a behaviour while the
LLM thinks; the robot-side obstacle stop remains the reactive safety layer. GentleParams retuned
for the now-working motion: `approach_speed` 0.3→0.5, `approach_seconds` 0.5→2.0.

**2. The echo-free trap — the sim revealed real system behaviour.** Aiming dead centre through the
doorway, all ultrasonic cone rays pass into room B, whose far wall is beyond the 2.5 m sensor
range. After `range_timeout_seconds` (1.0 s) of echo-free silence the governor's `NO_READING`
fail-safe (plan 0007, ADR 0009) strips forward motion. Measured: the robot stops at x=0.268 with
`obstacle: no_reading` and `drive: 0.0` even though the client keeps sending forward — a deadly
embrace while it faces open space. This is plan 0007 working exactly as designed, in an environment
harsher than the design assumed (real rooms echo constantly; the sim's big empty rooms don't).
The escape is real and verified: turning re-acquires echoes within one sweep (range 1.31–1.56 m
readings returned as the cone crossed the walls), the obstacle clears, forward works again.
Whether the LLM can work this out from `obstacle: no_reading` in its observation is untested —
in the live runs it pushed `approach` forward blindly while blocked.

**3. The LLM hallucinates goal completion.** Twice it declared the directive met — "successfully
entered the other room" — having moved ~20 cm of the ~3 m needed (ground truth via `/api/sim/pose`).
From the start pose it can see *through* the doorway into room B, so the camera frame looks
plausibly like "the other room" and the hybrid goal-check has no objective signal to contradict it.
The usage manifest shows competent-looking reasoning built on a false spatial premise. This is the
most important open problem: the harness needs objective anchors. Candidate directions (Alex's
call, not yet made): crude odometry in the observation ("you have moved 0.2 m"), explicit
blocked-state surfacing ("FORWARD BLOCKED: no echo — you must turn"), or withholding goal-met
authority until some objective progress measure exists.

## Open questions for Alex (interview material)

1. Is the echo-free trap a feature (realistic hazard the agent must cope with) or a sim-fidelity
   gap to soften (wider cone side-lobes, 4 m max range)? Recommendation: keep it harsh, fix the
   harness ergonomics first — the trap is exactly what the loop needs to learn to handle.
2. What objective anchors go into the observation (odometry estimate, blocked-state flag)?
3. Should the robot start pose not face the doorway dead-on, so the first frame isn't already
   "through" the door?

## Outstanding work, in rough priority order

1. **Decide on the observation anchors** (question 2), then iterate the harness and re-run the live
   loop — can the LLM escape the trap and actually transit the doorway?
2. **Sim tests + the gate**: nothing in `hal/sim.py`, `hal/sim_world.py`, the new endpoints, or the
   feeder fix is tested. `make ci` has not been run since the sim work began.
3. **`make sim` target** — plan 0015 acceptance requires it; the commands above are manual.
4. **ADRs owed** (per close-out): MuJoCo instead of PyBullet (PyBullet 3.2.7 has no macOS ARM +
   Python 3.13 wheel and the source build fails; MuJoCo 4.2.0 ships wheels — the plan is named
   "pybullet" but the implementation is MuJoCo). Plus the three plan-0014 ADRs: LangGraph,
   behaviour-tools-not-protocol-tools, local Ollama.
5. Plan 0014 items not started: evals with thresholds and CI replay, autonomy toggle in the UI,
   Mac latency benchmark write-up, hybrid Pi spike, event-driven observe node.
6. RGB note: MuJoCo renders RGB, cv2 encodes BGR — frames are channel-swapped without the fix in
   `_jpeg`; if colours ever look wrong (a blue chair), that code is the place.

## Shell pitfalls that bit repeatedly

- `cd` does not survive into backgrounded shell chains (`cmd &`); use absolute paths or the
  workdir mechanism. This caused silent failures twice.
- `timeout` does not exist on macOS.
- The sim server holds state between clients — restart it for a clean robot pose. Position
  persists across connections, which confused one measurement (a "failed" run was measuring from
  where the previous run had left the robot).

## Files most likely to need attention

- `packages/agent/src/lancelot_agent/graph.py` — the observation text the LLM sees; where anchors go.
- `packages/agent/src/lancelot_agent/behaviours.py` — behaviour compiler; GentleParams tuning.
- `packages/client/src/lancelot_client/__init__.py` — the feeder fix lives here.
- `packages/robot/src/lancelot_robot/hal/sim.py` — ultrasonic cone, drive clamp, patrols, detections.
- `packages/robot/src/lancelot_robot/hal/sim_world.py` — scenario definitions and patrol waypoints.
