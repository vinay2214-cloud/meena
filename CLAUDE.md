@AGENTS.md

# Claude Code specifics for Meena

- You own `server/app/**`, `docker-compose.yml`, `Makefile`. Use **plan mode** for any change touching `core/`, `relay/` or `memory/`; show the plan before editing.
- Work in a worktree per task: `claude --worktree cc-<task>`; branch `cc/<task>`; open a PR and request `@codex review`.
- Read `docs/02-ARCHITECTURE.md` and `docs/05-API-AND-DATA-CONTRACTS.md` before touching the relay or contracts. Read `docs/03-CONVERSATION-DESIGN.md` before touching tagger, persona, state engine or safety.
- Write fresh code from the Twilio docs. Do not copy from starter repos (e.g. cr-anthropic-demo) unless their LICENSE is read and compatible; note any adaptation in `THIRD_PARTY_NOTICES.md`.
- Tests you write cover the happy path and unit logic. Adversarial tests belong to Codex (`tests/adversarial/`).
- Subagents live in `.claude/agents/`. Use `relay-builder` for WebSocket/streaming work and `scoring-engineer` for state engine and tagger work.
- Before finishing a task: `make check`, update docs/contracts if behaviour changed, list what you did not verify.
- If two attempts at a bug fail, stop and report instead of looping.
