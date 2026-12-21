# 0014 — Agent loop: perceive, decide, control

Status: done as a prototype (2026-12-21); its evals and objective anchors move to later plans
Created: 2026-12-21
Prototype: required → docs/prototypes/0014-langgraph-loop.md
Branch: plan/0014-langgraph-agent-loop

<!-- Status: draft → approved → in-progress → done (or abandoned). Only Alex sets approved. -->

## Goal

A LangGraph loop on the Mac that watches the robot (telemetry + camera frame), takes a
**directive** — a goal to achieve and self-assess, such as "follow the child", "run away from the
child", "go into the other room" — decides what to do, sends control commands as tool calls, and
decides when the directive is met. The loop is directive-agnostic: build the graph, then test
directives against it. It is the harness that later behaviours (0013: follow Alex, avoid his son,
ignore the dog) plug into.

The harness does as much as possible so the LLM's job is a clean, easy, safe decision — pre-digested
observations, fixed-safe behaviour params, objective goal-checks the harness can verify, and
governor-gated motion. The LLM reasons over what the harness can't compute.

It also **explores a hybrid compute split**: a big model on the Mac for high-level reasoning, a
tiny model on the Pi for reactive low-level control between Mac ticks. Whether the hybrid ships is
decided by the prototype's measurements; the Mac-only loop ships regardless.

## Scope

