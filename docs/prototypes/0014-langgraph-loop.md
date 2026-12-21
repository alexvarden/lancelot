# Prototype 0014 — LangGraph agent loop

Status: awaiting review
Plan: docs/plans/0014-langgraph-agent-loop.md
Built: 2026-12-21

## What it tests

Whether a local LLM (qwen3.5:35b-a3b via Ollama) can pursue a directive — "go into the other
room" — by choosing behaviour tools in a loop, with the robot's own safety layer underneath, before
any of it is committed to the architecture. The loop is observe → perceive → reason → check_goal →
act: the LLM never emits raw track speeds, only behaviours (`scan`, `approach`, `withdraw`) that
compile to governor-capped commands.

## How to try it

Three modes, in increasing order of realism. All from the repo root with `uv run`.

1. Fully offline — scripted LLM, scripted detections, fake robot. Needs nothing but Python:

   ```console
   $ uv run python scripts/agent/prototype.py --offline --directive "go into the other room"
   --- step 1 ---
   detections:
     - chair at left (conf 0.80)
   tool: approach
   action: approach heading 0.0° @ 0.50 for 2.0s
   ```

2. Against the sim with a scripted LLM — real WebSocket, real sim physics, no Ollama:

   ```console
   $ LANCELOT_CONFIG_PATH=config/robot.dev.toml LANCELOT_HARDWARE=sim LANCELOT_PORT=8001 \
       LANCELOT_SIM_SCENARIO=child_and_adult uv run lancelot-robot   # in one terminal
   $ uv run python scripts/agent/prototype.py --sim --port 8001 --scripted \
       --directive "go into the other room"                          # in another
   ```

3. The real thing — the live LLM reasoning over sim camera frames plus fake-YOLO detections.
   Same as (2) without `--scripted`. Warm the model first (it is 21 GB; `ollama ps` shows whether
   it is loaded). Watch the robot at http://127.0.0.1:8001/sim while it runs. Every call — model,
   tokens, latency, tool call, thinking — appends to `evals/agent/prototype-usage.jsonl`.

## Checked before review

- The gate: 111 tests pass (6 new agent contract tests: gentle-tier speeds never raw, assertive
  clamp, goal override, vision-only met, loop stops, perceive pre-digest), ruff and mypy clean on
  65 files. This predates the sim work — see the handover.
- Offline loop: scan → approach → approach at −30° → goal met in 4 steps; the harness correctly
  overrode the LLM's reason when it claimed `obstacle_cleared` with open space ahead.
- Live LLM runs in two scenarios, watched by Alex in the `/sim` viewer.
- Motion delivery measured exactly: one 2 s behaviour moves the robot 27 cm then stops clean.

## Findings (why the prototype earned its keep)

1. **The deadman feeder was a stub.** `RobotClient._feed_deadman` sent nothing, so every behaviour
   died at the robot's 300 ms deadman — 2.7 cm per step regardless of duration. Fixed: the feeder
   re-sends the active move until the behaviour's duration expires, so the robot keeps executing
   while the LLM thinks. GentleParams retuned for the now-real motion (`approach_speed` 0.5,
   `approach_seconds` 2.0).
2. **The echo-free trap.** Aimed through the doorway, the ultrasonic cone finds nothing in range,
   and after 1 s of silence the governor strips forward motion — the robot stops at x=0.268 and
   stays blocked while it faces open space. Turning escapes immediately. Plan 0007 working as
   designed; the LLM, shown `obstacle: no_reading` in its observation, did not cope — it pushed
   forward blindly.
3. **The LLM hallucinates goal completion.** Twice it declared the room entered after ~20 cm of
   the ~3 m needed. The start pose sees through the doorway, so the frame looks right and nothing
   in the hybrid goal-check contradicts it. The harness needs objective anchors (odometry,
   blocked-state surfacing) before goal judgements mean anything. Open design question for Alex.

## Feedback

None yet — awaiting Alex's review of the findings and the open questions in
`docs/handover-2026-12-21-agent-loop-and-sim.md`.

## Decision

Not yet made. The architecture (LangGraph, behaviour tools, local Ollama) is unproven past this
prototype; the ADRs are owed but should not be written until the harness ergonomics iteration —
can the LLM escape the trap and actually transit the doorway? — has run.
