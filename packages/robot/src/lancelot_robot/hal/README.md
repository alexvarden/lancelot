# lancelot_robot.hal

Hardware interfaces (`ports.py`: `DriveMotors`, `ServoController`, `Hardware`) and their
implementations. `fake.py` records every call with a timestamp for tests and `make dev`. Real
drivers (`real/`, plan 0003) are the only code allowed to touch GPIO or I2C.
