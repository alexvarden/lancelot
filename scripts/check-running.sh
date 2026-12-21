#!/bin/sh
# RUNNING.md must exist and keep its required sections (dev-runbook skill).
# Usage: scripts/check-running.sh [repo root]
set -e
f="${1:-.}/RUNNING.md"
if [ ! -f "$f" ]; then
  echo "RUNNING.md missing: write it from the dev-runbook template" >&2
  exit 1
fi
missing=0
for s in "Last verified:" "## Quick start" "## Commands" "## Seed data" "## Step-in points" "## Checking it works"; do
  if ! grep -qF "$s" "$f"; then echo "RUNNING.md: missing '$s'" >&2; missing=1; fi
done
if grep -qE 'YYYY-MM-DD|<Project>' "$f"; then
  echo "RUNNING.md: template placeholders left in" >&2; missing=1
fi
[ "$missing" -eq 0 ] && echo "RUNNING.md check passed"
exit "$missing"
