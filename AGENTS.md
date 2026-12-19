# AGENTS.md: Meena (canonical instructions for Codex, Claude Code and Kiro)

Meena is a phone-native practice line where a health worker rehearses a hard immunisation conversation with a synthetic AI mother who remembers earlier calls. Built for the Twilio Voice AI Hackathon, Track 2. Read `docs/01-PRD.md` first, then the doc relevant to your task.

## Golden rules (never break)
1. **Model proposes, code disposes.** LLM output never changes state (trust, stance, outcome, memory) until validated against `contracts/turn-tags.schema.json` and applied by code in `server/app/core/state_engine.py`.
2. **Never hang up silently, never leave dead air.** Every failure path speaks a fixed line from `content/fallbacks.yaml` or sends a message.
3. **No outbound calling.** No route, script or UI may cause Twilio to place a call. A test enforces this.
4. **Synthetic data only.** No real patient or personal data in code, tests, logs, fixtures or docs.
5. **Meena gives no medical advice.** No doses, diagnoses, fever thresholds, brand medicines in any spoken output. Output filter in `safety.py` is a safety net, not the plan.
6. **Clinical content is DRAFT until `fact_sheet.yaml` is signed.** Do not add clinical facts; propose them via issue.
7. **Secrets never in git.** Use env vars; `.env.example` holds placeholders only.
8. **Describe, don't grade.** Feedback never gives letter grades, pass/fail, or a single "correct reply". Informed refusal is a valid outcome.
9. **Contracts first.** Change `contracts/` only by PR; frozen on 22 Dec 2026.
10. **Licences.** Only MIT/Apache-2.0/BSD/ISC third-party code. Record in `THIRD_PARTY_NOTICES.md`. Do not copy code from Aceternity UI, React Bits, Origin UI repo root, or any repo whose LICENSE you have not read.

## Ownership (write access by directory)
| Path | Owner tool |
|---|---|
| `web/**`, `.kiro/specs/**` | Kiro |
| `server/app/**`, `docker-compose.yml`, `Makefile` | Claude Code |
| `tests/**`, `server/tests/adversarial/**`, `.github/workflows/**` | Codex |
| `contracts/**`, `content/fact_sheet.yaml`, `content/rubric.yaml`, `docs/**`, `AGENTS.md` | Vinay (humans merge) |
If you need a change outside your paths, open an issue or PR comment with the exact request.

## Stack
- Server: Python 3.12, FastAPI, uvicorn, pydantic v2, aiosqlite, `twilio`, `anthropic`, sse-starlette. Tests: pytest, pytest-asyncio, jsonschema. Lint: ruff, mypy.
- Web: Next.js 16, React 19, TypeScript strict, Tailwind v4, shadcn/ui, Motion, `@twilio/voice-sdk`. Package manager: pnpm. Lint: eslint, tsc, Playwright.
- Voice: Twilio ConversationRelay (`<Connect action>` carries `action`, not `<ConversationRelay>`).

## Commands
- `make dev` runs server + web; `make check` runs ruff, mypy, pytest, web lint/typecheck/build.
- `make adversarial` runs `tests/adversarial`; `make gold` runs the tagger gold set.
- Never run a Twilio live call in CI; use the text twin or simulated relay messages.

## Conventions
- Python: type hints everywhere, pure functions in `core/` where possible, no global state, async only at I/O edges.
- Log JSON lines without transcripts or phone numbers. Hash identities with `MEMORY_KEY`.
- Spoken output: max 2 short sentences per Meena turn.
- Keep PRs < 400 lines, conventional commits, update docs/contracts in the same PR as behaviour changes.
- A task is done only when tests are added, CI is green and no P0/P1 review comments are open.

## Code Review Rules
- Reject any route that can place an outbound call or accepts a destination number from the client.
- Reject any path where model output mutates state without schema validation, or any speech path without a fallback on error/timeout.
- Reject missing `X-Twilio-Signature` validation on `/twiml`, `/connect-action`, `/sms-status`, and the `/ws/relay` handshake; reject secrets, transcripts or phone numbers in logs.
- Flag in-flight tasks that are not cancelled on `interrupt`, unbounded loops, and per-call state shared across calls.
- Flag any spoken text that could contain a dose, diagnosis, or numeric fever threshold.
