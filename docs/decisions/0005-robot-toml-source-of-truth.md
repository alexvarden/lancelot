# 0005 — robot.toml is the source of truth for fitted parts

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0001-foundations.md

## Context

The robot is partly built (no arm) and Adeept's pin map is unreliable. Alex: "we run through a
config and map everything that is plugged in" (2026-12-21).

## Decision

`robot.toml` declares each fitted part with its pins or channel, limits and calibration. Every
part is optional. The server builds only listed parts; `/api/inventory` tells clients what exists;
the UI builds its controls from it. `make scan` (plan 0003) writes the file from a guided hardware
check.

## Alternatives

Hard-coded Adeept defaults with feature flags: assumes parts exist and pins are right.

## Consequences

Adding a part (the arm, an IMU) is a config entry plus a driver, not a code path change. The
real `robot.toml` lives on the robot and is git-ignored; `config/robot.example.toml` is the
template.
