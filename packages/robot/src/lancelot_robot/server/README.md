# lancelot_robot.server

`create_app(AppDeps)` builds the FastAPI app: `/api/health`, `/api/inventory`, `POST /api/estop`,
`WS /ws` (commands in, telemetry and events out), and the built UI at `/` when `web_dir` is set.
Runs the control loop (50 Hz) and telemetry (10 Hz) as background tasks.
