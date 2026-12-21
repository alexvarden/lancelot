# lancelot_robot.hal.real

The only code that touches GPIO or I2C. Robot only.

- `l298.py`: `L298Drive`, the two tracks through gpiozero `Motor` (PWM on the direction pins,
  enable held high). Forward/backward pins per track come from the scan.
- `pca9685.py`: our own PCA9685 driver (frequency, pulse width, full-off) and `PCA9685Servos`
  (joints by name, degrees → pulse via each joint's calibrated range).
- `__init__.py`: `build_real_hardware(config)`. gpiozero and smbus2 come from apt through the
  venv's system site-packages and are imported only here, on demand.
