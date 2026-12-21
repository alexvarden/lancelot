# lancelot_robot.scan

`lancelot-scan` (`make scan`): a guided walk through the hardware that writes `robot.toml`.

- `flow.py`: the steps (I2C, webcam, servo wiggle and naming, joint limits, track pulses), talking
  to the person through `ScanIO` and the robot through `ScanHardware`. Fully tested with scripted
  answers. Adeept's pins appear here as *candidates* only.
- `hardware.py`: `ScanHardware` on the real robot.
- `toml.py`: writes a `RobotConfig` back as TOML (round-trip tested).
- `__main__.py`: terminal entry point; shows a diff and writes only on `yes`.

Motion is gated: servos move only after "yes" to "nothing that could bind", ±10° around 90° at
about 30°/s; tracks pulse only after "yes" to "both tracks off the ground", at 30% for 0.5 s.
