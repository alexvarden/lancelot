# Plans

| # | Plan | Status | Prototype |
|---|---|---|---|
| 0001 | [Foundations](0001-foundations.md) | done (PR #1) | none |
| 0002 | [Backup and new OS](0002-backup-and-new-os.md) | done | none |
| 0003 | [Provision, hardware scan and drivers](0003-provision-scan-drivers.md) | done | none |
| 0004 | [Video from the robot, and API hardening](0004-robot-video-and-api-hardening.md) | approved | none |
| 0005 | [Control UI](0005-control-ui.md) | in-progress | required → [0001](../prototypes/0001-control-ui.md) |

## Upcoming

| # | Plan |
|---|---|
| 0006 | Deploy loop and autostart |
| 0008 | Stretch: Python client and examples |
| 0007 | [Sensors and obstacle stop](0007-sensors-and-obstacle-stop.md) (approved) |
| 0009 | [Telemetry history and session logs](0009-telemetry-history.md) (done) |

## Ideas (not yet planned)

- **3D model of the robot** for kinematics and visualisation (Alex, 2026-12-21). Likely a URDF-style description (chassis, tracks, camera bracket, servo joints) generated from `robot.toml` and measured dimensions, rendered in the UI (three.js) and usable for kinematics. Becomes a plan after milestone 1.
