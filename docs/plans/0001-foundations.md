# 0001 — Foundations

Status: done
Created: 2026-12-21
Prototype: none (the skeleton page is a dev harness, not the UI; the UI prototype is in 0005)
Branch: plan/0001-foundations

## Goal

A repo where `make dev` runs the whole Lancelot stack on the Mac with no robot: a FastAPI server on
a fake hardware layer, plus mediamtx serving a test pattern over WebRTC, viewed on a bare page.
`make ci` is green. Every later plan builds on this.

## Scope

- In:
  - `git init`, `.gitignore` (including `reference/`), the uv workspace and the pnpm app.
  - CLAUDE.md, AGENTS.md, RUNNING.md, and the docs tree (plans board, decisions, prototypes,
    journal, architecture).
  - `packages/protocol`: the `robot.toml` config model (each part optional), WebSocket messages and
    inventory, plus JSON Schema export to TypeScript types.
  - `packages/robot`:
    - config loader
    - hardware interfaces (`Drive`, `Servos`) with fake implementations
    - safety core: deadman, speed cap, servo clamps and slew, e-stop latch and control lease, as
      pure logic with unit tests
    - FastAPI skeleton: `/api/health`, `/api/inventory`, `/api/state`, `POST /api/estop`, and
      `WS /ws` carrying the 10 Hz telemetry and the commands
  - `deploy/mediamtx.dev.yml` with an ffmpeg test-pattern source, plus `make dev` to run it.
  - `apps/web`: a bare Vite + Preact page that plays WHEP video and shows live telemetry. It's a
    harness to prove the stack, not the real UI.
  - Gates (`dev-ci`), in warn mode for the Prototype stage:
    - Python: ruff, pyright strict, pytest
    - web: tsc, eslint, build
    - commit-msg check enforcing no AI attribution
    - GitHub Actions running `make ci`
  - ADRs: 0001 record decisions; 0002 type and stage; 0003 uv workspace + Preact; 0004 mediamtx for
    video (aiortc as fallback); 0005 robot.toml as the source of truth for fitted parts.
  - Copy Adeept's repo (at a pinned commit) and the PDFs into `reference/`, git-ignored.
- Out:
  - Real drivers and the hardware scan → 0003.
  - Real camera, real-video latency → 0004.
  - The actual control UI, its prototype and Playwright → 0005.
  - Provision, deploy and systemd → 0003 / 0006.
  - Sensors → 0007. Python client → 0008.

## Boundaries

- Owns: everything in `~/code/lancelot` (first plan).
- Interfaces:
  - the `robot.toml` schema
  - the WebSocket message set
  - `/api/inventory`
  - `make dev` and `make ci`
- Depends on: none.
- Integrator requests: none.

## Approach

- **Fake first:** the fake hardware layer records every command with a timestamp. Safety tests
  assert on that record, for example "no drive output 300 ms after the last command". The real
  drivers in 0003 implement the same interfaces.
- **Safety as pure logic:** a `SafetyGovernor` takes commands and a clock and returns
  hardware-layer calls. There's no I/O in it, so it's tested with a fake clock.
- **One source of types:** Pydantic models in `protocol` export JSON Schema, and
  `json-schema-to-typescript` turns that into `apps/web/src/gen/`. A CI check fails if the
  generated types are stale.
- **Dev video:** a mediamtx binary on the Mac (Homebrew, or a pinned download script), with ffmpeg
  publishing `testsrc` over RTSP to a `cam` path. The page plays it with WHEP. This proves the
  browser side of WebRTC before the robot is ready.
- **Alternatives considered:**
  - Separate repos for the robot and the UI: rejected, because one contract is easier to keep in
    one repo.
  - Docker for dev: not needed, since nothing here is stateful.

## Tasks

- [x] `git init`, branch `plan/0001-foundations`, `.gitignore`, `reference/` populated and ignored
- [x] uv workspace: `packages/protocol`, `packages/robot`, `packages/client` (empty stub), each
      with a README
- [x] `protocol`: config model, messages, inventory, schema export, TS generation
- [x] `robot`: config loader, `Drive`/`Servos` interfaces, fake implementations
- [x] `robot`: `SafetyGovernor` (deadman, cap, clamps, slew, e-stop, lease) with unit tests
- [x] `robot`: FastAPI app (REST + WS), tested with the test client
- [x] mediamtx dev config, test-pattern publisher, and `make dev` running all three processes
- [x] `apps/web`: harness page (WHEP player + telemetry + an e-stop button)
- [x] Makefile with `help`, `install`, `dev`, `ci`, `gen`
- [x] Gates: pre-commit, commit-msg, pre-push, GitHub Actions
- [x] CLAUDE.md, AGENTS.md, docs tree, ADRs 0001–0005, journal entry
- [x] RUNNING.md written last, from a clean clone, with real outputs

## Acceptance criteria

- [x] From a fresh clone, following RUNNING.md: `make install && make dev`, then
      `http://localhost:5173` shows the moving test pattern over WebRTC and telemetry updating at
      about 10 Hz.
- [x] Sending `drive` then going silent: the fake layer records a stop within 300 ms ± 50 ms
      (test).
- [x] E-stop latches: `drive` is ignored until `clear_estop` (test). A second client can't drive
      without the lease (test).
- [x] A `robot.toml` with no servos gives an inventory with no servos, and the server starts
      (test).
- [x] `make ci` passes locally and on GitHub Actions. Results are reported with test counts and
      timings.

## Evals affected

None (no LLM steps).

## Docs to update

CLAUDE.md, RUNNING.md, `docs/architecture/overview.md` (from `docs/design.md`), package READMEs,
ADRs 0001–0005, `docs/journal/2026-12.md`.

## Log

- 2026-12-21: Drafted after the design was approved with changes (see `docs/design.md`,
  Decisions).
- 2026-12-21: Alex: "0001 and 0002 approved."
- 2026-12-21: Python 3.13 and mypy strict (not pyright) per `dev-code-standards`; 3.13 is the Pi's system Python on trixie. TypeScript pinned to 6 (typescript-eslint doesn't support 7).
- 2026-12-21: Built and verified locally. `make ci` passes from a clean copy of the working tree: 31 tests, 89.25% branch coverage, CRAP 57 functions with 0 over fail and 1 over warn (`_telemetry_loop`, covered once 0004 tests the live loops), 3 import contracts kept, docstrings 100%. In Chrome: WebRTC test pattern at 640x480, telemetry 9-10 Hz, deadman stop seen between 264 and 365 ms. **Not yet done:** GitHub Actions has never run (no commit or remote yet), and `check-gen` only catches stale types once `apps/web/src/gen` is committed.
- 2026-12-21: Published (Alex: "1) yes"): public repo https://github.com/alexvarden/lancelot, PR #1. `main` holds one empty root commit as the PR base. The first Actions run failed at setup (pnpm/action-setup needs `package_json_file: apps/web/package.json`); fixed, and the second run passed: 31 tests, 89.25% coverage, CRAP 0 over fail. Awaiting Alex's merge.
