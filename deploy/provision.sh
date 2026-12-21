#!/usr/bin/env bash
# One-off robot setup on a fresh Raspberry Pi OS Lite (trixie) card. Run on the Pi as root:
#   sudo bash ~/lancelot/deploy/provision.sh
# Idempotent: re-running changes nothing that is already set. Prints whether a reboot is needed.
set -euo pipefail
USER_NAME="${SUDO_USER:-lancelot}"
REBOOT=no
MEDIAMTX_VERSION=v1.22.1

echo "== packages"
# lgpio, smbus2, gpiozero and v4l-utils ship with the image; listed so a re-flash is covered.
apt-get install -y -qq i2c-tools python3-lgpio python3-smbus2 python3-gpiozero v4l-utils rsync pipx ffmpeg sysstat >/dev/null
echo "ok"

echo "== I2C"
if [ "$(raspi-config nonint get_i2c)" != "0" ]; then
  raspi-config nonint do_i2c 0
  REBOOT=yes
  echo "enabled (reboot needed)"
else
  echo "already on"
fi

echo "== serial console off (GPIO 14/15 are motor pins)"
# Boot text on the serial console would come out of GPIO 14, a motor pin (plan 0006).
if [ "$(raspi-config nonint get_serial_cons)" = "0" ]; then
  raspi-config nonint do_serial_cons 1
  REBOOT=yes
  echo "turned off (reboot needed)"
else
  echo "already off"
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

echo "== mediamtx $MEDIAMTX_VERSION"
# Official release tarball, pinned, checked against the release's own checksums file.
BIN_DIR="/home/$USER_NAME/lancelot/bin"
if [ "$("$BIN_DIR/mediamtx" --version 2>/dev/null)" != "$MEDIAMTX_VERSION" ]; then
  TMP=$(mktemp -d)
  BASE="https://github.com/bluenviron/mediamtx/releases/download/$MEDIAMTX_VERSION"
  TARBALL="mediamtx_${MEDIAMTX_VERSION}_linux_arm64.tar.gz"
  curl -fsSL -o "$TMP/$TARBALL" "$BASE/$TARBALL"
  curl -fsSL -o "$TMP/checksums.sha256" "$BASE/checksums.sha256"
  (cd "$TMP" && grep "[ *]$TARBALL\$" checksums.sha256 | sha256sum -c --quiet)
  install -d -o "$USER_NAME" -g "$USER_NAME" "$BIN_DIR"
  tar -xzf "$TMP/$TARBALL" -C "$TMP" mediamtx
  install -m 0755 -o "$USER_NAME" -g "$USER_NAME" "$TMP/mediamtx" "$BIN_DIR/mediamtx"
  rm -rf "$TMP"
fi
"$BIN_DIR/mediamtx" --version

echo "== services (start at boot, restart on failure)"
# The repo copy is the source of truth; make sync puts it on the robot first. Units are only
# enabled once the code and venv exist, so a fresh card doesn't start half-installed services.
UNITS="/home/$USER_NAME/lancelot/deploy/systemd"
if [ -d "$UNITS" ] && [ -x "/home/$USER_NAME/lancelot/.venv/bin/lancelot-robot" ]; then
  for unit in lancelot-video lancelot-robot; do
    # Stop a temporary unit of the same name from `make robot-start`/`video-start`, if running.
    if systemctl show -p FragmentPath "$unit" | grep -q "/run/systemd/transient/"; then
      systemctl stop "$unit" || true
    fi
    install -m 0644 "$UNITS/$unit.service" "/etc/systemd/system/$unit.service"
  done
  systemctl daemon-reload
  systemctl enable --now lancelot-video lancelot-robot >/dev/null 2>&1
  systemctl is-enabled lancelot-video lancelot-robot | paste -sd" " -
else
  echo "skipped until make sync has run"
fi

echo "== reboot needed: $REBOOT"