- In:
  - A **minimal `lancelot_client`**: WebSocket control (send `ClientMessage`, receive `Telemetry`
    / `Event`), lease handling, and an RTSP frame grabber (numpy frame or JPEG bytes). Enough to
    run the loop against `make dev` and the real robot. Plan 0008 later formalises and adds
    examples; this plan owns the client until then.
  - An **agent package** (`packages/agent`, new): the LangGraph loop, an Ollama LLM client
    module, behaviour tools, and the harness that compiles a tool call into protocol messages.
  - **Behaviour tools** (LLM-facing), compiled by the harness to `ClientMessage`s sent through
    the client → robot WS → `SafetyGovernor`. The LLM never emits raw track speeds.
  - **Two tiers**, UI-gated (matches the 0011 autonomy rule):
    - `gentle` (default): the LLM picks *what* (approach a heading, scan, retreat, halt, look);
      speed, duration and step size are fixed by the harness at conservative values.
    - `assertive`: the LLM may set speed/duration, clamped by the governor. Enabled only when a
      UI toggle is on; off by default and on any e-stop.
  - **Directive, not instruction:** the input is a goal to achieve and self-assess ("follow the
    child", "run away from the child", "go into the other room"), not a step-by-step command. The
    loop pursues it and decides when it's met. No specific directive is pinned; the graph is built
    first, then directives are tested against it.
  - **First behaviour: pursue a directive and avoid obstacles.** The loop turns toward open
    space, creeps forward, and stops/turns when the obstacle stop or a near reading appears. YOLO
    detects "person" (COCO class) for follow/avoid directives; distinguishing adult/child/dog is
    0011/0013. Which directives succeed against this loop is a test result, not a design choice.
  - **Perception via YOLO (harness, not LLM):** a `perceive` node runs YOLO nano on each grabbed
    frame on the Mac, producing structured detections (class, bounding box, confidence, rough
    position/distance from box + range). The LLM receives these as text alongside the frame, so
    it reasons over "person at centre 2 m, chair left 0.5 m, open space right" instead of
    re-deriving them from pixels. This is the harness-ergonomics principle applied to perception:
    the harness detects, the LLM decides. The raw frame stays available for what YOLO can't tell
    (room recognition, "is that a doorway").
  - **Event-driven tick**: the graph reacts to telemetry events (obstacle appeared or cleared,
    lease lost, estop set, target lost) and otherwise holds the last command. A heartbeat
    re-evaluates at a slow idle rate so a stuck state is noticed.
  - **Prompt + context input (CLI, for the prototype):** the runner reads an instruction from the
    command line and optional context files (a map image or JSON, prior observations). The
    `reason` node receives telemetry + frame + instruction + context. The instruction can change
    at runtime (re-prompt); the loop treats the latest as its goal. Map format is explored in the
    prototype (an image fed as a second `images` entry, or structured text).
  - **Hybrid exploration (spike, may not ship in 0014):** measure whether a tiny model on the Pi
    can run reactive low-level control between the Mac's high-level ticks, so the loop is more
    responsive than the big model's tick rate alone. Candidates (decided in the spike): a small
    text-only model reacting to telemetry numbers (range, line), since a vision model small
    enough for 4 GB is rare. The robot-side obstacle stop stays the safety net either way. If the
    spike shows it works, a follow-up plan builds it; if not, 0014 ships Mac-only.
  - **Evals** with a release gate, per `dev-llm`: replay in CI (recorded responses, free), live
    on demand (local GPU, Alex's go-ahead first).
- Out:
  - People detection, identity tracking, place memory — plan 0011 spikes these, 0012/0013 build
    on the results. The loop is built so a "perception" node can add detector output later.
  - The shipped loop runs on the Mac. The big Qwen models (18–21 GB) don't fit the Pi 4's 4 GB,
    so the high-level reasoner is on the Mac. A **hybrid** (tiny Pi model for reactive low-level
    between Mac ticks) is explored as a spike; if it works, a follow-up plan builds it. The Pi is
    otherwise out of scope for the shipped 0014.
  - Autonomy without the UI toggle. No behaviour runs unless Alex has switched it on.

## Boundaries

- Owns:
  - `packages/client/src/lancelot_client/` (until 0008)
  - `packages/agent/` (new: `src/lancelot_agent/`)
  - `scripts/agent/` (runners and eval entry points)
  - `evals/agent/` (recordings and baselines)
  - `docs/prototypes/0014-langgraph-loop.md`
- New deps (added via `uv add`):
  - `ultralytics` (YOLO nano) and `opencv-python` (frame grab/resize) in `packages/agent`.
- Interfaces:
  - Adds no `packages/protocol` messages. Behaviours compile to existing `ClientMessage`s
    (`move`, `drive`, `joint`, `acquire`, `release`, `estop`, `clear_estop`). If a behaviour
    needs a new protocol message, that is a separate plan.
  - Adds a `packages/agent` tool schema (Pydantic) for the LLM-facing behaviour calls. This is an
    agent-layer contract, not a robot-layer one, so it does not live in `protocol`.
  - The UI toggle for the autonomy tier is a new control-screen element; the API/WS surface for
    it is an integrator request to plan 0005 (UI) — see below.
- Depends on:
  - Plan 0007 (sensors and obstacle stop) — merged. The loop reads `range` and `obstacle` from
    telemetry and relies on the robot-side obstacle stop as the backstop.
  - Plan 0008 (Python client) — **not filed**. This plan delivers the minimal client the loop
    needs and hands ownership to 0008 when it is filed. Recorded as a dependency in the Log.
  - The hybrid spike depends on the Pi being provisioned (plan 0003, done) and a tiny-model
    runtime on the Pi (Ollama ARM build, or onnxruntime). It overlaps plan 0011's "can the Pi do
    it" question but does not duplicate it: 0011 measures detection/sensor capability; 0014's
    spike measures reactive control with a tiny model. Frame-source work reuses 0011 Q8.
  - YOLO perception reuses plan 0011 Q4's model choice (YOLO nano, COCO classes) but runs on the
    Mac, where the loop lives. 0011 Q4 benchmarks the same model on the Pi; its results decide
    whether detection can also run there for the hybrid spike. No hard dependency: the Mac YOLO
    works without 0011, but 0011's numbers inform whether to duplicate detection on the Pi.
- Integrator requests:
  - `packages/protocol`: none (no new messages).
  - `apps/web` (plan 0005): an autonomy toggle on the control screen — off by default, with
    `gentle` / `assertive` and a STOP. The toggle's state is surfaced to the loop (how: the loop
    takes the lease, so the UI showing "autonomy active" is a display of the lease + a flag;
    the exact signalling is settled in the prototype).
  - `deploy/` + the Pi (for the hybrid spike only): a way to install and run a tiny model on the
    robot, and a small endpoint or WS path for the Mac to hand it a low-level goal. Not needed
    for the shipped Mac-only loop.

## Approach

### Harness / agent split (per `dev-llm`)

- **Harness (deterministic code):** the LangGraph orchestration, the frame grabber, the
  behaviour compilers, the LLM client wrapper, schema validation, retries, usage recording. No
  LLM here.
- **Agent (the LLM):** one call per decision, at a decision point. It receives a structured
  observation (telemetry + optional frame + goal) and returns one tool call. Output is validated
  against a Pydantic schema before it touches state; invalid output is rejected and recorded,
  not repaired.
- **One LLM client module** (`packages/agent/src/lancelot_agent/llm.py`): provider behind an
  interface, structured output via Ollama's `tools`, retries, and per-call usage (model, tokens,
  latency) recorded to a manifest. Graph nodes receive the client; they never import the Ollama
  SDK directly.

