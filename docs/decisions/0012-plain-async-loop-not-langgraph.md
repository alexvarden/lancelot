# 0012 — The agent loop is a plain async loop for now (LangGraph not used)

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0014-langgraph-agent-loop.md

## Context

Plan 0014 names LangGraph, and the earlier session's log says it was decided. In the code,
`langgraph` 1.3.5 is a dependency but nothing imports it. `graph.py` is a plain `async` loop:
observe → perceive → reason → check_goal → act, then sleep for a heartbeat. The loop is linear,
has one LLM call per cycle, and keeps no state across runs.

## Options

1. **Keep the plain loop, remove the `langgraph` dependency** (recommended for now). It's about
   60 lines, fully tested, and easy to read. Bring LangGraph in when we need what it gives:
   branching between sub-behaviours, checkpointing a run to resume it, human-in-the-loop pauses,
   or several agents.
2. **Port the loop onto LangGraph now**: a `StateGraph` with one node per stage and a conditional
   edge on goal met. Matches the plan's name and prepares for later graphs, at the cost of a
   framework for a straight line.

## Decision

Option 1. Alex, 2026-12-21: "drop it". The `langgraph` dependency is removed; the loop stays plain
async Python until a graph is needed.

## Consequences

With option 1 the plan is renamed "agent loop", and the docs stop claiming LangGraph. With option
2 the tests stay as they are (they drive `run_loop`) and the port is a self-contained change.
