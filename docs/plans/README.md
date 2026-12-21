# Plans

| # | Plan | Status | Prototype |
|---|---|---|---|
| 0001 | [Foundations](0001-foundations.md) | done (PR #1) | none |
| 0002 | [Backup and new OS](0002-backup-and-new-os.md) | done | none |
| 0003 | [Provision, hardware scan and drivers](0003-provision-scan-drivers.md) | done | none |
| 0004 | [Video from the robot, and API hardening](0004-robot-video-and-api-hardening.md) | approved | none |
| 0005 | [Control UI](0005-control-ui.md) | in-progress | required → [0001](../prototypes/0001-control-ui.md) |
| 0006 | [Deploy loop and autostart](0006-deploy-and-autostart.md) | done | none |
| 0007 | [Sensors and obstacle stop](0007-sensors-and-obstacle-stop.md) | done | none |
| 0009 | [Telemetry history and session logs](0009-telemetry-history.md) | done | none |
| 0010 | [Phone drive mode: full-screen video with controls on top](0010-phone-video-overlay.md) | done | none |
| 0014 | [Agent loop](0014-langgraph-agent-loop.md) | done (prototype) | built → [0014](../prototypes/0014-langgraph-loop.md) |
| 0015 | [Simulation environment (MuJoCo)](0015-pybullet-simulator.md) | done | the sim itself |
| 0016 | [A representative sim](0016-representative-sim.md) | stopped (phase 1 partly done) | the rendered frames |

## Upcoming

| # | Plan |
|---|---|
| 0008 | Stretch: Python client and examples |
| 0011 | [World model spike](0011-world-model-spike.md) (draft, after 0010) |
| 0011 | [Detector benchmark spike](0011-detector-benchmark.md) (draft) |

- **Next: testing on the real robot and collecting data to learn from** (Alex, 2026-12-21). Needs the robot back on USB-C and the dead track found first. Family recordings stay on the robot, never in the repo.

## Ideas (not yet planned)

- **0012 World model** (map, object memory, place memory), designed from the 0011 results.
- **0013 Behaviours**: follow Alex, move away from his son, ignore the dog. Safety rules in the 0011 log. These become modules in the 0014 agent loop.

- **3D model of the robot** for kinematics and visualisation (Alex, 2026-12-21). Likely a URDF-style description (chassis, tracks, camera bracket, servo joints) generated from `robot.toml` and measured dimensions, rendered in the UI (three.js) and usable for kinematics. Becomes a plan after milestone 1.
