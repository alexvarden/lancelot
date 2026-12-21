# Prototype 0002 — History page

Status: approved
Plan: docs/plans/0009-telemetry-history.md
Built: 2026-12-21

## What it tests

Whether stacked, synced graphs read well for a drive: one chart per channel group (track speeds,
joints, CPU temperature, power flags, link round trip, video), a shared cursor that reads every
value, event markers across all charts, and an event list. Also the session list, the 1/5/10 minute
window, and both themes.

## How to try it

http://lancelot.local:8000/#/mock/history (desktop browser), or `make dev` then
http://127.0.0.1:5173/#/mock/history. Hover any chart to read every chart at that moment. Change
the window; switch theme with "Auto".

Data: a seeded, synthetic two-minute drive (straight, spin, curve, a stop at 12:01:00, reversing,
two power dips during spins). The batteries are charging, so no real drive could be recorded. It
will be swapped for a real one.

## Checked before review

1280 and 1920 px dark and light, 768 px: 6 charts, nothing past the right edge, no console errors.
Fixed along the way:

- fps and kbit/s shared one axis, which flattened fps to 0: now one axis per unit
- the time labels were American: now 24-hour British time
- the event markers had no key: now an event list
- clipped axis labels

## Feedback

Alex (2026-12-21): asked for power draw; no sensor and Alex won't add one ("im not buying that"), so no battery graph. Then: "approved, build it".

## Decision

Approved as built (six groups). The build serves the same shape from the robot.