### Harness ergonomics: make the LLM's job easy

Alex: "bake as much as possible into the harness to make things as easy as possible for the LLM."
The harness pre-digests the world so the LLM receives a clean, minimal decision:

- **Observation, pre-digested:** telemetry is reduced to the relevant numbers (range, obstacle
  state, joint angles, lease, estop), not the full 10 Hz firehose. The frame is downscaled and
  oriented. **YOLO detections** (class, box, confidence, rough position) are attached as
  structured text, so the LLM sees "person at centre ~2 m, chair left 0.5 m" not just pixels. The
  directive and any context (map, prior observations) are attached. The LLM sees "what changed
  since last tick", not a wall of state.
- **Behaviours, not raw motion:** the LLM picks from a small set of behaviours with fixed-safe
  params in `gentle`. It never touches speeds or durations, so it can't ask for something unsafe.
- **Goal-check, split:** the harness checks objective signals it can verify (obstacle cleared,
  distance reached, lease/estop state) and overrides a false "met" where it can. The LLM judges
  what only vision can tell (am I in another room? did I lose the target?), and must give a
  verbatim reason the harness records. Per `dev-llm`, the LLM never asserts a fact the harness
  can check.
- **Safety, on the robot:** every motion goes through the governor regardless. The harness
  doesn't need to enforce limits; it relies on the robot, and keeps its own calls conservative.

The prototype shows the pre-digested observation alongside the raw, so Alex can see how easy the
LLM's job is and where to pre-digest more.

### Perception: YOLO pre-processing (harness, not LLM)

The harness detects; the LLM decides. A `perceive` node runs YOLO nano (ultralytics) on each
grabbed frame on the Mac, producing structured detections: class, bounding box, confidence, and
a rough position/distance estimate (from the box's foot point, the camera's field of view, and
the ultrasonic range when the target is ahead). The LLM receives these as text alongside the
downscaled frame.

- **What YOLO gives the LLM:** "person at centre ~2 m, chair left 0.5 m, no detections right" —
  enough for follow/avoid/scan directives without the LLM re-deriving objects from pixels.
- **What YOLO can't give:** "am I in another room?", "is that a doorway?", "did I lose the
  target behind the sofa?" Those stay the LLM's judgement from the raw frame, with a verbatim
  reason recorded.
- **Why the Mac, not the Pi:** the loop runs on the Mac and grabs RTSP frames there. YOLO nano
  on Apple Silicon is fast (30–100+ fps), so detection adds negligible latency to the tick. Plan
  0011 Q4 benchmarks the same model on the Pi; its results decide whether detection can also run
  there for the hybrid spike.
- **Adult vs child vs dog:** YOLO's COCO classes include `person` and `dog` but not `child`.
  Distinguishing adult from child by size is 0011 Q5 / plan 0013. For 0014, "person" is enough:
  "follow the person" and "avoid the person" work; "follow the child specifically" arrives with
  0013's size-based classifier.
- **Model choice:** YOLO11n (or YOLOv8n), the nano class 0011 already plans to use. Ships with a
  pinned weight file; a fake detector produces scripted detections for tests and the prototype
  against `make dev` (no real camera needed).

