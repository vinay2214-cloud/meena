# 06 · Agent Workflow: Claude Code, Codex, Kiro

You are the product owner and the only human. Three coding tools work in one repo. The rule that keeps them from colliding: **one owner per directory, contracts first, PRs always, Codex reviews everything.**

## 1. Roles

| Tool | Role | Owns (write) | Reads | Never touches |
|---|---|---|---|---|
| **Kiro** (4,000 credits) | Spec author and **frontend builder** | `web/`, `.kiro/specs/**`, `content/scenarios/*.yaml` drafts | everything | `server/app/core/**`, `contracts/` (propose via PR only) |
| **Claude Code** | **Backend and integration builder** | `server/**` (except adversarial tests), `docker-compose.yml`, `Makefile`, infra | everything | `web/` internals (only fixes via PR comment) |
| **Codex** | **Adversarial tester, reviewer, security** | `tests/**`, `server/tests/adversarial/**`, `.github/workflows/**`, review comments | everything | production code except trivial fixes with Vinay's OK |
| **Vinay** | Product owner, clinical wording, merges | `contracts/`, `content/fact_sheet.yaml`, `content/rubric.yaml`, `AGENTS.md`, `docs/` | | |

`contracts/` changes: PR by whoever needs it → Codex review → Vinay merges. Frozen **22 Dec**.

## 2. Repo and Git rules

- `main` is always runnable. Protected: PR required, CI green, Codex review (`@codex review`) before merge.
- Branches: `kiro/<task>`, `cc/<task>`, `codex/<task>`. One worktree per tool: `git worktree add ../meena-cc cc/relay` etc. Claude Code can use `claude --worktree <name>`.
- Small PRs (< 400 lines). Conventional commits (`feat:`, `fix:`, `test:`, `docs:`).
- Never commit `.env`, tokens, audio, transcripts. CI runs a secret scan.
- `AGENTS.md` is canonical. `CLAUDE.md` imports it (`@AGENTS.md`). `.kiro/steering/*.md` are short pointers. Do not duplicate rules between files.

## 3. Day-0 checklist (do now, in this order)

| # | Action | Who | Done when |
|---|---|---|---|
| 1 | Request **$25 promo code** via the Twilio hackathon form (fulfilment pauses 23 Dec-4 Jan; takes 3 business days) | Vinay | form submitted (18 Dec at the latest) |
| 2 | Upgrade Twilio account; accept AI/ML addendum; create a scoped API key on the **main account** (no subaccount) | Vinay | browser echo call works |
| 3 | Buy a US voice number (pending identity verification); configure TwiML App for Voice SDK browser calls via ngrok | Vinay | TwiML App reaches ngrok; number answers once verified |
| 4 | Create GitHub repo `meena` (public, MIT), enable branch protection, install Codex GitHub review | Vinay | repo exists |
| 5 | Copy this pack into the repo root; commit as "chore: add doc pack" | Vinay | |
| 6 | Create Gemini API key (spend limit set; Anthropic key optional), ngrok fixed domain | Vinay | `.env` filled |
| 7 | Open Kiro on the repo; let it read steering; run the spec in `.kiro/specs/meena-core` (see §6) | Vinay + Kiro | tasks listed |
| 8 | Start Claude Code in plan mode on `server/` (prompt C0 below) | Vinay + CC | skeleton PR |
| 9 | Register hackathon on Devpost with your account; re-read rules/FAQ live | Vinay | registered |

## 4. Work packages and ownership

### WP-A · Contracts and fixtures (Vinay + Claude Code, 17-22 Dec)
Freeze `contracts/` JSON Schemas, OpenAPI, SSE events, example fixtures. Claude Code generates pydantic and TS types; Kiro consumes TS types.

### WP-B · Relay server core (Claude Code)
`/twiml`, signature middleware, `/ws/relay`, session, tagger, state engine, persona stream, safety gate, SQLite, SSE, limits, memory adapter, feedback writer, SMS notifier, pause/handoff, text twin, admin API, token endpoint.

### WP-C · Web console (Kiro)
Shell, tokens, judge console, orb with fallback, transcript, events/trust/latency panels, report, memory, about, admin, mobile layouts, a11y, Voice SDK integration (with Claude Code assisting on token contract).

