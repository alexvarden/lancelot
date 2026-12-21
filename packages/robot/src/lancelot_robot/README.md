# lancelot_robot

Runs on the robot (or on the Mac with fake hardware). Entry point: `lancelot-robot`, configured by
`LANCELOT_*` environment variables (`settings.py`).

- `safety.py`: `SafetyGovernor`, pure logic. Lease, deadman, e-stop, speed cap, joint clamps and
  slew. Every motion goes through it.
- `control.py`: `ControlLoop.step(now)`: governor outputs to hardware, writing only on change.
- `hal/`: hardware interfaces and implementations.
- `server/`: FastAPI app (REST, WebSocket, static UI).
