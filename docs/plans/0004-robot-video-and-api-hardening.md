# 0004 — Video from the robot, and API hardening

Status: approved
Created: 2026-12-21
Prototype: none
Branch: plan/0004-robot-video

## Goal

The webcam's picture reaches the browser over WebRTC from the robot, with measured latency, frame
rate and CPU. The API's live paths (telemetry loop, dropped connections) are tested, so the safety
guarantees hold for the server as it really runs, not only for the governor.

## Scope

- In:
  - **mediamtx on the robot:**
    - the official arm64 release from github.com/bluenviron/mediamtx, at a pinned version,
      installed to `~/lancelot/bin/` by `make provision` with its SHA-256 checked
    - ffmpeg from apt
  - **`deploy/mediamtx.robot.yml`**, rendered from `robot.toml` (device, size, frame rate) by a
    small script. The `cam` path uses `runOnInit` to start ffmpeg:
    - input: webcam MJPEG at 1280×720 @ 30
    - encode: `h264_v4l2m2m` (Pi 4 hardware encoder) at about 2 Mbit/s, 1 s keyframes, no
      B-frames
    - output: RTSP to mediamtx
  - **`make video-start` / `make video-stop`** to run it by hand on the robot (systemd is 0006).
  - **Measurements:**
    - frame rate and bitrate (`ffprobe` on RTSP)
    - CPU of ffmpeg and mediamtx (`pidstat` over 60 s)
    - SoC temperature
    - glass-to-glass latency: point the webcam at a millisecond clock on the Mac screen,
      screenshot the page showing both, and subtract. Five samples; report median and range.
  - **Fallback**, only if the hardware encoder fails on trixie: `libx264 -preset ultrafast` at
    640×480, measured the same way. The result decides ADR 0004 (proposed → accepted or
    superseded).
  - **API hardening, with tests:**
    - The telemetry loop sends to every client and drops a dead socket without stopping others.
    - Closing the WebSocket mid-drive stops the motors within the deadman window.
    - Covers the paths CRAP warns about (`_telemetry_loop`, `_Robot.handle`).
  - Docs: `docs/hardware.md` (video numbers), RUNNING.md, ADR 0004 status, journal.
- Out:
  - The real control UI → 0005. The harness page shows the video for now.
  - Autostart / systemd → 0006.
  - Audio, recording, resolution switching from the UI → later.

## Boundaries

- Owns:
  - `deploy/mediamtx.robot.yml` and its render script
  - `deploy/provision.sh` (mediamtx step)
  - Makefile `video-*`
  - `packages/robot/tests/test_server_live.py`
- Interfaces: `CameraConfig` may gain `width`, `height` and `fps` (defaults 1280, 720, 30). The
  inventory is unchanged.
- Depends on: 0003 (done).
- Integrator requests: none.

## Approach

- **Video as a separate service**, as decided in ADR 0004. mediamtx can't read V4L2 itself, so it
  launches ffmpeg as the camera publisher and restarts it if it dies (`runOnInitRestart`).
- **The download is the release tarball from the official GitHub releases page**, with its
  checksum checked, not a curl-piped script.
- **Live-path tests** run the real app under Starlette's test client with the loops turned on and a
  stepped fake clock, so they stay deterministic.

## Tasks

- [x] Provision: ffmpeg (apt) and mediamtx (pinned, checksum checked)
- [x] Render script + `deploy/mediamtx.robot.yml`; `make video-start` / `video-stop`
- [x] Hardware-encoder run; measure fps, bitrate, CPU, temperature, latency
- [x] Fallback run only if needed (not needed); update ADR 0004
- [x] Live-path server tests (telemetry fan-out, dead socket, disconnect mid-drive)
- [ ] Docs: hardware.md video section, RUNNING.md, journal

## Acceptance criteria

- [x] Alex sees the webcam picture in the harness at http://lancelot.local:8000 on the Mac and on
      a phone, on the home Wi-Fi.
- [ ] Measured and recorded: fps (target ≥ 25), glass-to-glass latency (target ≤ 300 ms median),
      ffmpeg + mediamtx CPU, SoC temperature after 10 minutes of streaming.
- [ ] Driving while streaming still stops within about 0.3 s of releasing the key (Alex observes).
- [ ] New server tests pass; `make ci` passes; CRAP warnings for the server loops are gone.

## Evals affected

None.

## Docs to update

`docs/hardware.md`, RUNNING.md, ADR 0004, `docs/design.md` (risks), journal.

## Log

- 2026-12-21: Drafted after 0003. Alex: "image not comming through, but controll works well".
- 2026-12-21: Alex: "ok commit this lets move onto video" (taken as approval).
- 2026-12-21: Scope addition from testing. Alex: "it goes fast straight but painfully slow when turning". Spin turns skid the tracks sideways and stall at the 60% cap (about 3 V at the motors). Added `max_turn_speed` (default 1.0) applied when the tracks turn opposite ways; straight stays at `max_speed`. Also from the Sonnet track check: a held key can stick if the window loses focus; release all keys on blur.
- 2026-12-21: Alex: "turning is sorted" with `max_turn_speed` 1.0.
- 2026-12-21: Measured (see `docs/hardware.md`): 28.5-30 fps, 4% dropped in Chrome, ffmpeg 56% of one core, 57.4 °C, latency 398 ms → 298 ms median after setting `jitterBufferTarget = 0` and ffmpeg `-fflags nobuffer -flags low_delay`. ADR 0004 accepted. `throttled=0x50000` (past under-voltage) flagged to Alex.
- 2026-12-21: Scope addition. Alex asked for a battery readout; the green HAT has no ADC (schematic: PCA9685, L298, LM324, GS2678 buck feeding the Pi from the batteries). Alex chose "free readout": the Pi's live under-voltage and throttling flags in telemetry and the page. INA219 for real voltage/charge stays an option for 0007.
- 2026-12-21: Alex can see the video on his phone. Pi powered over USB-C.