### Why LangGraph

Alex asked for LangGraph. It gives a named-node state machine with checkpointing and streaming,
which suits an event-driven control loop: `perceive → reason → act → observe`, with `observe`
blocking on telemetry events. A plain `asyncio` loop would work, but the named graph makes the
state machine inspectable and the nodes unit-testable. (ADR task.)

### Why local Ollama, not a cloud model

`design.md` decision 2: "I want to experiment with what can be done locally vs what needs mac."
Both installed Qwen models (`qwen3.8:27b-nvfp4`, `qwen3.5:35b-a3b`) support `vision` and `tools`
and were verified on 2026-12-21: both correctly described a test image. The 35B is a MoE (3B
active), so it is faster per token despite the larger footprint. The loop is provider-agnostic
behind the client; a cloud model is a config change, not a rewrite. (ADR task.)

### Behaviour tools, not protocol-message tools

Alex chose higher-level behaviour tools. The LLM picks a behaviour (`approach`, `scan`,
`retreat`, `halt`, `look`); the harness compiles it into a bounded sequence of `move` / `drive` /
`joint` messages that go through the client → WS → `SafetyGovernor`. The LLM never sees or sets
raw track speeds in `gentle` mode. This keeps safety on the robot (architecture rule 1) and
matches `dev-llm`'s "scripts for the routine path, LLM at the decision points." (ADR task.)

**The governor is the reactive layer, so the high-level tick can be slow.** A big local model
takes 1–5 s per call; that is too slow to react to a new obstacle, but it does not have to — the
robot-side obstacle stop (plan 0007) reacts every control tick. So the LLM's job is competence
(choose a good heading), not safety (the governor already does that). This is why high-level
behaviour tools are viable despite the latency, and it is the question the hybrid spike probes:
does a tiny Pi model between Mac ticks add enough competence to be worth the complexity?

### Two tiers, UI-gated

- `gentle` (default): each behaviour's speed, duration and step size are fixed by the harness,
  clamped by `robot.toml`. The LLM picks *what*, not *how*.
- `assertive`: the LLM may set speed/duration args, clamped by the governor. Enabled only by a
  UI toggle; off on any e-stop or lease loss. This matches the 0011 log: "autonomy only while
  Alex has switched it on", "a lower speed cap", "STOP always available".

### Event-driven tick

The graph does not poll on a fixed timer. `observe` blocks on the telemetry stream and wakes on:
obstacle appeared or cleared, lease lost, estop set, target lost, or a slow heartbeat (re-evaluate
a stuck state). On wake → `perceive` (grab frame, run YOLO, pre-digest telemetry + detections) →
`reason` (one LLM call: pick a behaviour **and** judge if the directive is met) → `check_goal`
(harness validates the LLM's "met" against objective signals; overrides false positives where it
can) → `act` (if met: hold/stop and surface success; else compile + send tool call) → `observe`.
Lower LLM cost than a fixed tick; more complex state machine than a poll, accepted.

### Frame to the LLM

Grab a frame from the RTSP stream (mediamtx), encode as base64 PNG, send in the Ollama chat
`images` field. Verified working on both models. The frame is downscaled (e.g. 320px) before
encoding to keep token cost and latency down. Frames of people stay on the Mac / robot, never
committed; the evals use synthetic or test-pattern frames.

### Prompt + context input

The `reason` node takes four things: the latest telemetry, a camera frame, the current
instruction (natural language, from the CLI for the prototype), and optional context documents.
A context document is either another image (a map, a reference photo) sent via `images`, or
structured text (a list of named places, prior observations) put into the message content. The
prototype tries both and records which the model uses well. The instruction is the goal; the loop
re-reads it each wake so a re-prompt changes the goal without a restart.

### Hybrid two-tier compute (explored, not committed)

Two tiers of compute, explored in the prototype:
- **Mac, high-level:** the big Qwen model reasons over frame + instruction + context and picks a
  behaviour. Slow per call, but the governor keeps the robot safe between calls.
