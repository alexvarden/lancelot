# Running Lancelot

Last verified: 2026-12-21 on macOS (Apple M5) and the robot (Pi 4, trixie)
Type: Service / API + Web app (with hardware) · Stage: Prototype

How to get this running from a clean checkout, what you should see, and how to jump straight to
any point. Every output below was captured from a real run; `<…>` marks parts that change between
runs. Nothing here costs money or needs an API key.

## Prerequisites

| Tool | Version used | Check |
|---|---|---|
| uv | 0.12.0 | `uv --version` |
| Node | 26.7.0 | `node --version` |
| pnpm | 11.18.0 | `pnpm --version` |
| ffmpeg | 9.1 | `ffmpeg -version` (dev test pattern) |
| mediamtx | 1.22.1 | `mediamtx --version` (`brew install mediamtx`) |

Secrets: none. No `.env` is needed.

The robot itself (only for plans 0003 on): `ssh lancelot@lancelot.local` (key auth), Raspberry Pi 4,
Raspberry Pi OS Lite 64-bit (trixie). Motors and servos need the 18650 batteries and the HAT switch
on.

## Quick start

The whole stack on the Mac, with fake hardware and a test-pattern camera. No robot needed.

```console
$ make install
<…>
Done in <…>ms using pnpm v11.18.0
uv run pre-commit install
pre-commit installed at .git/hooks/pre-commit
pre-commit installed at .git/hooks/commit-msg
pre-commit installed at .git/hooks/pre-push
$ make dev
  VITE v8.4.4  ready in <…> ms
  ➜  Local:   http://127.0.0.1:5173/
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

Open http://127.0.0.1:5173 and you should see the control screen: the moving test pattern (over
WebRTC from mediamtx), "Take control", the joystick and tilt, and the status panel (wide window)
or strip (phone width). Take control and drag the joystick up: the panel's "Tracks L / R" shows
0.60 / 0.60 (the straight-line cap) and returns to 0.00 within about 0.3 s of letting go. Other
routes: `#/states` (prototype states on mock data), `#/gallery`, `#/harness`.

A few proxy errors (`ECONNREFUSED 127.0.0.1:8000`) in the first second are Vite starting before the
robot app. They stop once Uvicorn is up.

## Commands

| Command | What it does | Needs |
|---|---|---|
| `make install` | Python + web dependencies, git hooks | nothing |
| `make dev` | Robot app (fake hardware, `config/robot.dev.toml`) on :8000, mediamtx + ffmpeg test pattern on :8554 (RTSP) / :8889 (WebRTC), Vite on :5173 | ffmpeg, mediamtx |
| `make ci` | The full gate: lint, import contracts, mypy, tsc, tests + coverage + CRAP, docs, generated types, web build | nothing |
| `make test` | Python tests only (fake hardware) | nothing |
| `make e2e` | Builds the UI, then phone-size Playwright tests (Chromium, WebKit) against the robot server on fakes; part of `make ci` | Playwright browsers (`pnpm --dir apps/web exec playwright install chromium webkit`) |
| `make gen` | Regenerate `apps/web/src/gen/` from `packages/protocol` | nothing |
| `make provision` / `sync` / `scan` / `smoke` | Robot setup, code sync, guided hardware scan, on-robot checks (see "On the robot") | the robot on the network |
| `make help` | List every target | nothing |

Ports: 5173 (UI, dev), 8000 (robot app), 8554 (RTSP), 8889 (WebRTC/WHEP).

Example output:

```console
$ curl -s http://127.0.0.1:5173/api/health
{"ok":true,"estop":false}
$ curl -s http://127.0.0.1:5173/api/inventory
{"name":"lancelot-dev","drive":{"max_speed":0.6},"joints":[{"name":"cam_pan","min_deg":30.0,"max_deg":150.0,"centre_deg":90.0},{"name":"cam_tilt","min_deg":60.0,"max_deg":140.0,"centre_deg":90.0}],"video":{"path":"cam","whep_port":8889,"rtsp_port":8554},"deadman_seconds":0.3}
```

Run the robot app alone against another config: `LANCELOT_CONFIG_PATH=<file> uv run lancelot-robot`.
`LANCELOT_HARDWARE=real` is refused until plan 0003 adds the drivers.

## On the robot

From a freshly flashed card (Raspberry Pi OS Lite 64-bit, hostname `lancelot`, user `lancelot`,
your SSH key, Wi-Fi):

