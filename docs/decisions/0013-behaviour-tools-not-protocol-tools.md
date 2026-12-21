# 0013 — The LLM picks behaviours; the harness turns them into motion

Status: proposed
Date: 2026-12-21
Plan: docs/plans/0014-langgraph-agent-loop.md

## Context

The LLM could be given the robot protocol directly (`move{forward, turn}`, `joint`), or a smaller
set of behaviours. The robot has no rear sensor, and an LLM will ask for things that are unsafe
or impossible. The handover recorded it reversing blind and declaring goals it hadn't reached.

## Decision

The LLM sees five tools: `approach` (a heading, forwards only), `retreat` (turn away on the spot),
`scan`, `halt` and `goal_met`. Their schema is generated from the Pydantic models that validate the
replies, so the two can't drift. The harness compiles each one into a bounded `move` with a
duration, and the robot's governor still applies its own caps, deadman and obstacle stop.

Rules the harness keeps, whatever the LLM asks, each with a test:
- Nothing reverses. `approach` speed is 0..1 at the contract and clamped to ≥ 0 again in the
  compiler; `retreat` never moves forwards or backwards.
- In `gentle` (the default) the harness fixes speed and duration. In `assertive` the LLM sets them
  within a cap (0.6), in both directions.
- Any invalid reply (prose, an unknown tool, bad JSON, an out-of-range value) becomes a `Halt`.
- A stop from anywhere, or clearing one, drops the motion the client was still feeding.

## Alternatives

- Raw protocol tools: the LLM would own speeds and timing, with nothing to stop it reversing.
- Waypoints in metres: needs localisation we don't have (no IMU, no markers).

## Consequences

`look` (aim the camera) exists but isn't offered until its joint names come from the robot's
config. Behaviour durations currently overlap the loop's 1 s heartbeat: with a fast LLM a 2 s
behaviour is cut short by the next decision. Plan (b) should settle that.
