# Lancelot — design

Status: **approved with changes, 2026-12-21** (see Decisions) · Type: Service / API + Web app
(with hardware) · Stage: Prototype

## Goal

Turn the Adeept RaspTank (ADR013, green Motor HAT V2, Raspberry Pi 4) into a platform we own, for
AI and robotics experiments. Keep the basic controls, drop the rest of Adeept's code.

**Milestone 1:** a web page, served by the robot, that streams live video over WebRTC and lets you
drive the tracks and aim the camera arm. It works on a phone.

**Fast follow:** sensor readouts (ultrasonic distance, line tracker).

**Stretch:** a Python client on the Mac that controls the robot through the same API, so
experiments are ordinary scripts on the Mac.

**Later, not in scope:** the gripper arm (not currently fitted), LEDs, OLED, autonomy, and AI on
the robot vs on the Mac.

## Decisions (2026-12-21)

| # | Question | Alex's answer |
|---|---|---|
| 1 | Operating system | ~~Bookworm on a new card~~ → Raspberry Pi OS Lite 64-bit **trixie** (Debian 13), reflashed onto the original card. Imager's current Lite is trixie; Alex: "2) trixie" (2026-12-21). |
| 2 | Where AI runs | Hybrid. "I want to experiment with what can be done locally vs what needs mac." |
| 3 | Autonomy | "Let's not think about autonomy just yet." |
| 4 | Framework | Plain Python, typed API of our own. No ROS. |
| 5 | UI | A new web UI of our own, built with Vite + TypeScript + Preact. |
| 6 | Type / stage | Service/API + Web app · Prototype. |
| 7 | Repo | `~/code/lancelot`, public. `~/RaspTank` stays the local reference folder. |
| 8 | Hardware scope | "We run through a config and map everything that is plugged in … the ARM [is missing]. We need to do a scan, and perhaps I will feed in an image." Milestone 1 is movement + camera (with camera arm); sensors are a fast follow. |
| 9 | Video | WebRTC. |
| 10 | Adeept PDFs | Stay out of the public repo, in a git-ignored `reference/` folder. |
| 11 | Backup | Light: the original card's boot config only, in `~/RaspTank-backups/`. Alex: "lets not put to much work into the backup". |
| 12 | Camera | A **USB webcam** (Sunplus "Full HD webcam", MJPEG up to 1920x1080 @ 30 fps, no H.264), not the ribbon camera. Alex: "camera should be a usb webcam that is plugged in" (2026-12-21). |

## What runs where

```
 Mac (develop, build, deploy, experiments)          Pi 4 "lancelot" (robot)
 ┌────────────────────────────────┐                 ┌───────────────────────────────────┐
 │ apps/web (Vite build) ─────────┼─ rsync ───────► │ lancelot-robot (systemd)          │
 │ packages/* (source) ───────────┼─ rsync+uv ────► │  ├ FastAPI: GET / web UI          │
 │                                │                 │  │          WS /ws control+telem.  │
 │ browser / phone ◄──────────────┼─ WS ────────────┤  │          REST /api/*            │
 │                 ◄──────────────┼─ WebRTC (WHEP) ─┤  ├ safety (deadman, limits, stop)  │
 │ lancelot-client (stretch) ◄────┼─ WS + RTSP ─────┤  └ hal/ (only parts in robot.toml) │
 │                                │                 │ mediamtx + ffmpeg (systemd)       │
 │ `make dev`: same app with fake │                 │  └ USB webcam MJPEG → hw H.264    │
 │  hardware + mediamtx playing   │                 │     → WebRTC / RTSP               │
 │  a test pattern                │                 │                                   │
 └────────────────────────────────┘                 └───────────────────────────────────┘
```

- The robot runs two services. `lancelot-robot` owns the motors and servos, enforces safety, and
  serves the UI and API. `mediamtx` serves video; an ffmpeg process it launches owns the webcam.
- Nothing is built on the Pi. The web UI is built on the Mac and copied over as static files.
- `make dev` runs the same stack on the Mac. The hardware layer is fake, and mediamtx plays an
  ffmpeg test pattern, so the UI and client can be developed with the robot switched off.

## Hardware inventory: configure what's fitted, scan to confirm

The robot is partly built: the arm isn't fitted, and some parts may not be plugged in. So nothing
is assumed.

- **`robot.toml`** on the robot declares each fitted part: its type, pins or channel, limits and
  calibration. Each part is optional. The server builds only the parts listed, and the API and UI
  show only those. A part missing from the file is "not fitted", not an error.
