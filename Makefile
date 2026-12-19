# Placeholder targets. Claude Code owns this file; fill in as the server and web app appear.
.PHONY: dev check adversarial gold

dev:
	@echo "TODO: run server (uvicorn) and web (pnpm dev)"

check:
	@echo "TODO: ruff, mypy, pytest, pnpm lint/typecheck/build"

adversarial:
	@echo "TODO: python -m tests.adversarial.runner"

gold:
	@echo "TODO: python -m tests.gold.run"
