# Hardware

What is fitted to Lancelot, as found by `make scan` on 2026-12-21. The live source of truth is
`~/lancelot/robot.toml` on the robot (git-ignored); this page is the record.

![Lancelot from above, 2026-12-21: tracked chassis, webcam on the tilt bracket at the front](hardware/robot-top-2026-12.jpg)

## Board and power

| Part | Detail |
|---|---|
| Computer | Raspberry Pi 4 Model B Rev 1.5, 4 GB, Raspberry Pi OS Lite 64-bit (Debian 13 trixie) |
| HAT | Adeept Motor HAT V2 (green): L298 motor driver, PCA9685 servo board |
| Power | 2 × 18650 (Adeept 2000 mAh) in the holder under the chassis, HAT switch. USB-C to the Pi for software work only. |
| I2C | `0x40` PCA9685 (answers even on USB power), `0x70` its all-call address. No OLED. |

## Fitted parts

| Part | How it's connected | From the scan |
|---|---|---|
| Left track | L298 channel B | enable 17, forward 27, backward 18 |
| Right track | L298 channel A | enable 4, forward 15, backward 14 |
| Camera tilt | PCA9685 channel 11 | `camera_tilt`, 5–80°, centre 40°, **inverted** (higher degrees tilt down) |
| Webcam | USB, behind a VIA Labs hub | Sunplus "Full HD webcam" (1bcf:2284) at `/dev/video0`, MJPEG up to 1920×1080 @ 30 fps, YUYV 640×480 @ 30 |
| Ultrasonic | Front, below the camera | Not scanned yet (plan 0007) |
| Arm, gripper, pan servo | Not fitted | Channels 0–10 and 12–15 moved nothing |

Adeept's code labels both motors' directions the other way round from what the scan found. Never
take pins from Adeept's code; re-run `make scan` after any rewiring.

## Scan notes

- The tilt servo runs backwards for this joint: Alex marked the lowest view at 80° and the highest at
  5°. The scan now saves that as `inverted = true`; for this first scan it was added by hand (the
  untouched file is `robot.toml.scan-2026-12-21` on the robot).
- `robot.toml` as of 2026-12-21:

```toml
[drive]
left = { enable = 17, forward = 27, backward = 18 }
right = { enable = 4, forward = 15, backward = 14 }
pwm_hz = 1000
max_speed = 0.6

[servos]
i2c_bus = 1
address = 0x40
frequency_hz = 50

[[servos.joints]]
name = "camera_tilt"
channel = 11
min_deg = 5.0
max_deg = 80.0
centre_deg = 40.0
inverted = true

[camera]
device = "/dev/video0"
path = "cam"
```