- **Scan** (`make scan` on the robot) builds and checks the file:
  1. I2C bus scan: the PCA9685 at `0x40`, an OLED at `0x3C` if present.
  2. Camera detection (`/sys/class/video4linux`, `v4l2-ctl --list-formats-ext`): device and modes.
  3. Servos: each PCA9685 channel in turn makes a small, slow wiggle around centre. You say what
     moved (camera pan, camera tilt, nothing). Default limits are conservative until calibrated.
  4. Motors, with the tracks off the ground: a short low-speed pulse on each side. You confirm the
     side and direction, and the scan records any inversion.
  5. GPIO sensors (fast follow): ultrasonic echo and line-sensor levels.
- **A photo** of the robot as it is now goes in `docs/hardware.md` alongside the scan results. I
  use it to cross-check what's fitted and how the camera arm is mounted.

Adeept's code gives the starting map. It's only a hint, checked by the scan:

| Part | Driver | Adeept's pins / address | Milestone |
|---|---|---|---|
| Drive: two tracks, speed −1..1 each | gpiozero (lgpio), L298 | Enable 4, 17 · direction 14, 15, 27, 18 | 1 |
| Camera servos: pan/tilt in degrees, clamped | PCA9685 over I2C (`smbus2`, small driver of our own) | `0x40`, channels among 11–15 | 1 |
| Camera | USB webcam via ffmpeg → mediamtx | `/dev/video0` (USB) | 1 |
| Range: ultrasonic, metres, with a timeout | gpiozero `DistanceSensor` | Trigger 11 · echo 8 | fast follow |
| Line sensor: three booleans | gpiozero inputs | 19, 16, 20 | fast follow |
| Arm and gripper | PCA9685 | channels among 11–15 | when fitted |
| WS2812 LEDs, OLED, switch ports | — | 12, `0x3C`, — | later |

## Components and boundaries

uv workspace, one repo:

| Path | Role | Depends on |
|---|---|---|
| `packages/protocol` | Pydantic message and config types. JSON Schema is exported from them to generate the UI's TypeScript types. | pydantic |
| `packages/robot` | `config/` (the `robot.toml` model), `hal/` (hardware interfaces with `real/` and `fake/` implementations), `safety/`, `server/` (FastAPI), `scan/`. Runs on the Pi. | protocol |
| `packages/client` | Python client for the Mac (stretch). | protocol |
| `apps/web` | Control UI: Vite + TypeScript + Preact. | generated types |
| `deploy/` | Provision script, systemd units, mediamtx config, deploy script. | |
| `scripts/` | Bench tests, backup helpers. | |
| `reference/` | Adeept code and PDFs. **Git-ignored**. | |

Import rules: `protocol` imports nothing of ours. `client` never imports `robot`. Only `hal/real`
touches GPIO or I2C. Only the mediamtx/ffmpeg video service touches the camera.

## Safety, on the robot, always

- **Deadman:** drive commands expire after 300 ms. With no fresh command, the motors stop. If the
  link drops, the robot stops.
- **One controller at a time:** a client takes a control lease. Other clients watch read-only.
- **Limits:** speed cap (configurable, default 60%), servo clamps from `robot.toml`, and servo
  slew-rate limits.
- **E-stop:** a WebSocket message plus `POST /api/estop`. It latches until cleared.
- **Shutdown:** stop the motors and relax the servos on exit, on a crash and on SIGTERM.

## Video: WebRTC through mediamtx

- The camera is a USB webcam that sends MJPEG (up to 1080p30). It has no H.264 of its own.
- On the robot, mediamtx starts ffmpeg (`runOnInit`). ffmpeg reads the webcam's MJPEG
  (`-f v4l2 -input_format mjpeg`), encodes H.264 on the Pi 4's hardware encoder (`h264_v4l2m2m`,
  the `bcm2835-codec-encode` device), and publishes to mediamtx's `cam` path. Start at 1280x720 @
  30 fps; measure CPU and latency in 0004.
- mediamtx serves WebRTC to browsers (WHEP) and RTSP to scripts. The browser plays it with a small
  WHEP client in `apps/web`. Expected latency is about 150–250 ms on Wi-Fi.
- Control stays on the robot app's WebSocket, which keeps the video and safety paths separate.
- **Dev on the Mac** uses the same shape: ffmpeg publishes a test pattern to mediamtx's `cam` path.
- **Fallback:** if the hardware encoder misbehaves on trixie, ffmpeg's `libx264` at a lower
  resolution, or `aiortc`. Recorded in ADR 0004.
- **Cost:** Python reads frames over RTSP (or snapshots), not straight from the webcam.

## API (milestone 1)

- `WS /ws`, JSON messages typed in `protocol`:
  - client → robot: `drive{left,right}`, `joint{name,deg}`, `estop`, `clear_estop`,
    `acquire`/`release`
  - robot → client: `telemetry{joints, estop, lease, cpu_temp, link}` at 10 Hz, plus `event`.
    Sensor fields are added in the fast follow.
