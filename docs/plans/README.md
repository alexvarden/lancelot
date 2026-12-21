# Plans

| # | Plan | Status | Prototype |
|---|---|---|---|
| 0001 | [Foundations](0001-foundations.md) | done (PR #1) | none |
| 0002 | [Backup and new OS](0002-backup-and-new-os.md) | done | none |
| 0003 | [Provision, hardware scan and drivers](0003-provision-scan-drivers.md) | done | none |
| 0004 | [Video from the robot, and API hardening](0004-robot-video-and-api-hardening.md) | approved | none |

## Upcoming

| # | Plan |
|---|---|
| 0005 | Web UI: prototype, then build (milestone 1) |
| 0006 | Deploy loop and autostart |
| 0007 | Fast follow: sensors |
| 0008 | Stretch: Python client and examples |

## Ideas (not yet planned)

- **3D model of the robot** for kinematics and visualisation (Alex, 2026-12-21). Likely a URDF-style description (chassis, tracks, camera bracket, servo joints) generated from `robot.toml` and measured dimensions, rendered in the UI (three.js) and usable for kinematics. Becomes a plan after milestone 1.
