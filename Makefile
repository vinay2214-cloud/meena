# Placeholder targets. Claude Code owns this file; fill in as the server and web app appear.
# The server venv lives on the home disk: installs fail on exFAT drives, where macOS adds "._*" files.
export UV_PROJECT_ENVIRONMENT ?= $(HOME)/.cache/meena/$(notdir $(CURDIR))-venv

.PHONY: dev live check check-server check-web adversarial gold

# Server only for now; run the web app with `pnpm --dir web dev`. Needs a filled-in .env.
dev:
	cd server && uv run uvicorn app.main:create_app --factory --reload --port 8000 --env-file ../.env

# Opt-in: about 25 real model requests over two minutes with the key in .env. Never in CI.
live:
	cd server && RUN_LIVE=1 uv run --env-file ../.env pytest -s tests/test_live.py

check: check-server check-web

# Server checks. Skipped with a notice when server/pyproject.toml is missing.
check-server:
	@if [ -f server/pyproject.toml ]; then \
		cd server && uv sync --locked && uv run ruff check . && uv run ruff format --check . \
			&& uv run mypy app tests && uv run pytest; \
	else \
		echo "check-server: SKIPPED (no server/pyproject.toml yet)"; \
	fi

# Web checks (skipped until web/package.json exists): lint, typecheck, contrast, build (see web/package.json "check").
check-web:
	@if [ -f web/package.json ]; then \
		pnpm --dir web check; \
	else \
		echo "check-web: SKIPPED (no web/package.json yet)"; \
	fi

adversarial:
	@echo "TODO: python -m tests.adversarial.runner"

gold:
	@echo "TODO: python -m tests.gold.run"