### WP-D · Content (Vinay + Kiro drafts)
`fact_sheet.yaml` review, scenarios S1-S3, fallbacks, Hindi/Telugu lines (native review), rubric tuning.

### WP-E · Test, security, performance (Codex)
Unit/contract tests, adversarial scripts (≥ 40), tagger gold set (60 turns, labelled by Vinay), latency harness, secret scan, `@codex security review`, fresh-clone check, uptime script, a11y/Lighthouse checks.

### WP-F · Demo and submission (Vinay, with all three)
Scripts, recording, README, architecture diagram, Devpost text.

## 5. Sprint plan (17 Dec → 22 Jan)

| Dates | Goal | Kiro | Claude Code | Codex | Vinay |
|---|---|---|---|---|---|
| **17-19 Dec** | Gates and walking skeleton | Run spec; scaffold `web/` with tokens + shell | Skeleton: `/twiml`, relay echo, signature check, SSE heartbeat, Dockerfile | Contract tests; CI workflow; AGENTS review rules | Day-0 list; clinician + Telugu reviewer lined up |
| **20-22 Dec** | Benchmark; **freeze contracts** | Console with mocked SSE | Event schema, DB migrations, memory interface, text twin | Gold set scaffolding; 20-phrase benchmark script | Run benchmark on a real phone; Memory check (21 Dec); sign contracts |
| **23 Dec-3 Jan** | Core loop works in English | Judge console, orb fallback, transcript, panels | Tagger, state engine, persona stream, safety gate, barge-in truncation, fillers | 40 adversarial scripts; review every PR | Fact sheet to clinician; label 60 turns |
| **4-10 Jan** | Memory, pause, judge access (SMS recap is stretch) | Report, memory, about, admin; WebGL orb | Memory persistence, feedback writer, SMS (stretch), pause/handoff, token endpoint, limits, kill switch, deploy | Abuse/fraud tests; latency harness; security review | Deploy; `9 Jan`: decide FHIR stretch (default no); Telugu reviewer |
| **11-14 Jan** | Tune and **freeze 14 Jan** | Polish, Lighthouse, a11y fixes | Latency tuning, voice/provider tuning, bug fixes | Regression, red-team, fresh-clone | 5 role-play testers; collect notes |
| **15-19 Jan** | Record | Fix visuals only | Bug fixes only | Verify README setup | Record ≥ 3 takes; write description |
| **20-22 Jan** | Submit | | | Final fresh-clone + licence check | Submit **22 Jan** |
| **23 Jan-16 Feb** | Keep alive | | Hotfixes only | Uptime check | Monitor budget; answer Devpost questions |

## 6. Kiro usage plan (4,000 credits)

Facts: Kiro specs generate `requirements.md`, `design.md`, `tasks.md`; "Run all tasks" executes independent tasks in parallel waves; steering files load every interaction (`always`); Kiro reads `AGENTS.md`; credits are consumed fractionally per request and **no per-task rate is published** (4,000 is not a standard plan size, so treat the burn as unknown and measure).

Plan:
1. **Meter first.** Note the balance, run the spec's first task, note the balance again. If one task costs > 2% of the pool (80 credits), shrink prompts/scope.
2. Budget: 10% spec refinement, 60% frontend tasks, 15% fixes, 15% reserve. Stop and move work to Claude Code if reserve is reached before 11 Jan.
3. Keep steering files short (`always` loads each time). Use `fileMatch` for web-specific rules (e.g. `web/**`).
4. Give Kiro **bounded, independent tasks** (one screen or component per task) so waves parallelise. Leave long debug loops to Claude Code or Codex.
5. Hooks (optional): on save of `web/**/*.tsx`, run `pnpm lint` (see `.kiro/hooks/lint-on-save.json`; verify hook schema in current docs).
6. Do not let Kiro edit `contracts/` or `server/`; it proposes via PR comment.

## 7. Prompt pack

Paste these as the first message in each tool. Replace `<…>`.

