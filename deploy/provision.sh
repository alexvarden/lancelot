#!/usr/bin/env bash
# One-off robot setup on a fresh Raspberry Pi OS Lite (trixie) card. Run on the Pi as root:
#   sudo bash ~/lancelot/deploy/provision.sh
# Idempotent: re-running changes nothing that is already set. Prints whether a reboot is needed.
set -euo pipefail
USER_NAME="${SUDO_USER:-lancelot}"
REBOOT=no

echo "== packages"
# lgpio, smbus2, gpiozero and v4l-utils ship with the image; listed so a re-flash is covered.
apt-get install -y -qq i2c-tools python3-lgpio python3-smbus2 python3-gpiozero v4l-utils rsync pipx >/dev/null
echo "ok"

echo "== I2C"
if [ "$(raspi-config nonint get_i2c)" != "0" ]; then
  raspi-config nonint do_i2c 0
  REBOOT=yes
  echo "enabled (reboot needed)"
else
  echo "already on"
fi

echo "== groups for $USER_NAME"
for group in gpio i2c video; do
  id -nG "$USER_NAME" | grep -qw "$group" || { usermod -aG "$group" "$USER_NAME"; REBOOT=yes; echo "added $group"; }
done
echo "ok"

echo "== passwordless sudo for $USER_NAME"
# Alex gave the agent full autonomy on the robot (2026-12-21). SSH is key-only, so this is
# reachable only with the Mac's key. Validated with visudo before it is installed.
SUDOERS=/etc/sudoers.d/010-lancelot-nopasswd
if [ ! -f "$SUDOERS" ]; then
  TMP=$(mktemp)
  echo "$USER_NAME ALL=(ALL) NOPASSWD: ALL" > "$TMP"
  visudo -cf "$TMP" >/dev/null
  install -m 0440 -o root -g root "$TMP" "$SUDOERS"
  rm -f "$TMP"
  echo "added $SUDOERS"
else
  echo "already set"
fi

echo "== uv for $USER_NAME"
# pipx installs uv from PyPI into the user's own space; no system Python packages are touched.
sudo -u "$USER_NAME" -H bash -lc 'command -v uv >/dev/null || ~/.local/bin/uv --version >/dev/null 2>&1 || pipx install uv >/dev/null'
sudo -u "$USER_NAME" -H bash -lc '~/.local/bin/uv --version'

echo "== reboot needed: $REBOOT"
