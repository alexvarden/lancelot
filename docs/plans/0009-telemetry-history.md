# 0009 — Telemetry history and session logs

Status: done
Created: 2026-12-21
Prototype: required → a graphs page on recorded sample data (docs/prototypes/0002-history.md)
Branch: plan/0009-telemetry-history

## Goal

A desktop history page shows the robot's recent past as graphs: track speeds, camera tilt, CPU
temperature and power, and link and video health, with events marked on the timeline. Every
driving session is also saved on the robot for later analysis. New sensors appear as new graphs
without changing the history code.

## Scope

- In:
  - **Channels on the robot.** Each telemetry sample is flattened into named numeric channels
    (`drive.left`, `drive.right`, `joint.camera_tilt`, `cpu_temp_c`, `power.under_voltage_now`, …),
    with units and a group. A field added to telemetry later becomes a channel automatically.
    That is the "space to add things".
  - **Rolling history on the robot:** the last 10 minutes at 10 Hz in memory (about 6,000 samples),
    plus events. `GET /api/history?since=<seq>` serves it column by column (time plus one array per
    channel). The page then follows live telemetry over the WebSocket.
  - **Session logs on the robot.** One file per driving session, from taking control to
    releasing it (or disconnecting): `~/lancelot/logs/YYYY-MM-DD/HHMMSS.jsonl.gz`, one line per
    sample, plus events and a header with `robot.toml` and the git commit.
    - Retention: keep 30 days and at most 2 GB, oldest deleted first.
    - Written in batches every 5 s, so the SD card isn't written ten times a second.
    - `GET /api/sessions` lists them; a download link per session.
  - **Link and video health:**
    - On the robot: the video bitrate and the number of viewers, from mediamtx's API, which is
      turned on and bound to localhost only.
    - In the page: command round-trip time (a `ping`/`pong` pair) and video fps and dropped
      frames, measured by the browser for itself and shown on its own graph.
  - **History page `#/history`:** desktop-first, usable on a tablet.
    - One graph per group, stacked, sharing a time axis and a cursor that reads every value.
    - Time window 1, 5 or 10 minutes; follows live, with a pause.
    - Events as markers across all graphs (stop, lease, refusals).
    - Same instrument-panel design and tokens; dark and light.
    - Linked from the control screen's header on wide screens.
  - **Chart library:** uPlot (about 50 KB, built for time series, fast with thousands of points).
    Recorded as an ADR.
- Out:
  - Position or a map: no sensor yet (Alex: leave it out). It arrives with an IMU (0007) or
    camera odometry, as more channels plus a map view.
  - Replaying a saved session in the page → a later plan. This one stores sessions and lets you
    download them.
  - Mobile history: the phone keeps the control screen. The history page just shouldn't break on
    a phone.

## Boundaries

- Owns:
  - `packages/robot/src/lancelot_robot/history/`
  - `/api/history`, `/api/sessions`
  - `apps/web/src/history/**`
  - `ping`/`pong` in protocol
  - mediamtx API settings in `video.py`
- Interfaces:
  - `HistoryResponse{t[], channels{name: {unit, group, values[]}}, events[]}`
  - `ping{id}` → `pong{id}`
  - The telemetry shape is unchanged.
- Depends on: 0005 (UI shell, tokens).
- Integrator requests: none.

## Approach

- **Generic channels, not a fixed schema.** Flattening telemetry means sensors added in 0007
  appear without code here. Units and groups come from a small table, with a default group for
  anything unknown.
- **Column-oriented history:** compact JSON, and the shape uPlot wants.
- **Session files are append-only gzip JSONL,** written in 5 s batches from a background task. The
  standard library is enough. Alternatives: SQLite (more wear, more moving parts) or Parquet
  (heavy on a Pi).
- **Retention runs** when the server starts and every hour.

## Tasks

- [x] Prototype: history page on a recorded sample (a real 2-minute drive, saved as a fixture);
      Alex reviews
- [x] Channel flattening and units table, with tests
- [x] Rolling history buffer + `/api/history`, with tests (window, since, eviction)
- [x] Session logger (batching, rotation per session, retention), with tests on a temp directory
- [x] `/api/sessions` + download
- [x] `ping`/`pong`; mediamtx API on localhost → video bitrate and viewers channels
- [x] History page with uPlot: synced graphs, cursor readout, window, pause, events, themes
- [x] ADR (uPlot); screenshots at 768 / 1280 / 1920 in both themes; Playwright smoke
- [x] Docs: RUNNING.md (history, logs, retention), hardware.md (SD use), journal

## Acceptance criteria

- [x] After 5 minutes of driving, `#/history` on the Mac shows track speeds, tilt, temperature
      with power marks, and link/video health over that time, with events marked. Alex agrees it
      reads well.
- [x] Reloading the page keeps the history (it comes from the robot).
- [x] A session file exists for that drive, reads back to the same samples (test), and the
      retention rule deletes the oldest files (test).
- [x] Adding a fake numeric field to telemetry in a test makes a new channel appear in
      `/api/history`, with no change to history code.
- [x] Robot CPU for the recorder stays under 5% of one core (measured); `make ci` passes.

## Evals affected

None.

## Docs to update

RUNNING.md, `docs/hardware.md` (SD use), ADR (uPlot), `DESIGN.md` (history page), journal.

## Log

- 2026-12-21: Alex: "there should be a mobile view, but aso a desktop that gives a read out in
  graphs of the histroy. position etc. speed". Interview: graphs = track speeds, camera tilt,
  link + video health, CPU temp + power, "just space to add things as time goes when we start to
  build"; position = leave out for now (no sensor); history = robot plus session logs; layout =
  separate history page.
- 2026-12-21: Alex: "approved" (30 days / 2 GB retention as drafted).
- 2026-12-21: Started. Prototype data: a seeded synthetic 2-minute drive (batteries charging, so no real drive to record yet); swapped for a real recording once Alex has driven.
- 2026-12-21: Alex: "can we add power draw ?". No sensor for it: Pi 4 firmware has no PMIC readout ("Command not registered"), no current sensing on Pi or green HAT. Needs an INA219/INA226 on the battery lead (address set to 0x41/0x44 to avoid the PCA9685). Added a labelled placeholder "Battery" group (voltage, watts) to the prototype; the real sensor is a robot.toml part + scan step in 0007, and appears in history with no history code change.
- 2026-12-21: Alex: "im not buying that" (no INA219/INA226). Placeholder battery graph removed. Power stays the Pi's under-voltage/throttle flags; no power-draw channel.
- 2026-12-21: Prototype approved. Alex: "approved, build it".
- 2026-12-21: Built and deployed. Robot: 10 channels at 10 Hz (latched "since boot" power flags dropped from the timeline after they swamped the power chart), events, sessions following the lease, mediamtx API on localhost only (refused from the LAN), video bitrate/viewers from it. First real session: Alex driving, 32.3 s, 6.5 KB. Recorder cost: server 5.0% of one core vs 3.3% before. Tests: 84 Python (8 history core, 5 server history, 3 video stats), coverage 90.13%; e2e 8/8 including the history page. Waiting on Alex's view of the live page after a 5-minute drive (first acceptance criterion).
- 2026-12-21: Alex: "yes - happy with the readouts". Done.
