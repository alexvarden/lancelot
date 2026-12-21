#!/usr/bin/env bash
# Run mediamtx plus an ffmpeg test pattern, as a stand-in for the robot camera.
set -euo pipefail
cd "$(dirname "$0")/.."
mediamtx deploy/mediamtx.dev.yml &
MTX=$!
trap 'kill $MTX 2>/dev/null' EXIT
sleep 1
# Baseline H.264, no B-frames, 1 s keyframes: what browsers' WebRTC decoders accept everywhere.
ffmpeg -hide_banner -loglevel error -re \
  -f lavfi -i "testsrc2=size=640x480:rate=30" \
  -c:v libx264 -preset ultrafast -tune zerolatency -profile:v baseline -bf 0 -g 30 -pix_fmt yuv420p \
  -f rtsp rtsp://127.0.0.1:8554/cam
