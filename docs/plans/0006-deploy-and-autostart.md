# 0006 — Deploy loop and autostart

Status: done
Created: 2026-12-21
Prototype: none
Branch: plan/0006-deploy-autostart

## Goal

The robot comes up by itself: after a power cut or reboot, the video and the robot server start
on their own, and restart if they crash. `make deploy` gets new code from the Mac onto the robot,
running, in one command.

## Scope

- In:
  - **Two systemd units in the repo** (`deploy/systemd/`):
    - `lancelot-video`: generates `mediamtx.yml` from `robot.toml`, then runs mediamtx
    - `lancelot-robot`: the server, on real hardware, with session logs

    Both run as `lancelot`, start at boot, and restart on failure after 2 s. The robot unit stops
    with SIGTERM, so the server's shutdown path stops the motors and relaxes the servos.
  - **`make provision` installs and enables them** (idempotent), and stops the temporary units
    that `make video-start` / `robot-start` created before.
  - **`make deploy`:**
    - `make sync`: build, rsync, venv
    - restart both units
    - wait for `/api/health` and the WHEP endpoint
    - print the time it took
  - `make restart`, `make stop`, `make status`, and `make logs`, which now follows both units.
  - **Boot test:** reboot the robot and measure the time until the page, video and health check
    answer.
  - RUNNING.md updated: the robot section becomes "deploy and it runs".
- Out:
  - Over-the-air updates or rollback → not needed; `git` plus `make deploy` covers it.
  - Watchdog for a hung (not crashed) process → later, if it ever happens.

## Boundaries

- Owns:
  - `deploy/systemd/*`
  - `deploy/provision.sh` (units step)
  - Makefile robot targets
  - RUNNING.md robot section
- Interfaces: none.
- Depends on: 0004 (video), 0009 (sessions dir).
- Integrator requests: none.

## Approach

- **Plain systemd units, not Docker.** One small Pi, two processes, and journald for logs. The
  units live in the repo, so the robot's setup is reviewable.
- The video unit regenerates its config on every start, so a `robot.toml` change applies after a
  restart.
- The robot unit doesn't depend on the video unit: driving works without video.

## Tasks

- [x] Units in `deploy/systemd/`; provision installs and enables them; temporary units cleaned up
- [x] `make deploy` (with timing), `restart`, `stop`, `status`, `logs`
- [x] Boot test: reboot, measure time to page, health and video
- [x] Crash test: kill the robot server; it's back within a few seconds, motors stopped meanwhile
- [x] RUNNING.md, journal

## Acceptance criteria

- [x] After `sudo reboot`, http://lancelot.local:8000 serves the page, `/api/health` answers and
      video plays, with no command run. Time measured.
- [x] Killing the server process (`kill -9`) brings it back within 5 s (measured).
- [x] `make deploy` from the Mac leaves the new code running. Time measured.
- [x] `make ci` passes.

## Evals affected

None.

## Docs to update

RUNNING.md (robot section), journal.

## Log

- 2026-12-21: Alex: "ok lets do 0006" (after the robot lost its services on a reboot). Scope as in
  the approved design's plan list ("Deploy loop and autostart").
- 2026-12-21: Built and measured.
  - Units installed by provision and enabled.
  - `make deploy`: answering 3 s after the restart.
  - `kill -9` of the server: back in 4.2 s.
  - Reboot: page, health and video 33 s after the reboot command, no commands run (1987 kbit/s, distance read).
- 2026-12-21: Safety finding from the crash test: GPIO outputs stay at their last level when a process dies, and gpiozero leaves pins floating on release. So a crash mid-drive would leave the tracks running. Added `lancelot-motors-off` (pinctrl, output driven low) as `ExecStopPost=+`, verified with spare pins and with the real service (ADR 0010). Serial console turned off in provision (GPIO 14/15 are motor pins).
