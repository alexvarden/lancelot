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
| Ultrasonic | Front, below the camera | HC-SR04, trigger 11 / echo 8, confirmed by `make scan-sensors`; our own driver reads ±1 cm with no dropouts |
| Line tracker | Under the front | Board present (Alex) but no sensor changed over a dark surface during the scan: recorded as not fitted |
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

## Video (plan 0004, 2026-12-21)

Webcam MJPEG 1280×720 → ffmpeg (MJPEG decode on the CPU, H.264 on the Pi 4's hardware encoder
`h264_v4l2m2m`, 2 Mbit/s, 1 s keyframes) → mediamtx v1.22.1 → WebRTC (WHEP) to the browser.

| Measure | Result | How |
|---|---|---|
| Frame rate at a client | 28.5 fps (428 frames in 15 s over RTSP); 30 fps in Chrome | `ffmpeg -c copy -f null` on the robot; `getVideoPlaybackQuality()` |
| Dropped in Chrome | 4% steady (36 of 900 over 30 s); 81 of the first 269 while starting | `getVideoPlaybackQuality()` |
| Glass-to-glass latency | **298 ms median (297–298, 5 samples)** after tuning; 398 ms (397–399) before | webcam pointed at the page's millisecond clock; page clock minus the clock seen in the video |
| CPU (% of one of 4 cores) | ffmpeg 56%, mediamtx 6%, robot server 3% | `pidstat` over 30 s |
| SoC temperature | 57.4 °C after 7½ min streaming | `vcgencmd measure_temp` |

Latency tuning: the browser's jitter buffer target set to 0 (`jitterBufferTarget`), and ffmpeg's
input buffering off (`-fflags nobuffer -flags low_delay`). Both changed together: about 100 ms
saved. Further options if needed: hardware MJPEG decode (`mjpeg_v4l2m2m`, also cuts the 56% CPU),
640×480.

## Power

`vcgencmd get_throttled` read `0x50000` after the first driving session: the Pi had been
under-voltage and throttled since boot (not at the moment of reading). Check the USB-C supply
(5.1 V, 3 A) and whether the HAT feeds the Pi from the batteries under motor load.

## SD card use (plan 0009)

Driving sessions are saved to `~/lancelot/logs/YYYY-MM-DD/HHMMSS.jsonl.gz`, one per time someone
takes control. Writes are batched every 5 seconds. First real session (2026-12-21, 32 s): 6.5 KB,
so about 12 KB a minute, or 0.7 MB an hour of driving. Retention keeps 30 days and at most 2 GB.

## Sensors and obstacle stop (plan 0007)

- gpiozero's `DistanceSensor` (read-only check): hand tracked at 25–78 cm, but single readings
  dropped to ~243 cm dozens of times a minute, and it repeats its last value when echoes stop.
- Our driver (`hal/real/range.py`, edge timestamps): 20 readings 51.7–56.1 cm, no dropouts.
- Obstacle stop: forward blocked under 15 cm (nearest reading over 0.5 s) or after 1 s with no
  reading. Alex's test passed on the robot. ADR 0009.
