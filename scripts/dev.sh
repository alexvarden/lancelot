#!/usr/bin/env bash
# `make dev`: the whole stack on the Mac. Fake hardware, test-pattern video, Vite with hot reload.
set -euo pipefail
cd "$(dirname "$0")/.."
trap 'kill 0' EXIT
./scripts/dev-video.sh &
LANCELOT_CONFIG_PATH=config/robot.dev.toml LANCELOT_HARDWARE=fake \
  uv run lancelot-robot &
pnpm --dir apps/web dev --host 127.0.0.1 --port 5173 --strictPort &
wait
