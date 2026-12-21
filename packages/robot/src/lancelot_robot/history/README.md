# lancelot_robot.history

Telemetry history and session logs (plan 0009).

- `channels.py`: `flatten(telemetry)` turns every number and flag into a named channel
  (`drive.left`, `joint.camera_tilt`, …) with a unit and chart group. New telemetry fields become
  channels on their own.
- `buffer.py`: `HistoryBuffer`, the last 10 minutes at 10 Hz in memory, served column by column at
  `/api/history?since=<seq>`.
- `sessions.py`: `SessionLogger` writes one gzip JSON-lines file per driving session under
  `LANCELOT_SESSIONS_DIR`, batched every 5 s; `enforce_retention` keeps 30 days / 2 GB.
- `recorder.py`: `Recorder` ties them to the server: samples each telemetry tick, records events,
  and starts or stops a session when the control lease is taken or let go.
