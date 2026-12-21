#!/usr/bin/env bash
# On-robot smoke test (`make smoke`). Nothing moves: the server only starts its drivers, which
# stop the motors and relax the servos.
set -uo pipefail
cd ~/lancelot
FAIL=0
check() { if eval "$2" >/dev/null 2>&1; then echo "ok    $1"; else echo "FAIL  $1"; FAIL=1; fi; }

check "I2C bus present (/dev/i2c-1)" "test -e /dev/i2c-1"
check "servo board answers at 0x40 (needs batteries + HAT switch)" "/usr/sbin/i2cdetect -y 1 0x40 0x40 | grep -q '40'"
check "webcam present" "grep -qv -e bcm2835 -e rpi- /sys/class/video4linux/video*/name"
check "robot.toml present (run make scan)" "test -f robot.toml"

if [ -f robot.toml ]; then
  LANCELOT_HARDWARE=real LANCELOT_CONFIG_PATH=robot.toml LANCELOT_PORT=8001 \
    .venv/bin/lancelot-robot >/tmp/lancelot-smoke.log 2>&1 &
  PID=$!
  for _ in $(seq 1 40); do curl -sf http://127.0.0.1:8001/api/health >/dev/null && break; sleep 0.25; done
  check "server starts with real hardware" "curl -sf http://127.0.0.1:8001/api/health"
  check "inventory matches robot.toml" ".venv/bin/python - <<'PY'
import json, urllib.request
from pathlib import Path
from lancelot_protocol.inventory import inventory_from_config
from lancelot_robot.settings import load_robot_config
live = json.load(urllib.request.urlopen('http://127.0.0.1:8001/api/inventory'))
expected = json.loads(inventory_from_config(load_robot_config(Path('robot.toml'))).model_dump_json())
raise SystemExit(0 if live == expected else 1)
PY"
  kill "$PID" 2>/dev/null; wait "$PID" 2>/dev/null
fi
[ "$FAIL" -eq 0 ] && echo "smoke passed" || { echo "smoke FAILED (server log: /tmp/lancelot-smoke.log)"; exit 1; }