- `GET /api/inventory`: the fitted parts and their limits. The UI builds its controls from it.
- `GET /api/state`, `GET /api/health`, `POST /api/estop`.
- Video: WHEP and RTSP URLs from mediamtx, advertised in `/api/inventory`.

## Web UI

- Mobile-first, at 375/390 px. Dark and light themes.
- Content: a video pane, a touch joystick (or WASD/arrow keys) for the tracks, pan/tilt for the
  camera arm, an e-stop, a link indicator and a lease indicator.
- Controls come from `/api/inventory`, so parts that aren't fitted don't appear.
- Prototype first (`docs/prototypes/`), then build. A fixtures gallery covers each state:
  connected, disconnected, e-stopped, read-only, video lost. Playwright runs at phone size against
  `make dev`.

## Stretch: Python client

```python
from lancelot_client import Robot

with Robot("lancelot.local") as bot:  # takes the lease, keeps the deadman fed
    bot.drive(0.4, 0.4, seconds=1.0)
    bot.joint("cam_tilt", 20)
    frame = bot.camera.frame()  # numpy array, read from RTSP
```

It ships with example scripts and a latency benchmark (command → telemetry round trip, frame age).

## Development and deploy loop

| Command | Does |
|---|---|
| `make dev` | Robot app (fake hardware) + mediamtx (test pattern) + the Vite dev server, all on the Mac. |
| `make ci` | Lint, types, tests (fake hardware), web build and Playwright. |
| `make provision` | One-off on a new card: apt packages, uv, mediamtx, I2C and camera on, user groups, systemd units. Idempotent. |
| `make scan` | Hardware scan on the robot, interactive. Writes `robot.toml`. |
| `make deploy` | Builds the web UI, rsyncs to `lancelot@lancelot.local:~/lancelot`, runs `uv sync --frozen` on the Pi and restarts the services. |
| `make logs` | Robot and mediamtx logs over SSH. |
| `make smoke` | On-robot checks against `robot.toml`: each fitted part answers, the video stream is live. |

The robot is reached at `lancelot.local` (mDNS), over home Wi-Fi first, with Ethernet to the Mac
as the fallback.

## Backup and new OS

1. Power off, take out the SD card and image it on the Mac: `dd` from `/dev/rdiskN`, compressed
   with zstd, plus a SHA-256 checksum. Store it in `~/RaspTank-backups/` with a restore README, and
   keep a second copy elsewhere. Store the original card itself, untouched.
2. Use Raspberry Pi Imager to put **Raspberry Pi OS Lite (64-bit, Bookworm)** on the spare card.
   Imager presets the hostname `lancelot`, user `lancelot`, the SSH key, Wi-Fi and locale.
3. Run `make provision`, `make scan`, then `make smoke`.

## Plans

| # | Plan | Done when |
|---|---|---|
| 0001 | Foundations: repo, toolchain, gates, `protocol`, config model, fake hardware layer, skeleton server, dev video | `make dev` serves a page playing the test pattern over WebRTC; `make ci` is green |
| 0002 | Backup and new OS | The image is checksummed in two places; the robot boots Bookworm; SSH by key works over Wi-Fi |
| 0003 | Provision, hardware scan and drivers (drive, camera servos) | `make scan` writes `robot.toml`; bench test drives each track and moves the camera arm; `docs/hardware.md` has the photo and results |
| 0004 | Robot API, safety and real video | Deadman, lease and e-stop tests pass; WebRTC from the real camera, latency and fps measured |
| 0005 | Web UI: prototype, then build | **Milestone 1:** drive and aim the camera from a phone over Wi-Fi |
| 0006 | Deploy loop and autostart | Robot comes up on boot; `make deploy` round trip time measured |
| 0007 | Fast follow: sensors | Distance and line readouts in the UI |
| 0008 | Stretch: Python client and examples | An example script drives the robot from the Mac; benchmark numbers recorded |

0001 and 0002 don't depend on each other: 0002 is hands-on with the SD card.

## Risks

- **Hardware H.264 on trixie:** `h264_v4l2m2m` through the `bcm2835-codec` driver is untested
  here. MJPEG decoding is on the CPU. Fallbacks are in ADR 0004. Checked in 0004.
- **USB bandwidth and power:** the webcam sits behind a USB hub (VIA Labs). Fine for MJPEG, but a
  brownout under motor load could drop it. Watch for it in 0003.
- **Brownout:** USB-C power can't drive the motors and servos. The scan and bench tests need the
  18650 batteries charged.
- **Motor PWM:** gpiozero/lgpio PWM is software timed. It should be fine at about 1 kHz for the
  L298, but if the tracks stutter, use the hardware PWM channels or `pigpio`.
- **Fake vs real drift:** the fake layer can hide bugs that only show on hardware. `make smoke` and
  the bench tests are the check.
- **WebRTC across networks:** on the same LAN it needs no TURN server. Remote access over the
  internet is out of scope.
