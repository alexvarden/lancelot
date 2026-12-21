# 0010 — Phone drive mode: full-screen video with controls on top

Status: done
Created: 2026-12-21
Prototype: required → docs/prototypes/0003-phone-overlay.md
Branch: plan/0010-phone-overlay

## Goal

On a phone held **portrait**, a **drive mode** you switch into takes over the whole screen: the
video as large as it fits, the controls floating over it and in the space around it, with no page
chrome. The everyday page stays as it is for checking status; desktop and tablet (≥ 768 px) keep
the dashboard.

## Scope

- In:
  - **Drive mode** (a "Drive" button on the phone page; Exit or the back gesture leaves it),
    **portrait first**, landscape still works:
    - black screen, video full width. A 16:9 picture on a portrait phone leaves space above and
      below, and the controls live there and over the video's edges
    - a **Fit / Fill** toggle: Fit shows the whole picture (default); Fill crops into the middle
      for a bigger view, at the cost of the sides
    - STOP top-right, always the biggest red target
    - a status chip top-left (link dot, power, distance once 0007 lands) that opens the telemetry
      sheet
    - joystick bottom-left and tilt slider bottom-right, sized for thumbs on a portrait phone
    - "Take control" centred at the bottom when you don't have control
    - alerts as a banner across the top
  - **Fullscreen button** (Fullscreen API where the browser allows it; iOS Safari doesn't for
    pages, so there it's "Add to Home Screen" with a web app manifest, which opens without browser
    bars).
  - **Keep the screen awake** while you're in control (Screen Wake Lock API), released when you
    let go of control.
  - **Readability over video:** controls use a dark translucent backing in both themes, because
    video is never themed (DESIGN.md).
  - **Prototype first:** the existing mock states (and 0007's distance and obstacle states) in the
    new phone layout; Alex reviews on his phone. Then build: e2e at phone size in portrait and
    landscape, gallery fixtures, screenshots.
- Out:
  - Desktop/tablet dashboard changes.
  - Gamepad support, haptics → later ideas.

## Boundaries

- Owns: `apps/web/src/ui/**` phone layout CSS and components, `apps/web/public/manifest.webmanifest`,
  `docs/prototypes/0003-phone-overlay.md`, e2e phone specs.
- Interfaces: none (UI only).
- Depends on: 0005 (UI), and sequenced with 0007 so the distance readout and obstacle alert are
  designed into the overlay once, not twice.
- Integrator requests: none.

## Approach

- Same components in a new drive-mode layout: CSS grid over a full-viewport black stage, using
  `dvh` units and safe-area insets so nothing hides under the notch or home bar.
- Touch targets stay ≥ 48 px; the joystick and slider sit where thumbs rest holding a phone
  upright.
- Alternatives: a separate "drive mode" screen (duplication) or video-only with gestures
  (discoverability, accidental input).

## Tasks

- [x] Prototype in the phone layout on mock data (incl. 0007 states); record; Alex reviews on phone
- [x] Build: layout, fullscreen, wake lock, manifest; gallery fixtures
- [x] E2E at phone size, portrait and landscape (Chromium, WebKit); screenshots read
- [x] Docs: DESIGN.md (phone layout), prototype record, journal

## Acceptance criteria

- [x] On Alex's phone held portrait, in drive mode: the video is as large as it fits (Fit) or
      fills (Fill); joystick, tilt, STOP, status and take-control are all reachable with thumbs;
      nothing hidden under the notch. Alex agrees it's better.
- [x] Every mock state renders in drive mode, portrait and landscape, light and dark, with
      nothing off-screen (checked).
- [x] `make ci` passes, including the new e2e.

## Evals affected

None.

## Docs to update

DESIGN.md, apps/web README, prototype record, journal.

## Log

- 2026-12-21: Alex, after using 0005 on his phone: "ui isnt the best. perhaps we need to overlay
  video on mobile. only enough space for video."
- 2026-12-21: Alex: "yeah, remember the phone is gonna be held portrait, perhaps it should be a full
  screen mode". Approved with changes: portrait first, and a drive mode you enter rather than a
  new everyday layout. Fit/Fill added because a 16:9 picture filling a portrait screen would crop
  about two-thirds of the width. Order agreed: 0007 robot side, then the 0010 prototype (with
  0007's readouts), then the UI for both.
- 2026-12-21: Started after 0007 (Alex: "commit 0007 and start 0010"). Prototype on mock data, including 0007's obstacle states.
- 2026-12-21: Alex: "this is great, merge". Done. Prototype and build were the same components, so the live robot already had drive mode. E2E 10/10 (three runs).
