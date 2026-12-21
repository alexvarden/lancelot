# lancelot-agent

Agent loop for Lancelot (plan 0014). Perceives the robot (telemetry + camera frame
through a detector), takes a directive, decides a behaviour, checks the goal, and sends control
commands as tool calls through `lancelot-client` — which goes through the robot's
`SafetyGovernor`, never to hardware directly.

See `docs/plans/0014-langgraph-agent-loop.md`.

## Layout

- `llm.py` — one LLM client module (Ollama behind an interface), structured output, usage manifest.
- `tools.py` — behaviour tool schema (Pydantic), the LLM-facing contract.
- `behaviours.py` — compilers: a behaviour tool call → a bounded `ClientMessage` sequence.
- `perceive.py` — telemetry + detections pre-digested into a short observation; the fake and
  sim detectors.
- `yolo.py` — the real detector (ultralytics). Its own module because it loads torch; only the
  real-camera path imports it.
- `graph.py` — the loop: observe → perceive → reason → check_goal → act, once per heartbeat. A
  plain async loop; LangGraph was dropped until a graph is needed (ADR 0012).
- `fakes.py` — fake detector and fake robot client, for tests and the prototype.
