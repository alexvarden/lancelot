# 0004 — Video over WebRTC through mediamtx

Status: accepted
Date: 2026-12-21
Plan: docs/plans/0001-foundations.md (dev side); confirmed on the robot in plan 0004

## Context

Alex chose WebRTC for video ("5) lets do webRTC"). The camera is a USB webcam (Sunplus "Full HD
webcam") that sends MJPEG up to 1080p30 and has no H.264 of its own. The Pi 4 has a hardware H.264
encoder; software encoding is heavy on its CPU.

## Decision

mediamtx runs as its own service. It starts ffmpeg, which reads the webcam's MJPEG and encodes
H.264 on the Pi's hardware encoder (`h264_v4l2m2m`), publishing to the `cam` path. mediamtx
serves WebRTC (WHEP) to browsers and RTSP to scripts. Control stays on the robot app's WebSocket.
In dev, mediamtx on the Mac plays an ffmpeg test pattern on the same `cam` path.

## Alternatives

ffmpeg with `libx264` at a lower resolution, if the hardware encoder misbehaves on trixie.
aiortc inside the robot app: one process and frames in Python, but software H.264. mediamtx's
`rpiCamera` source: only for ribbon cameras, so not usable with this webcam. MJPEG: simplest, but Alex chose
WebRTC.

## Consequences

Python reads frames over RTSP, not directly. Two services to deploy. Stays `proposed` until plan
0004 shows real-camera video with measured latency.

## Outcome (2026-12-21)

Accepted after plan 0004: the hardware encoder works on trixie. 1280×720 at about 30 fps, 298 ms
glass-to-glass after tuning, ffmpeg 56% of one core (spent on MJPEG decoding). The libx264 fallback
was not needed.
