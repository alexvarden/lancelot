# 0003 — Provision, hardware scan and drivers

Status: done
Created: 2026-12-21
Prototype: none (a guided terminal tool, not UI or agent behaviour)
Branch: plan/0003-provision-scan-drivers (stacked on plan/0001-foundations until PR #1 merges)

## Goal

The robot knows what is fitted to it. `make provision` sets up a fresh card; `make scan` walks
through the hardware with Alex and writes `robot.toml`; real drivers for the tracks and the
camera-arm servos sit behind the same interfaces as the fakes. The plan 0001 harness then drives
the real tracks and moves the real camera arm, through the safety governor.

## Scope

- In:
  - `deploy/provision.sh` (idempotent, run over SSH by `make provision`):
    - apt: `i2c-tools`, `python3-lgpio`, `python3-smbus2`, `v4l-utils`, `rsync`
    - I2C on with `raspi-config nonint do_i2c 0`
    - user `lancelot` in `gpio`, `i2c`, `video`
    - uv installed
  - `make sync`: rsync the repo to `lancelot@lancelot.local:~/lancelot` and `uv sync` there. This
    is the minimum needed to run the scan. The full deploy with systemd is 0006.
  - `hal/real/`, the only place allowed to touch GPIO or I2C:
    - `l298.py`: gpiozero `Motor` per track (forward, backward, PWM on enable), with the
      inversion flag from `robot.toml`
    - `pca9685.py`: a small driver of our own over `smbus2`. It converts degrees to pulse width
      to 12-bit ticks, and `close()` sets every channel to full-off (relaxed). Unit tests run it
      against a fake I2C bus.
  - `scan/`, `lancelot-scan` (interactive, on the robot). Every step can be skipped, and Ctrl-C
    stops everything.
    1. I2C bus scan. It reports `0x40` (servo board) and `0x3C` (OLED) if present.
    2. Webcam: device, name and MJPEG modes, from `/sys/class/video4linux` and `v4l2-ctl`.
    3. Servos: for each PCA9685 channel 0–15, a small slow wiggle around 90°. Alex answers what
       moved: `cam_pan`, `cam_tilt`, a custom name, or nothing.
    4. Limits: for each named joint, nudge with the keys to find the safe min, max and centre.
    5. Tracks: the scan prompts "tracks off the ground?" and only continues on a yes. Then a
       0.5 s pulse at 30% on each side. Alex confirms which side moved and which way, and the scan
       sets `left`/`right` and the forward/backward pins.
    6. It writes `~/lancelot/robot.toml`, printing a diff against the existing file first if
       there is one.
  - `LANCELOT_HARDWARE=real` builds the real drivers for parts listed in `robot.toml`.
  - `docs/hardware.md`: Alex's photo, the scan results, a pin and channel table, and power notes.
  - Bench check (`make smoke`): with the batteries on, `0x40` is present, the webcam is
    listed, the server starts with real hardware, and `/api/inventory` matches `robot.toml`.
- Out:
  - Video on the robot (mediamtx, ffmpeg, hardware H.264) → 0004.
  - systemd services, autostart and the full `make deploy` → 0006.
  - Ultrasonic and line sensors → 0007 (the scan gets a step for each there).
  - The arm and gripper: the scan can name any channel, so a later arm is a re-scan, not a plan.

## Boundaries

- Owns:
  - `deploy/provision.sh`
  - `packages/robot/src/lancelot_robot/hal/real/`
  - `packages/robot/src/lancelot_robot/scan/`
  - `docs/hardware.md`
  - Makefile targets `provision`, `sync`, `scan`, `smoke`
- Interfaces: none changed. The real drivers implement the existing `DriveMotors` and
  `ServoController`. `robot.toml` gains nothing new; `MotorPins` already carries
  forward/backward.
- Depends on: 0001 (merged or stacked).
- Integrator requests: none.

## Approach

- **GPIO library:** gpiozero on the lgpio backend. This is the default on current Raspberry Pi OS
  and supports the Pi 4. Its `Motor(forward, backward, enable=…, pwm=True)` matches the L298
  wiring. Alternatives: `RPi.GPIO`, which Adeept used and which doesn't work on newer kernels
  without a shim, and `pigpio`, which isn't packaged for trixie.
- **Python environment on the Pi:** uv venv on the system Python 3.13 with
  `--system-site-packages`, so apt's `python3-lgpio` (a C extension) is importable. The
  alternative, building `lgpio` from PyPI, needs swig and headers on the Pi. Recorded as an ADR.
- **PCA9685 driver of our own** (about 60 lines plus tests), not Adafruit's stack. Blinka pulls in
  a lot, and we only need frequency, pulse width and full-off.
- **Safety during the scan:**
  - Motor pulses are capped at 30% and 0.5 s, and need a typed `yes` to "tracks off the
    ground?".
  - Servo wiggles are ±10° around 90° at 30°/s, so an unknown linkage can't be driven into a
    stop.
  - Before any servo moves, Alex confirms nothing is fitted that could bind.
- **Who does what:** I run everything over SSH. Alex is at the robot: answering what moved,
  watching for anything wrong, with a hand on the HAT power switch.

## Tasks

- [x] `deploy/provision.sh` + `make provision`; run it; I2C on after a reboot
- [x] `make sync` (rsync + `uv sync` on the Pi)
- [x] `hal/real/pca9685.py` with fake-bus unit tests (degrees → ticks, clamp, full-off on close)
- [x] `hal/real/l298.py` and `build_real_hardware(config)`
- [x] `scan/` steps 1–6 with unit tests for the pure parts (channel answers → joints, motor
      answers → pins)
- [x] Alex: photo, charged batteries, tracks off the ground. Run the scan together
- [x] `docs/hardware.md` from the scan and the photo
- [x] `make smoke`; drive the real tracks and camera arm from the harness (tracks off the
      ground)
- [x] ADR: system-site-packages venv for lgpio
- [x] RUNNING.md: robot section (provision, sync, scan, smoke) with real outputs; journal

## Acceptance criteria

- [x] On a freshly flashed card, `make provision` and a reboot give `i2cdetect -y 1` showing
      `40` with the batteries on. A second `make provision` changes nothing.
- [x] `make scan` writes a `robot.toml` naming each fitted servo channel and the confirmed
      left/right and forward pins. Alex agrees it matches the robot.
- [x] With `LANCELOT_HARDWARE=real` and the tracks off the ground, holding W in the harness turns
      both tracks forward. Releasing W stops them within about 0.3 s, as Alex observes. The camera
      arm moves only within the scanned limits.
- [x] `make smoke` passes on the robot. `make ci` passes (the real drivers' pure parts are unit
      tested; GPIO and I2C calls run only on the robot).

## Evals affected

None.

## Docs to update

`docs/hardware.md` (new), RUNNING.md (robot section), CLAUDE.md (hardware), package READMEs,
the ADR index, the journal.

## Log

- 2026-12-21: Drafted while Alex gathers the photo, batteries and a stand.
- 2026-12-21: Alex: "0003 approved." Nine photos supplied (IMG_8328–8336).
- 2026-12-21: sudo on the Pi needs a password. Alex: "you have full autonomy on that pi". `provision.sh` now installs `/etc/sudoers.d/010-lancelot-nopasswd` (checked with visudo). SSH is key-only. Alex runs provision once by hand; after that the agent has passwordless sudo.
- 2026-12-21: Provisioned (Alex ran it once; passwordless sudo since). `i2cdetect` shows `0x40` even on USB power. `make sync` 4.4 s.
- 2026-12-21: Scan. Left = motor B (forward 27), right = motor A (forward 15); one servo, `camera_tilt` on channel 11. Alex: "think the servo is backwrds. so code rejects because min > max". Fixed: reversed marks now save as `inverted = true` (config, inventory, UI slider flipped); added by hand to this scan's file.
- 2026-12-21: `make smoke` passed 6/6. Real-hardware server on the robot, page served from it. Alex: "image not comming through, but controll works well". Video on the robot is 0004.
