# Prototype 0003 — Phone drive mode

Status: approved
Plan: docs/plans/0010-phone-video-overlay.md
Built: 2026-12-21

## What it tests

Whether a full-screen drive mode suits a phone held upright: black stage, video full width (Fit)
or cropped to fill (Fill), STOP top-right, status chip top-left, distance readout in the picture's
corner, joystick under the left thumb, tilt under the right, Take control between them, alerts as
a banner. Landscape works too, with the controls floating over a full-height picture.

## How to try it

- On your phone: http://lancelot.local:8000/#/states, then "drive mode" next to any state (mock
  data). States include obstacle ahead, getting close, no distance reading, someone else driving,
  stopped and link lost.
- Live: http://lancelot.local:8000 on the phone, then **Drive** (top right). That's the real robot,
  so take control only with the tracks clear.
- "Add to Home Screen" opens it without browser bars (iPhone Safari won't go fullscreen for pages).

## Checked before review

Portrait 390×844 and 375×667 and landscape 844×390, across 8 states: nothing off-screen. E2E: enter
drive mode on a portrait phone, take control, drive, release (stops), exit, in Chromium and WebKit.
Fixed along the way:

- the dashboard's grid rules put the joystick bottom-right and the tilt mid-left
- Fill collapsed the video
- the rows shifted when no alert was showing
- the always-open desktop panel appeared in landscape (844 px counts as wide)
- the distance readout drifted below the picture

## Feedback

Alex (2026-12-21): "this is great, merge".

## Decision

Approved as built; it is also the live drive mode. Fit stays the default (one tap to Fill).
