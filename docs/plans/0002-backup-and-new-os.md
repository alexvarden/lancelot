# 0002 — Backup and new OS

Status: done
Created: 2026-12-21
Prototype: none
Branch: plan/0002-backup-and-new-os

## Goal

The original SD card is safely imaged and verified in two places. The robot boots a fresh
Raspberry Pi OS Lite 64-bit (Bookworm) as `lancelot`, joins the home Wi-Fi, and accepts SSH by key
from the Mac.

## Scope

- In:
  - Image the original card on the Mac: `diskutil list` to identify it, then
    `dd if=/dev/rdiskN bs=4m | zstd`. Before any command touches a disk, Alex confirms which disk
    it is.
  - SHA-256 checksum, a restore README, `~/RaspTank-backups/` plus a second copy where Alex
    chooses. Verify by decompressing and comparing checksums.
  - Before imaging, record facts from the old card's boot partition: `config.txt`, the model, and
    the reset log.
  - Flash the spare card with Raspberry Pi Imager: Lite 64-bit Bookworm, hostname `lancelot`, user
    `lancelot`, the Mac's `~/.ssh/id_ed25519.pub`, home Wi-Fi, locale and timezone.
  - First boot: SSH in; record RAM, OS, kernel and the camera detection; check `lancelot.local`
    resolves.
  - Update the RaspTank CLAUDE.md "Current setup" and `docs/hardware.md`.
- Out:
  - Provisioning packages and the hardware scan → 0003.
  - Any changes to the original card. It's read-only from here on.

## Boundaries

- Owns: `scripts/backup/`, `docs/hardware.md` (first version), `~/RaspTank-backups/`.
- Interfaces: none.
- Depends on: none. It can run alongside 0001, but its scripts land in the repo once 0001 has made
  it.
- Integrator requests: none.

## Approach

- `dd` over the raw device (`rdisk`) is fast on macOS, and the image restores with Imager or `dd`.
  Alternative: Imager's own backup isn't available on the Mac, so `dd` it is.
- The image is the whole card, compressed. A 32 GB card with about 5 GB in use compresses to
  roughly 2–4 GB with zstd.
- The Wi-Fi name and password go into Imager only. They are never stored in the repo.

## Tasks

- [ ] Alex: power off the Pi, take out the card and put it in the Mac
- [ ] Read the boot partition facts and write them to `docs/hardware.md`
- [ ] `scripts/backup/image-card.sh` (asks for the disk and confirms) and `verify-image.sh`
- [ ] Image, checksum, verify, store the second copy, write the restore README
- [ ] Alex: flash the spare card with Imager using the settings listed above (I'll give the exact
      settings)
- [ ] Boot, SSH by key, record RAM, OS, kernel and camera
- [ ] Update CLAUDE.md files and the journal

## Acceptance criteria

- [ ] `~/RaspTank-backups/` holds the `.img.zst`, its `.sha256` and a `RESTORE.md`. The
      decompressed image's checksum matches the recorded one. The second copy exists, with the
      same checksum.
- [ ] `ssh lancelot@lancelot.local 'hostname; uname -m; free -h'` prints `lancelot`, `aarch64` and the
      RAM.
- [ ] The original card is labelled and stored.

## Evals affected

None.

## Docs to update

`~/RaspTank/CLAUDE.md` (current setup), `docs/hardware.md`, RUNNING.md (backup and restore
section), journal.

## Log

- 2026-12-21: Drafted.
- 2026-12-21: Alex: "0001 and 0002 approved."
- 2026-12-21: Scope cut. Alex: "lets not put to much work into the backup as we can restore from the orginal image." No dd image. Saved config.txt, cmdline.txt, issue.txt and reset-log.txt from the old card to `~/RaspTank-backups/original-card-boot/`. Old card: 128 GB, Raspberry Pi reference 2023-12-05 (stage4, full desktop), I2C on, legacy camera (`start_x=1`), `gpu_mem=128`.
- 2026-12-21: Alex chose to reflash the original 128 GB card ("b"), not a spare. Restore path for the old setup: flash the stock 2023-12-05 image and repeat the user rename (see saved `reset-log.txt`).
- 2026-12-21: Alex: "username is lancelot". SSH is `lancelot@lancelot.local`.
- 2026-12-21: First boot. SSH by key as `lancelot@lancelot.local` worked about 100 s after power-on, over Wi-Fi at 192.168.1.198. Facts: Raspberry Pi 4 Model B Rev 1.5, 3.7 GiB RAM (4 GB model), **Debian 13 (trixie)**, kernel 6.18.65+rpt-rpi-v8 aarch64, Python 3.13.5, 117 GB root with 2% used, `throttled=0x0`. Imager's current "Raspberry Pi OS Lite (64-bit)" is trixie, not the Bookworm the design names; flagged to Alex. `rpicam-hello --list-cameras` reports "No cameras available!" and `/dev/i2c*` is absent (I2C not enabled yet). Both are for 0003.
- 2026-12-21: Alex: "2) trixie" (keep trixie) and "3) camera should be a usb webcam that is plugged in". Found: Sunplus "Full HD webcam" (1bcf:2284) on `/dev/video0`, MJPEG up to 1920x1080 @ 30 fps, YUYV 640x480 @ 30. Design decisions 1 and 12, the video section and ADR 0004 updated.
