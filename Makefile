.DEFAULT_GOAL := help
ROBOT ?= lancelot@lancelot.local
ROBOT_DIR := ~/lancelot
# The robot venv sees apt's python3-lgpio, smbus2 and gpiozero (C extensions) via system site-packages.
ROBOT_UV := ~/.local/bin/uv
WEB := pnpm --dir apps/web
SCHEMA := apps/web/src/gen/protocol.schema.json

help: ## List commands
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-12s %s\n", $$1, $$2}'

install: ## Install Python and web dependencies, and the git hooks
	uv sync
	$(WEB) install --frozen-lockfile
	uv run pre-commit install

dev: ## Run the whole stack on the Mac (fake hardware, test-pattern video) at http://127.0.0.1:5173
	./scripts/dev.sh

SCENARIO ?= child_and_adult
LABEL ?= before
sim: ## Run the robot server on the MuJoCo sim at http://127.0.0.1:8001/sim (SCENARIO=empty|adult_in_room_b|child_in_doorway|dog_in_room_a|child_and_adult)
	LANCELOT_CONFIG_PATH=config/robot.dev.toml LANCELOT_PORT=8001 LANCELOT_SIM_SCENARIO=$(SCENARIO) uv run lancelot-sim

gen: ## Regenerate the UI's TypeScript types from packages/protocol
	uv run python -m lancelot_protocol.schema $(SCHEMA)
	$(WEB) -s gen

check-gen: gen ## Fail if the generated types are stale
	git diff --exit-code -- apps/web/src/gen

lint: ## Ruff, format check, import contracts, ESLint
	uv run ruff check .
	uv run ruff format --check .
	uv run lint-imports
	$(WEB) -s lint

types: ## mypy strict and tsc
	uv run mypy packages
	$(WEB) -s typecheck

test: ## Python tests (fake hardware), no live tests
	uv run pytest -q -m "not live"

test-fast: ## Unit tests only (the pre-commit hook)
	uv run pytest -q -m "not slow and not live"

cov: ## Tests with branch coverage (floor 85%); writes coverage.json
	uv run pytest -q -m "not live" --cov --cov-branch --cov-report=term --cov-report=json:coverage.json

describe-frames: ## Frame-description check: render ten poses and ask the local model (LABEL=before|after; needs Ollama)
	uv run python -m scripts.sim.describe_frames --label $(LABEL)

crap: cov ## CRAP gate: fail > 30, warn > 15
	uv run python -m scripts.crap --coverage coverage.json packages/protocol/src packages/robot/src packages/client/src packages/agent/src packages/sim/src scripts

docs-check: ## Package READMEs, plan/ADR indexes, RUNNING.md, docstring coverage
	uv run python -m scripts.check_docs
	scripts/check-running.sh
	uv run interrogate packages scripts

e2e: build ## Phone-size end-to-end tests (Chromium, WebKit) against the robot server on fakes
	$(WEB) exec playwright test

build: ## Build the web UI into apps/web/dist
	$(WEB) -s build

provision: ## One-off robot setup (asks for the Pi password the first time only)
	rsync -a deploy/provision.sh $(ROBOT):$(ROBOT_DIR)/deploy/
	ssh -t $(ROBOT) 'sudo bash $(ROBOT_DIR)/deploy/provision.sh'

sync: build ## Copy the code and built UI to the robot and install its venv
	git rev-parse --short HEAD > .commit
	rsync -a --delete --exclude-from=deploy/rsync-exclude.txt ./ $(ROBOT):$(ROBOT_DIR)/
	ssh $(ROBOT) 'cd $(ROBOT_DIR) && ([ -d .venv ] || $(ROBOT_UV) venv -q --system-site-packages --python /usr/bin/python3) && $(ROBOT_UV) sync -q --frozen --no-dev --package lancelot-robot'

scan: ## Guided hardware scan on the robot; writes ~/lancelot/robot.toml (run in your own terminal)
	ssh -t $(ROBOT) 'cd $(ROBOT_DIR) && .venv/bin/lancelot-scan'

deploy: sync ## Put the current code on the robot and restart it; waits until it answers
	@start=$$(date +%s); \
	ssh $(ROBOT) 'sudo systemctl restart lancelot-video lancelot-robot' && \
	for i in $$(seq 1 60); do curl -sf -m 2 http://lancelot.local:8000/api/health >/dev/null && \
	  curl -sf -m 2 -o /dev/null -X OPTIONS http://lancelot.local:8889/cam/whep && break; sleep 0.5; done; \
	curl -sf -m 2 http://lancelot.local:8000/api/health >/dev/null && \
	echo "deployed and answering in $$(( $$(date +%s) - start )) s after restart"

restart: ## Restart video and the robot server
	ssh $(ROBOT) 'sudo systemctl restart lancelot-video lancelot-robot'

stop: ## Stop video and the robot server (they start again at the next boot)
	ssh $(ROBOT) 'sudo systemctl stop lancelot-robot lancelot-video'

status: ## Are the services up, and since when?
	ssh $(ROBOT) 'systemctl --no-pager --lines=0 status lancelot-video lancelot-robot | grep -E "●|Active:"'

logs: ## Follow both services' logs
	ssh -t $(ROBOT) 'journalctl -f -u lancelot-robot -u lancelot-video'

smoke: ## On-robot checks: I2C, webcam, server starts on real hardware, inventory matches robot.toml
	ssh $(ROBOT) 'bash $(ROBOT_DIR)/deploy/smoke.sh'

ci: lint types crap docs-check check-gen e2e ## Everything the pre-push hook and GitHub Actions run
	@echo "ci passed"

.PHONY: provision sync deploy restart stop status logs scan scan-sensors smoke help install dev sim gen check-gen lint types test test-fast cov crap describe-frames docs-check e2e build ci