- **Pi, low-level (spike):** a tiny model (text-only, reacting to telemetry) holds the last
  high-level goal tick-by-tick and reacts faster than the Mac's call rate. It escalates back to
  the Mac (via a flag in telemetry or a message) when it can't decide.

The spike measures: does a tiny model fit and run on the Pi 4 (4 GB) alongside the robot and
video services, and does it improve obstacle-avoidance reactivity over Mac-only? The result is a
verdict (works / works with limits / not worth it) in the prototype record. The shipped 0014 is
Mac-only; the hybrid becomes a follow-up plan if the verdict is positive. (ADR task if the
hybrid is pursued.)

## Tasks

- [x] Prototype first (`docs/prototypes/0014-langgraph-loop.md`): a script that runs the graph
      against `make dev` (fake hardware + test pattern), takes a CLI directive, prints each
      perceive/reason/check_goal/act step with the pre-digested observation shown alongside raw,
      and shows the loop pursuing the directive and stopping on a scripted obstacle. Alex sees
      it before the build.
- [ ] Directive + context loader (CLI): read a directive and optional context files (map image
      or JSON); feed them to the `reason` node. Try image-map vs text-map; record which works.
- [ ] Mac latency benchmark: both Qwen models, vision + tools, per-call latency at 320px. Sets
      the high-level tick ceiling and feeds the hybrid decision.
- [x] ADR 0012: LangGraph or a plain loop (proposed; LangGraph is a dependency but unused).
- [x] ADR 0013: Behaviour tools vs protocol-message tools (proposed). ADR 0014: local Ollama.
- [ ] ADR 0013: Local Ollama as the default provider (vs cloud), provider-agnostic client.
- [x] Minimal `lancelot_client`: WS control (send/receive, lease, deadman feeder), RTSP frame
      grabber. Typed against `lancelot_protocol`. Fakes for tests.
- [x] `packages/agent` scaffold: `llm.py` (one client, Ollama behind an interface, structured
      output, usage manifest), `tools.py` (behaviour tool schema, Pydantic), `behaviours.py`
      (compilers: behaviour → `ClientMessage` sequence), `perceive.py` (YOLO detection +
      pre-digest telemetry + frame into a minimal observation), `graph.py` (LangGraph nodes +
      edges). A fake detector for tests and the prototype against `make dev`.
- [x] `gentle` tier behaviour params fixed in harness; `assertive` tier args + UI-gate check.
- [x] `check_goal` node: harness validates the LLM's "met" against objective signals (obstacle,
      distance, lease, estop); overrides false positives where it can; records the LLM's
      verbatim reason where only vision can judge.
- [ ] Event-driven `observe` node: wake on obstacle/lease/estop/target-lost + heartbeat.
- [x] YOLO nano perception: `perceive.py` runs ultralytics on grabbed frames, outputs structured
      detections (class, box, confidence, rough position/distance). Fake detector for tests.
      Pinned weight file; runs on the Mac.
- [x] Pursue-a-directive / avoid-obstacles loop, using `range` + `obstacle` telemetry, YOLO
      detections, and the camera frame; directives tested against it after.
- [ ] Evals (`evals/agent/`): recorded telemetry+frame+directive scenarios → does the loop avoid
      obstacles and recognise a met directive? Pass threshold + `baselines.json`. Replay in CI;
      live run with Alex's go-ahead.
- [ ] Autonomy toggle on the control screen (integrator request to 0005).
- [x] Update `RUNNING.md`: how to run the loop against `make dev`; example output.
- [ ] Update `docs/design.md`: agent loop section, cross-link to 0013.
- [ ] Hybrid spike (Pi): pick a tiny text-only model, run it on the robot reacting to telemetry,
      measure reactivity vs Mac-only, record a verdict. Does not block the Mac-only ship.

## Acceptance criteria

- [ ] Prototype reviewed by Alex: the graph runs against `make dev`, takes a CLI directive,
      perceives (YOLO detections + telemetry), decides, checks the goal, acts, and the log shows
      it stopping at a scripted obstacle. The pre-digested observation is shown alongside raw.
