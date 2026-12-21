#!/usr/bin/env bash
# Reject AI authorship or co-authorship. See CLAUDE.md (Git).
#
# Two callers, one implementation:
#   check-attribution.sh <path-to-commit-msg>   (git commit-msg hook)
#   check-attribution.sh --range <git-range>    (CI, across a PR)
set -euo pipefail

PATTERN='(co-authored-by:.*(claude|anthropic|copilot|chatgpt|gpt-|openai|cursor|codeium|gemini|devin|bot@))|(generated with \[?(claude|cursor|copilot))|(🤖 generated)'

fail() {
  echo "REJECTED — AI attribution found:" >&2
  echo "$1" >&2
  echo >&2
  echo "Commits in this repo are authored by a human alone. Remove the line and retry." >&2
  echo "See CLAUDE.md (Git)." >&2
  exit 1
}

if [ "${1:-}" = "--range" ]; then
  range="${2:?usage: check-attribution.sh --range <git-range>}"
  # Author and committer identity, plus the full message body, for every commit.
  hits=$(git log --format='%H%n%an <%ae>%n%cn <%ce>%n%B' "$range" | grep -iE "$PATTERN" || true)
  [ -n "$hits" ] && fail "$hits"
  echo "OK — no AI attribution in $range"
else
  msg_file="${1:?usage: check-attribution.sh <commit-msg-file>}"
  hits=$(grep -iE "$PATTERN" "$msg_file" || true)
  [ -n "$hits" ] && fail "$hits"
fi
exit 0
