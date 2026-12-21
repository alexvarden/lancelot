# CLAUDE.md — Lancelot

Type: Service / API + Web app (with hardware) · Stage: Prototype

Lancelot turns an Adeept RaspTank (green Motor HAT V2, Raspberry Pi 4) into an open platform for AI
and robotics experiments. The robot serves a web UI and API for driving and video. Experiments run
as scripts on the Mac (or the Pi) against that API. **How to run it, and step in at any stage:
`RUNNING.md`.** Keep it current in the same change as any command (`dev-runbook`). The design doc
is the source of truth for *what* we build: `docs/design.md`. This file is the source of truth for
*how*. Rules apply to anyone working here, human or agent.

## Workflow: plan → approve → (prototype → approve) → build → verify → close out

1. Every piece of work starts as `docs/plans/NNNN-slug.md` (skill `dev-plan`), listed on the board
   in `docs/plans/README.md`. Typo-level fixes are exempt.
2. No code before Alex approves the plan.
3. New UI and new agent behaviour get a prototype first, recorded in `docs/prototypes/`.
4. Build on `plan/NNNN-slug`. Tick tasks as you go.
5. Verify (`dev-verify`), then close out (`dev-close-out`): status, ADRs, docs, journal.

## Logs we keep

- **Decisions:** `docs/decisions/NNNN-title.md`, one per real choice, indexed.
- **Journal:** `docs/journal/YYYY-MM.md`, append-only, a dated entry per working session.

## Architecture rules

1. **Safety lives on the robot, always.** Every motion command passes through `SafetyGovernor`
   (deadman, lease, e-stop, limits). No client, script or future AI step talks to the hardware
   layer directly. The governor is pure logic (an import contract forbids hardware and server
   imports in it).
2. **`robot.toml` is the source of truth for what is fitted.** A part not listed is not fitted.
   The server, API and UI show only listed parts. Never hard-code a part's presence.
3. **`packages/protocol` is the only contract.** The UI's TypeScript types are generated from it
   (`make gen`; CI fails on stale output). `protocol` imports nothing of ours; `client` never
   imports `robot` (import-linter).
4. **Only `hal/real` touches GPIO or I2C; only mediamtx touches the camera.**
5. **Every hardware part has a fake.** `make dev` and CI run the whole stack with no robot.

## Code

Follow `dev-code-standards` and `dev-frontend`. Project specifics:
- Python 3.13 (the Pi's system Python on Raspberry Pi OS trixie), uv workspace under `packages/`.
- Web UI: Vite + TypeScript + Preact in `apps/web` (pnpm). TypeScript is pinned to 6 because
  typescript-eslint does not support TypeScript 7 yet.
- Pins and channels come from `robot.toml`, never from constants in code. Adeept's code in
  `reference/` (git-ignored) is a hint, not a spec: its motor direction labels are inconsistent.

## Hardware

- `ssh lancelot@lancelot.local` (key auth). Pi 4, 4 GB, Raspberry Pi OS Lite 64-bit (trixie).
- Motors and servos need the 18650 batteries and the HAT switch on. USB power is for software only.
- Any test that moves the robot: tracks off the ground, low speed, and say so before running it.

## Commands

    make install    dependencies and git hooks
    make dev        whole stack on the Mac: fake hardware + test-pattern video, http://127.0.0.1:5173
    make ci         the full gate (pre-push and GitHub Actions run this)
    make gen        regenerate the UI's types from packages/protocol
    make help       everything else

## CI

Gates and thresholds as in `dev-ci`: pre-commit fast, commit-msg attribution check, pre-push
full gate, GitHub Actions the same target. Never bypass with `--no-verify`; fix the gate in a plan.

## Git

- Branch per plan (`plan/NNNN-slug`, or `feat/`, `fix/`, `chore/`). Never commit to `main`.
- Conventional commits naming the plan: `feat(robot): add deadman (plan 0001)`; the body says why.
- Commits are authored by Alex alone. No AI co-author trailers or "generated with" lines.
- Only commit or push when Alex asks. Never merge PRs.