- [ ] A re-prompt (new directive) changes the goal without a restart (test).
- [ ] `make dev` + the agent runner: the loop pursues a directive and stops on an obstacle, with
      the robot-side obstacle stop never bypassed (every command went through the WS → governor
      path; a test asserts no direct hardware calls).
- [x] The LLM never emits raw track speeds in `gentle` mode (a contract test).
- [ ] `assertive` tier is off by default, off on e-stop, off on lease loss (tests).
- [x] `check_goal` overrides a false "met" where the harness can verify objectively (a test:
      LLM says met, harness says obstacle still ahead → not met).
- [x] YOLO detections reach the LLM as structured text (a test: `perceive` output contains class,
      box, confidence for each detection); a fake detector drives tests with no camera.
- [ ] Mac latency benchmark recorded (per-call, per-model, at 320px; YOLO + LLM combined).
- [ ] Hybrid spike has a verdict in the prototype record (works / works with limits / not worth
      it), with numbers; the Mac-only loop ships regardless of the verdict.
- [ ] Eval passes its threshold; replay runs in CI with no network; baseline recorded.
- [ ] Per-call usage (model, tokens, latency) recorded to a manifest; a run replays from it.
- [ ] `make ci` green.

## Evals affected

New: `evals/agent/` (drive-to-goal / avoid obstacles). Replay in CI (recorded LLM responses);
live run on demand (local GPU, Alex's go-ahead). No existing evals changed.

## Docs to update

- `docs/design.md` — agent loop section, link to 0013 (behaviours) as future modules.
- `RUNNING.md` — how to run the loop, example output, step-in point.
- `docs/prototypes/0014-langgraph-loop.md` — the prototype record.
- `docs/decisions/0011..0013` — the three ADRs above.
- `docs/plans/README.md` — this row.

## Log

- 2026-12-21: Verified both installed Ollama models support vision + tools. `ollama show`
  reports `vision` and `tools` for `qwen3.8:27b-nvfp4` and `qwen3.5:35b-a3b`; a real base64 PNG
  sent to `/api/chat` with `images` was decoded and answered correctly ("Red") by both. The
  earlier HTTP 400 was a malformed test PNG (bad checksum), not a capability gap.
- 2026-12-21: Interview with Alex. Decisions:
  1. Loop runs on the **Mac**, via `lancelot_client`, talks WS, frames from RTSP.
  2. Frames to the LLM via **base64 PNG in the Ollama `images` field** (verified).
  3. First behaviour: **drive-to-goal / avoid obstacles** (no people detection).
  4. Tools: **higher-level behaviours** (approach/scan/retreat/halt/look), compiled by the
     harness to protocol messages. The LLM never emits raw track speeds.
  5. Two tiers, **UI-gated**: `gentle` (default, fixed params) and `assertive` (LLM sets
     speed/duration, clamped, UI toggle). Matches the 0011 autonomy rule.
  6. Tick: **event-driven** (wake on obstacle/lease/estop/target-lost + heartbeat), not a fixed
     poll.
- 2026-12-21: Dependency on plan 0008 (Python client) — not filed. This plan delivers the
  minimal client the loop needs and hands ownership to 0008 when filed.
- 2026-12-21: Pushed back once on the behaviour-tools choice (safety bypass risk); Alex's call
  stands, with the boundary that the harness compiles behaviours to governor-gated protocol
  messages. Recorded as ADR 0013 (it had been claimed as ADR 0012, which was never written).
- 2026-12-21: Second interview with Alex. Additions:
  7. **Prompt + context input**: the loop takes a natural-language instruction (CLI for the
     prototype) and optional context files (a map, prior observations). A re-prompt changes the
     goal without a restart. Map format (image vs text) explored in the prototype.
  8. **Explore the abstraction level**: Alex wants high-level controls but wants to explore what
     level the compute can support. Choice: **hybrid** — a tiny model on the Pi for reactive
     low-level, the big Qwen on the Mac for high-level. Explored as a spike; the Mac-only loop
     ships regardless. Overlaps 0011's "can the Pi do it" but does not duplicate it (0011 =
     detection/sensors, 0014 = reactive control). Key framing: the robot-side obstacle stop is
     the reactive safety layer, so the high-level tick can be slow — the hybrid question is
     about competence, not safety.
