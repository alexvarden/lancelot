# 0007 — Sensors and obstacle stop

Status: done
Created: 2026-12-21
Prototype: none for the robot side. The control-screen additions (distance readout, line dots,
the obstacle alert) are added to the approved prototype's states for Alex to see first.
Branch: plan/0007-sensors

## Goal

The robot knows how far away the thing in front of it is, and won't drive into it. The ultrasonic
reading shows on the control screen and in the history, and the governor blocks forward motion
when something is closer than a set distance. If the line tracker is fitted, its three readings
show too.

## What we found (2026-12-21, read-only check)

- **Ultrasonic** (trigger GPIO 11, echo GPIO 8): works. 243 cm steady with nothing near. With
  Alex's hand: 25–36 cm close, 68–78 cm further. But it **often drops back to ~243 cm for a single
  reading** (missed echoes), several times a second. A dropout reads as "far", which is the unsafe
  direction for a stop.
- **Line tracker** (GPIO 20/16/19): read `111` the whole time, never changing. Either not fitted
  or not seeing a line. The scan decides.

## Scope

- In:
  - **Config:** `[range]` (trigger, echo, `max_distance_m` = 2.5) and `[line]` (three pins and
    which level means "line seen"), both optional. `[safety] obstacle_stop_m` (default 0.15; set to
    0 to turn the stop off).
  - **Drivers** (`hal/real`):
    - range: gpiozero `DistanceSensor`, which measures continuously in its own thread; we read it
      each control tick
    - line: three `DigitalInputDevice`s

    Interfaces and fakes for both. The fake range sensor can be scripted (distance over time,
    dropouts) so the stop is testable.
  - **Filtering** (pure, tested with recorded readings):
    - the obstacle rule uses the **minimum over the last 0.5 s**, so one missed echo can't release
      the stop
    - the display uses the median of the last 5 readings, which hides dropouts without lagging
  - **Obstacle stop in the governor**, alongside the deadman, applied every control tick (not
    only when a command arrives):
    - motion is split into forward and turn; when something is closer than `obstacle_stop_m`,
      forward is clamped to ≤ 0
    - reversing and turning on the spot still work, so you can back away
    - an `obstacle_stop` event fires when it starts and when it clears; telemetry carries
      `obstacle: true` while it blocks
    - **no reading at all** (sensor unplugged, or no echo for 1 s) also blocks forward, with its
      own reason. It fails safe. `obstacle_stop_m = 0` turns the whole rule off.
  - **Telemetry:** `range{distance_m}`, `line{left, middle, right}` and `obstacle`. These become
    history channels on their own; the history page gets titles for the "range" and "line" groups.
  - **Control screen** (prototype states first):
    - a distance readout by the video: calm, amber under 40 cm, red at the stop distance
    - an alert while forward is blocked ("Obstacle 12 cm ahead: forward blocked")
    - three dots for the line sensor when it's fitted
    - rows in the telemetry panel
  - **Scan steps:**
    - range: "hold your hand about 20 cm in front"; check the reading is 10–40 cm
    - line: "slide something dark under the left, then middle, then right sensor"; record the pins
      and which level means "line". If nothing changes, the line tracker isn't fitted.
  - **Tests:**
    - governor: blocks forward, allows reverse and spin, releases after the window, fails safe on
      no reading, can be turned off
    - filter: dropouts can't release the stop, using the real readings above as a fixture
    - e2e: the obstacle alert state
- Out:
  - Obstacle *avoidance*: steering around things, or wandering. That's autonomy, and Alex said
    not yet.
  - Line following → later.
  - A rear sensor: none fitted. The stop only protects the front, in a narrow cone.

## Boundaries

- Owns:
  - `hal/real/range.py`, `hal/real/line.py`, and their fakes
  - `safety.py` (obstacle rule)
  - `sensors.py` (filters)
  - scan steps for range and line
  - UI components and fixtures for distance and line
  - `config` / `messages` additions
- Interfaces:
  - `RangeConfig`, `LineConfig` and `SafetyConfig.obstacle_stop_m`
  - `Telemetry.range`, `.line` and `.obstacle`
  - event codes `obstacle_stop`, `obstacle_clear`, `range_unknown`
- Depends on: 0005 (UI), 0009 (history picks the new channels up).
- Integrator requests: none.

## Approach

- **Fail safe, in the governor.** The stop sits with the deadman and the lease, so every client
  (page, scripts, a future agent) gets it, and it's tested as pure logic with a fake clock.
- **Minimum, not median, for the stop.** The real readings show single-sample dropouts to about
  243 cm. The nearest reading over 0.5 s is conservative: the stop releases half a second after
  the obstacle goes, which is fine at these speeds.
- **Software timing is good enough.** gpiozero warns that without pigpio, timing is in software,
  so accuracy is about ±1 cm. pigpio isn't packaged for trixie, and a 15 cm stop doesn't need
  better.
- **Decisions to record as ADRs:** the obstacle stop and its fail-safe default.

## Tasks

- [x] Config, telemetry and event additions; regenerate UI types
- [x] Range and line drivers + fakes (scriptable range)
- [x] Filters (min window, median) with tests on the real readings
- [x] Obstacle rule in the governor + tests; ADR
- [x] Scan steps for range and line; run with Alex; update `robot.toml` and `docs/hardware.md`
- [x] UI: distance and obstacle rows in the status panel plus the obstacle alert (the full
      readout and line dots move to 0010 drive mode)
- [x] History groups for range and line
- [x] Docs: RUNNING.md, hardware.md, journal

## Acceptance criteria

- [x] On the robot (tracks off the ground, then on the floor at low speed), as Alex observes:
      - driving forward towards a hand or a box, the tracks stop at about 15 cm
      - reversing and spinning still work
      - the screen shows the distance and "forward blocked"
- [x] Unplugging the ultrasonic (or covering it so no echo returns) blocks forward and says why.
- [x] The distance shows on the control screen and as a graph in the history.
- [x] The line tracker is either working (three dots change over tape) or recorded as not fitted
      by the scan.
- [x] Unit tests cover the governor cases above and the dropout filter (the real readings as a
      fixture). `make ci` passes, including e2e.

## Evals affected

None.

## Docs to update

`docs/hardware.md` (sensor results), RUNNING.md, DESIGN.md (distance readout), ADRs (obstacle
stop), journal.

## Log

- 2026-12-21: Read-only check (results above). Alex: "done, write the 0007 plan with the obstacle
  stop".
- 2026-12-21: Alex: "1) yes" (approved: 15 cm stop, fail safe on no reading). Line tracker: "yes" it is fitted, and the robot was not over a line during the check ("it's not a line piece of paper"), so `111` means no line seen; the scan will map pins and polarity over tape.
- 2026-12-21: Alex: "add a read out to the history for all sensors". History page: titled groups for the ultrasonic ("Distance ahead") and line sensors, a "Now" readout of the latest value of every channel (so every sensor, including future ones), and sensor data in the prototype fixture. Non-alarm flags (line sensors) use series colours; only power and stop groups use danger/warn.
- 2026-12-21: `make scan-sensors` by Alex: ultrasonic fitted (11/8); line tracker not confirmed (no sensor changed), recorded as not fitted; tracks and tilt kept. Server restarted with the stop live: 53.7 cm ahead, obstacle none. Added "Distance ahead" and "Obstacle stop" rows to the status panel and an obstacle alert, so the stop can be tested before drive mode (0010).
- 2026-12-21: Alex: "stop test passed". Done. Line tracker recorded as not fitted (no sensor changed during the scan); re-check with `make scan-sensors` if the cable or sensitivity is adjusted.
