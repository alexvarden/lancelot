# 0003 — uv workspace for Python, Vite + Preact for the UI

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0001-foundations.md

## Context

The robot, the Mac client and the UI share one message contract. The Pi 4 should not build
anything.

## Decision

One repo. A uv workspace with `protocol`, `robot` and `client` packages. The UI in `apps/web`
with Vite + TypeScript + Preact (Alex: "3) a"), built on the Mac and served as static files by
the robot. Python 3.13 to match the Pi's system Python on trixie.

## Alternatives

Separate repos (contract drift). React (larger, nothing gained here). Plain TypeScript with no
components (harder to build a fixtures gallery). ROS 2 (Alex: "4) A", plain Python).

## Consequences

TypeScript types are generated from Pydantic, so one change to `protocol` updates both sides.
TypeScript is pinned to 6 until typescript-eslint supports 7.
