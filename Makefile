# Placeholder targets. Claude Code owns this file; fill in as the server and web app appear.
.PHONY: dev check check-server check-web adversarial gold

dev:
	@echo "TODO: run server (uvicorn) and web (pnpm dev)"

check: check-server check-web

# Server checks. Skipped with a notice until server/pyproject.toml exists (cc/skeleton adds it).
check-server:
	@if [ -f server/pyproject.toml ]; then \
		cd server && ruff check . && ruff format --check . && mypy app && pytest; \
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
