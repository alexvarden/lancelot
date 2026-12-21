# 0014 — The agent's LLM runs locally in Ollama

Status: proposed
Date: 2026-12-21
Plan: docs/plans/0014-langgraph-agent-loop.md

## Context

The agent loop makes one LLM call per decision, with a camera frame. It runs on the Mac (M5)
beside the robot. Family images must stay at home, and test runs shouldn't cost money per step.

## Decision

Ollama on the Mac, model `qwen3.5:35b-a3b` (21 GB, tool calls and images). One client module
(`llm.py`) talks to `/api/chat`; graph code never imports a provider. Every call's model, tokens
and latency append to `evals/agent/prototype-usage.jsonl`.

## Alternatives

- A hosted API (Claude, GPT): better decisions, but frames leave the house and each step costs.
  Worth trying behind the same `LLMClient` interface for evals.
- A small model on the Pi: too slow for images on a Pi 4 with 4 GB.

## Consequences

Measured from the 17 recorded calls: 2.2–6.2 s per decision, median 3.7 s. The model takes minutes
to load cold, so runs need a warm-up call. Decision quality is the open problem (handover finding
3), and the evals in plan (b) will measure it.
