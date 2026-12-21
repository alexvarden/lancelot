# 0009 — Telemetry history and session logs

Status: approved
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

- [ ] Prototype: history page on a recorded sample (a real 2-minute drive, saved as a fixture);
      Alex reviews
- [ ] Channel flattening and units table, with tests
- [ ] Rolling history buffer + `/api/history`, with tests (window, since, eviction)
- [ ] Session logger (batching, rotation per session, retention), with tests on a temp directory
- [ ] `/api/sessions` + download
- [ ] `ping`/`pong`; mediamtx API on localhost → video bitrate and viewers channels
- [ ] History page with uPlot: synced graphs, cursor readout, window, pause, events, themes
- [ ] ADR (uPlot); screenshots at 768 / 1280 / 1920 in both themes; Playwright smoke
- [ ] Docs: RUNNING.md (history, logs, retention), hardware.md (SD use), journal

## Acceptance criteria

- [ ] After 5 minutes of driving, `#/history` on the Mac shows track speeds, tilt, temperature
      with power marks, and link/video health over that time, with events marked. Alex agrees it
      reads well.
- [ ] Reloading the page keeps the history (it comes from the robot).
- [ ] A session file exists for that drive, reads back to the same samples (test), and the
      retention rule deletes the oldest files (test).
- [ ] Adding a fake numeric field to telemetry in a test makes a new channel appear in
      `/api/history`, with no change to history code.
- [ ] Robot CPU for the recorder stays under 5% of one core (measured); `make ci` passes.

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
