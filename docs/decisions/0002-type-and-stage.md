# 0002 — Project type and stage

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0001-foundations.md

## Context

The type and stage set which gates, seed data and runbook sections apply.

## Decision

Type: Service / API + Web app, with hardware. Stage: Prototype. Alex: "1) yes" (2026-12-21).

## Alternatives

Build stage (all gates at fail, ADR for everything): premature while the hardware is still being
mapped. Spike: too little, as this is meant to last.

## Consequences

Gates run in the pre-commit and pre-push hooks and CI from the start. The stage moves to Build in
a new ADR once milestone 1 works on the robot.
