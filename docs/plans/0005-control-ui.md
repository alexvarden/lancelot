# 0005 — Control UI

Status: approved
Created: 2026-12-21
Prototype: required → docs/prototypes/0001-control-ui.md
Branch: plan/0005-control-ui

## Goal

**Milestone 1:** a phone-first control page served by the robot. It replaces the harness. Alex can
drive with a virtual joystick, aim the camera, see the live video and the robot's state, and stop
it, all from a phone over Wi-Fi. Every state is designed: connected, no control, e-stopped, link
lost, video lost, power low.

## Scope

- In:
  - `DESIGN.md` (character, layout, palette, controls), from the interview.
  - **Prototype first:** the real page on mock data, with a mock robot that plays each state, plus
    a states index so every state is one click away. Alex reviews it on the phone and Mac. The
    decisions go in `docs/prototypes/0001-control-ui.md`.
  - **Build**, after the prototype is approved:
    - `tokens.css`, with a light/dark theme toggle that persists
    - components: VideoPane, Joystick, TiltControl, EStop, LeaseControl, StatusStrip,
      TelemetryPanel, EventLog
    - each component with fixtures (default, loading, empty, error, one hostile case)
    - a dev-only gallery at `/gallery`: every component × state, at three widths, in both themes
  - **`move{forward, turn}` command** (protocol + governor). The robot mixes it into track speeds
    with the existing caps: forward only uses `max_speed`; turn only spins with `max_turn_speed`;
    mixed moves blend the two. The joystick sends `move`, so the UI does no maths, and scripts get
    the same simple command.
  - **Keyboard driving on desktop:** WASD and arrow keys, plus space for e-stop.
  - **Playwright at phone size** (Chromium and WebKit) against `make dev`:
    - take control, drive, release → stop
    - e-stop and clear
    - read-only when another client holds control

    Run in CI.
  - The harness stays as a dev-only route (`/harness`) for debugging.
- Out:
  - The 3D model → its own plan later.
  - The sensors panel (distance, line) → 0007, which slots into the telemetry panel.
  - Recording and snapshots → later.
  - Remote access off the LAN → out of scope.

## Boundaries

- Owns:
  - `apps/web/**`
  - `DESIGN.md`
  - `docs/prototypes/0001-control-ui.md`
  - `move` in `packages/protocol/.../messages.py` and `safety.py`
  - e2e CI config
- Interfaces: a new client message `move{forward, turn}`, in -1..1 and deadman-bound like
  `drive`. `drive` stays for scripts.
- Depends on: 0004 (video, power telemetry).
- Integrator requests: none.

## Approach

- **Mixing on the robot**, not the UI. One rule, tested in the governor, used by the page and by
  future scripts. Recorded as an ADR.
- **Prototype on the real build stack** (Vite + Preact), on mock data with a mock robot driven by
  fixtures, so the approved prototype becomes the build rather than being thrown away.
- **Joystick as a small component of our own:** pointer events, no library. It needs about 80
  lines plus tests.
- **Gallery** as a dev-only route, rendering fixtures × three widths × two themes.

## Tasks

- [x] `DESIGN.md` (done in the interview; confirm with Alex)
- [x] Prototype: tokens, layout, components on mock data, states index; record; Alex reviews
- [x] `move` command: protocol, governor mixing with tests, ADR
- [x] Build the components from the approved prototype, with fixtures and the gallery
- [x] Wire to the real robot (WebSocket, WHEP, inventory); the harness moves to `/harness`
- [x] Playwright e2e at phone size (Chromium, WebKit) in CI
- [x] Screenshots at 390 / 768 / 1280 px in both themes, read and checked
- [ ] Docs: RUNNING.md, apps/web README, journal

## Acceptance criteria

- [ ] On Alex's phone at http://lancelot.local:8000: take control, drive with the joystick, tilt
      the camera, e-stop and clear. Video and status are visible throughout. Alex agrees it is
      milestone 1.
- [ ] Every state in the states index renders correctly at 390, 768 and 1280 px in both themes
      (screenshots read).
- [ ] Releasing the joystick stops the robot within the deadman (e2e on fakes; Alex observes on
      the robot).
- [ ] `make ci` passes, including the e2e suite in CI.

## Evals affected

None.

## Docs to update

`DESIGN.md`, `apps/web/README.md`, RUNNING.md, ADR for `move`, prototype record, journal.

## Log

- 2026-12-21: Interview. Alex chose: layout "Dashboard", drive "Virtual joystick", look
  "Instrument panel", device "Phone first". Dashboard and phone-first conflict at 390 px.
  Proposed: a dashboard on wider screens that collapses to video + controls + a status strip on
  phones (see DESIGN.md).
- 2026-12-21: Alex: "lets go" (approved, including the responsive dashboard).
- 2026-12-21: Prototype approved. Alex: "yes approved this look implement on the bot".
- 2026-12-21: Built on the robot. `move` mixing with ADR 0007 (hand-worked diagonal case in tests); live robot hook (WebSocket + WHEP, reconnecting); `#/` is the live screen. Gallery: 8 components, 33 fixture states, 198 cells, none overflowing. E2E: 3 journeys × Chromium/WebKit at phone size, 6 passed in 4.2 s (first run failed because the test dragged to 95%, not full forward). Checked in Chrome on the Mac against the robot: video 1280×720 playing, live telemetry. Waiting on Alex's phone test of driving.
