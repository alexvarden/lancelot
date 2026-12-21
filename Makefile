.DEFAULT_GOAL := help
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

crap: cov ## CRAP gate: fail > 30, warn > 15
	uv run python -m scripts.crap --coverage coverage.json packages/protocol/src packages/robot/src packages/client/src scripts

docs-check: ## Package READMEs, plan/ADR indexes, RUNNING.md, docstring coverage
	uv run python -m scripts.check_docs
	scripts/check-running.sh
	uv run interrogate packages scripts

build: ## Build the web UI into apps/web/dist
	$(WEB) -s build

ci: lint types crap docs-check check-gen build ## Everything the pre-push hook and GitHub Actions run
	@echo "ci passed"

.PHONY: help install dev gen check-gen lint types test test-fast cov crap docs-check build ci