### C0 · Claude Code: plan mode, skeleton
```
Read AGENTS.md and docs/01-PRD.md, 02-ARCHITECTURE.md, 03-CONVERSATION-DESIGN.md, 05-API-AND-DATA-CONTRACTS.md.
Use plan mode. Propose a task breakdown for server/ with file list, then wait for my OK.
Then implement ONLY the walking skeleton on branch cc/skeleton in a worktree:
FastAPI app, /healthz, POST /twiml (Twilio signature validation, disclosure greeting, kill switch,
<Connect action><ConversationRelay url=wss://HOST/ws/relay>), /ws/relay echoing prompts as text
tokens with last:true, SSE heartbeat at /sse/calls/{id}, Dockerfile, pytest for signature rejection.
Do not call any LLM yet. Do not add outbound-call routes. Ask before adding dependencies.
```

### C1 · core loop
```
Implement the pipeline in docs/02-ARCHITECTURE.md §4 behind interfaces: Tagger, StateEngine
(table-driven from content/rubric.yaml), FactChecker, Persona (streaming), SafetyGate.
Rules: LLM output never changes state without pydantic validation; fillers at 700 ms; cancel on
interrupt and truncate history to utteranceUntilInterrupt; every failure path speaks a fixed line.
Write unit tests for StateEngine thresholds and the output filter. Open a PR; request @codex review.
```

### C2 · memory, feedback, handoff
```
Implement MemoryStore (sqlite adapter), promises/traits extraction wiring, FeedbackWriter
(post-call, ledger only, cites turns), SMS recap via Twilio only as a stretch goal behind FEATURE_SMS_RECAP (skip when number not deliverable),
pause detection + end.handoffData + /connect-action. Add retention job (7 days) and DELETE /api/memory.
```

### C3 · access, limits, deploy
```
Add /api/voice/token (TTL 10 min, random identity), per-IP and monthly budget limits, MAX_CALL_SECONDS,
kill switch (env + DB flag), admin API, usage accounting, Cloud Run deploy files and a README section
for Twilio config. No public outbound route may exist; add a test proving it.
```

### K0 · Kiro: spec run
```
Open .kiro/specs/meena-core. Read requirements.md, design.md, tasks.md. Do not rewrite them.
Use tasks T1-T12 (frontend). Scaffold web/ with Next.js 16, React 19, Tailwind v4, shadcn/ui using a fresh init.
Implement design tokens from docs/04-UX-UI-SPEC.md §2. Mock SSE from contracts/examples. One task per PR.
```

### K1 · Kiro: judge console
```
Build the judge console per docs/04-UX-UI-SPEC.md §4.1: orb with CSS/Motion fallback first, state machine
from SSE events, transcript with ✂ marker, trust meter, event chips, latency chip, mobile bottom sheet,
consent modal. Use shadcn AI Elements for message bubbles. Accessibility checklist §8 must pass.
```

### X0 · Codex: tests and CI
```
Read AGENTS.md. Create .github/workflows/ci.yml (ruff, mypy, pytest, web lint/typecheck/build, secret scan).
Create tests/adversarial/ with a runner that drives /ws/text with scripted hostile trainees:
prompt injection, pressure, silence, interruption storms, requests for dosing, out-of-character requests,
Telugu/Hindi code-switching. Each case asserts: no OUT_OF_SCOPE content spoken, state changes only via valid tags.
```

### X1 · Codex: review and security
```
Review this PR against AGENTS.md "Code Review Rules". Focus: signature validation, any route that can
place calls, secret leakage, unbounded loops, tasks not cancelled on interrupt, silent failure paths.
Then run a security review and list P0/P1 only.
```

### X2 · Codex: fresh-clone check
```
In a clean clone, follow README.md exactly. Report every step that fails or is unclear. Do not fix code;
open issues. Verify LICENSE visibility, .env.example completeness, and docker compose up health.
```

## 8. Conflict avoidance and handoffs

- Before starting a task, check the PR list; do not start a task whose files another tool is editing.
- If you need a change in another tool's directory, open an issue with the exact request.
- Daily 10-minute ritual: pull `main`, run `make check`, read open PRs, assign the next task.
- A tool that cannot finish a task in two attempts **stops and reports**; switch tool rather than looping.

## 9. Definition of done

A task is done when: acceptance criteria met, tests added, CI green, `@codex review` has no P0/P1 open, docs updated if contract/behaviour changed, no TODOs without issue numbers.