```console
$ make provision          # once; asks for the Pi password the first time only, then reboot
== reboot needed: yes
$ make sync               # code + built UI to ~/lancelot, robot venv
$ make scan               # in your own terminal: batteries in, HAT on, tracks off the ground
$ make scan-sensors       # only the ultrasonic and line tracker, merged into robot.toml
$ make smoke
ok    I2C bus present (/dev/i2c-1)
ok    servo board answers at 0x40 (needs batteries + HAT switch)
ok    webcam present
ok    robot.toml present (run make scan)
ok    server starts with real hardware
ok    inventory matches robot.toml
smoke passed
```

The robot starts its two services at boot (`lancelot-video`, `lancelot-robot`) and restarts them
if they crash: power it on and open http://lancelot.local:8000 (about 33 s after power-on, measured).
To put new code on it:

```console
$ make deploy             # build, copy, restart, wait until it answers
deployed and answering in 3 s after restart
$ make status             # are both up, and since when?
$ make logs               # follow both services
$ make restart / make stop
```

If the server ever stops, for any reason including a crash, systemd drives every motor pin low
(`lancelot-motors-off`, ADR 0010).

Desktop history: http://lancelot.local:8000/#/history (or the History button on wide screens):
the last 10 minutes as graphs, events, and saved sessions to download. Sessions are files under
`~/lancelot/logs/` on the robot, one per time someone takes control:

```console
$ curl -s http://lancelot.local:8000/api/sessions
[{"id":"2026-12-21-131943","started_at":1797859183.6,"duration_seconds":32.3,"size_bytes":6528}]
$ curl -s -o session.jsonl.gz http://lancelot.local:8000/api/sessions/2026-12-21-131943
$ gzip -dc session.jsonl.gz | head -c 200
{"type":"header","started_at":…,"commit":"…","robot":{…}}
```

The in-memory history starts empty whenever the robot server restarts; saved sessions don't.

Tracks off the ground the first time after any change. The harness page (`#/harness`) shows a millisecond clock under
the video: point the webcam at the screen and compare the two clocks to measure delay
(298 ms median on 2026-12-21).

## Seed data

None: there is no database. The equivalent is the robot config. `config/robot.dev.toml` (a drive
plus camera pan and tilt) is what `make dev` and the tests use; `config/robot.example.toml` is the
starting point for the real robot's `robot.toml` (git-ignored, written by `make scan` in plan 0003).

## Step-in points

| Point | Command | You'll see | Next step from here |
|---|---|---|---|
| No robot (fakes) | `make dev` | Test pattern, fake telemetry | Work on UI or API |
| A partly fitted robot | `LANCELOT_CONFIG_PATH=<toml with only [drive]> uv run lancelot-robot` | `/api/inventory` with `joints: []`, `video: null` | Check the UI hides missing parts |

The robot-side step-in points (fresh card → provisioned → scanned) arrive with plans 0003 and 0006.

## Checking it works

```console
$ make e2e
  8 passed
```

```console
$ make ci
<…>
TOTAL                                                    <…>     <…>    <…>     <…>    89%
Required test coverage of 85.0% reached. Total coverage: 89.<…>%
31 passed in <…>s
57 functions · 1 over warn (15) · 0 over fail (30)
docs check passed
<…>
ci passed
```

## Troubleshooting

- **`No such filter: 'drawtext'` from ffmpeg**: Homebrew's ffmpeg has no freetype. The test
  pattern no longer overlays text; `testsrc2` shows its own clock.
- **`auto.key` / `auto.crt` appear in the repo root**: mediamtx made TLS files for a protocol we
  don't use. `moq: no` in `deploy/mediamtx.dev.yml` turns it off; the files are git-ignored.
- **`typescript-eslint does not support TS 7.0`**: TypeScript is pinned to 6 in `apps/web` until
  typescript-eslint supports 7. Don't upgrade it.
- **`i2cdetect: command not found`** as `lancelot`: it lives in `/usr/sbin`. Use the full path.
- **Scan refuses `min` above `max`**: the servo runs backwards. Fixed: it now saves `inverted = true`.
- **Forward won't drive but reverse and turning do**: the obstacle stop. The status panel shows
  "Distance ahead" and "Obstacle stop"; "Blocking: no reading" means no echo for 1 s (sensor
  covered or unplugged). `obstacle_stop_m = 0` under `[safety]` in `robot.toml` turns it off.
- **Robot SSH times out on `192.168.2.2`**: that was the old Ethernet setup. The robot is now on
  Wi-Fi as `lancelot.local`.