- 2026-12-21: Third interview with Alex. Refinements:
  9. **The prompt is a directive, not an instruction**: a goal to achieve and self-assess
     ("follow the child", "run away from the child", "go into the other room"), not a
     step-by-step command. The loop decides whether it has met the directive. Reframed the plan
     from "first behaviour: X" to "directive-agnostic graph; test directives against it after."
  10. **Goal-check is hybrid**: the harness validates the LLM's "met" against objective signals
      it can verify (obstacle, distance, lease, estop) and overrides false positives; the LLM
      judges what only vision can tell (am I in another room?), with a verbatim reason recorded.
      Per dev-llm, the LLM never asserts a fact the harness can check.
  11. **Build the graph first**: Alex: "let's just build the graph and then test it after."
      No specific directive is pinned; the graph is the deliverable, directives are the test
      cases.
  12. **Harness ergonomics**: Alex: "it would be good to see what we can bake into the harness to
      make things as easy as possible for the LLM." The harness pre-digests observations, fixes
      safe params, splits the goal-check, and relies on the governor — so the LLM's job is a
      clean, minimal decision. The prototype shows pre-digested alongside raw so Alex can see
      where to pre-digest more.
- 2026-12-21: Alex asked about YOLO pre-processing. Added a `perceive` node that runs YOLO nano
  on the Mac, producing structured detections (class, box, confidence, rough position/distance)
  the LLM reasons over as text, alongside the raw frame for what YOLO can't tell (room
  recognition). This applies the harness-ergonomics principle to perception: the harness detects,
  the LLM decides. YOLO gives `person` and `dog` (COCO); distinguishing adult from child is 0011
  Q5 / plan 0013. Runs on the Mac where the loop lives; 0011 Q4 benchmarks the same model on the
  Pi. New deps: ultralytics + opencv-python in `packages/agent`. A fake detector drives tests and
  the prototype against `make dev` with no real camera.
- 2026-12-21: Built and run end to end. Gate green at the agent-loop boundary: 111 tests, ruff,
  mypy (65 files). Live runs: qwen3.5:35b-a3b drove the sim robot (plan 0015) while Alex watched
  at `/sim`; per-call latency 3.0–5.2 s, usage manifest in `evals/agent/prototype-usage.jsonl`
  includes thinking traces. Three findings in prototype record `docs/prototypes/0014-langgraph-loop.md`:
  the deadman feeder stub (fixed — motion is now real), the echo-free trap (plan 0007's fail-safe
  working as designed; the LLM does not cope), and goal-completion hallucination (open design
  question for Alex: the harness needs objective anchors). Honest gaps: the observe node is
  heartbeat-only despite the event-driven docstring; YOLO has never run on real frames; evals,
  autonomy toggle, latency benchmark, hybrid spike, ADRs 0011–0013 all not started. The sim work
  since the green gate is untested — `make ci` unrun. Handover:
  `docs/handover-2026-12-21-agent-loop-and-sim.md`.
- 2026-12-21: Taken over and verified (`docs/reviews/2026-12-21-verification-0014-0015.md`). Alex: "1) approved the fix" — in order: isolate the sim from the robot package, fix agent safety, gate green without ignores, ADRs and `make sim`. Scope expansion, in order, as new plans after the fix: "C b a" = realistic sim, scored scenario evals, family directives in the sim.
- 2026-12-21: Alex: "1) approved 2) a 3) b 4) drop it 5) approved". Point 5 approves plans 0014 and 0015 as they now stand, with the scope changes listed in the verification review.
- Point 4, "drop it": LangGraph removed; the loop stays a plain async loop (ADR 0012, accepted).
- 2026-12-21: Closed as a prototype. Not done, and moved on: scored evals with CI replay, the UI autonomy toggle, the latency write-up, the Pi spike, waking on telemetry events, objective anchors (odometry, a blocked flag) before "goal met". Alex: next is testing on the real robot.
