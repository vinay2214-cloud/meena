# 02 · Architecture and Workflows

Principle: **model proposes, code disposes.** The LLM tags what happened and speaks as Meena. Code owns state, scoring, fact checks, safety filters, caps, memory and handoff. Minimal moving parts: one Python service, one SQLite file, one Next.js app.

## 1. System context

```
 Trainee phone ──PSTN──► Twilio Voice ─┐
 Judge browser ─WebRTC─► Twilio Voice ─┤  (TwiML App / number → POST /twiml)
                                       ▼
                     <Connect><ConversationRelay url=wss://…/ws/relay>
                     Twilio does: STT, TTS, turn-taking, barge-in
                                       │  text over WebSocket
                                       ▼
 ┌─────────────────────────── server/ (FastAPI, Python 3.12) ──────────────────────────┐
 │ /twiml  /ws/relay  /ws/text  /api/*  /sse/{call}   /connect-action   /sms-status     │
 │                                                                                    │
 │  CallSession (per call)                                                            │
 │   ├─ SafetyGate     (disclosure, pause detect, output filter, silence/fallbacks)    │
 │   ├─ Tagger         (LLM A: JSON events, fast model)                                │
 │   ├─ StateEngine    (trust, stance, concerns, outcome)  ← pure Python, unit-tested  │
 │   ├─ FactChecker    (fact_sheet.yaml IDs)                                           │
 │   ├─ Persona        (LLM B: streams Meena's reply conditioned on StateEngine)       │
 │   ├─ MemoryStore    (SQLite adapter | Twilio Memory adapter)                        │
 │   ├─ FeedbackWriter (post-call LLM from event ledger only)                          │
 │   └─ Notifier       (SSE bus; SMS recap is stretch)                                 │
 └──────────────┬─────────────────────────────────────────────┬────────────────────────┘
                │ SQLite (WAL)                                │ SSE
                ▼                                             ▼
        meena.db (calls, turns, events, memory, flags)   web/ (Next.js 16, React 19)
```

## 2. Components

| Component | Responsibility | Key rules |
|---|---|---|
| `server/app/main.py` | FastAPI app, routers, middleware (signature, rate limit, kill switch) | No public outbound-call route exists |
| `server/app/relay/ws_relay.py` | ConversationRelay WebSocket handler: `setup`, `prompt`, `interrupt`, `dtmf`, `error` | Handles reconnect (`applicationReconnect`), cancels in-flight tasks on interrupt |
| `server/app/relay/twiml.py` | Builds `<Gather>` language menu and `<Connect action><ConversationRelay …/>` | `action` sits on `<Connect>`, not on `<ConversationRelay>` |
| `server/app/core/session.py` | Per-call orchestrator and history | Single owner of turn order |
| `server/app/core/tagger.py` | LLM A → `TurnTags` (validated by pydantic) | Temperature 0, max 300 tokens, schema-only |
| `server/app/core/state_engine.py` | Trust, stance, concern queue, outcome | Pure functions; table-driven from `content/rubric.yaml` |
| `server/app/core/facts.py` | Loads fact sheet; maps `fact_claims` to verdicts | Refuses to run if sheet missing; warns if `DRAFT_UNREVIEWED` |
| `server/app/core/persona.py` | Builds Meena prompt from state + scenario + memory; streams | Max 2 short sentences/turn; no stage directions |
| `server/app/core/safety.py` | Output filter, pause detector, silence timers, fallbacks | Every failure path speaks or texts |
| `server/app/memory/` | `MemoryStore` protocol; `sqlite_store.py`; `twilio_store.py` (optional) | Same interface for both |
| `server/app/llm/` | `LLMClient` protocol; `gemini_client.py` (default), `anthropic_client.py` (optional) | Only place that imports an LLM SDK; model from env, never hard-coded |
| `server/app/feedback/writer.py` | Post-call feedback from ledger; web recap (SMS recap text is stretch) | Cites turn numbers; describes, does not grade |
| `server/app/api/` | REST + SSE for web, token minting, admin | Admin by `ADMIN_TOKEN` |
| `server/app/infra/limits.py` | Per-IP, monthly budget, per-call duration, kill switch | Fail closed |
| `web/` | Next.js console (see `04-UX-UI-SPEC.md`) | Reads only from `/api` and `/sse` |
| `contracts/` | JSON Schemas for SSE events, API, tags | Single source of truth; types generated for TS and Python |
| `content/` | `fact_sheet.yaml`, `rubric.yaml`, `scenarios/*.yaml`, `fallbacks.yaml` | Versioned; clinical content gated by review status |

## 3. Tech choices

| Layer | Choice | Reason / fallback |
|---|---|---|
| Voice transport | **Twilio ConversationRelay** | Handles STT/TTS/turn-taking/barge-in; fastest to a polished call. TAC adapter optional (memory + SMS) |
| Server | Python 3.12, FastAPI, uvicorn[standard], `twilio`, `google-genai` (default), `anthropic` (optional), pydantic v2, aiosqlite, sse-starlette | Async WebSocket + SSE; strong typing |
| LLM | Provider-neutral `LLMClient`; Gemini default (`LLM_PROVIDER=gemini`, `GEMINI_MODEL`), Anthropic optional (`ANTHROPIC_MODEL`) | One model for live and feedback for now; pinned in one constant (`server/app/infra/settings.py`), `GEMINI_MODEL` env overrides |
| STT/TTS | en-IN: Deepgram nova-3 + ElevenLabs (Twilio defaults); te-IN: Google STT + Google TTS (defaults); hi-IN: Deepgram + ElevenLabs | Benchmark on a real phone by 20 Dec; English fallback |
| DB | SQLite (WAL) via aiosqlite | One file, backups = copy; swap to Postgres is out of scope |
| Web | Next.js 16, React 19, Tailwind v4, shadcn/ui, shadcn charts (Recharts 3), Motion, lucide, `@twilio/voice-sdk` | See UI spec; verify versions at scaffold time |
| Hosting | Server: Google Cloud Run (min-instances 1, WebSocket OK) or Fly.io/Render; Web: Vercel or same service | Keep server region close to Twilio media edge (US); measure p50 before choosing. Cost unverified; check before 20 Dec |
| Dev tunnel | ngrok (fixed domain) | Required for local Twilio webhooks |
| CI | GitHub Actions: ruff, mypy, pytest, web lint/typecheck/build | Codex reviews PRs |

## 4. Call pipeline (per trainee turn)

```
t0  Twilio STT final → WS {type:"prompt", voicePrompt, last:true, lang}
t1  SafetyGate.pre(): pause? profanity/abuse? empty? → short-circuit
t2  send filler text (preemptible) if tagger+TTFT > 700 ms timer fires
t3  Tagger(prompt, Meena's last line, state summary) → TurnTags (≤ 350 ms target)
    Persona.stream starts at the same time, from the state before this turn; held unspoken
t4  StateEngine.apply(tags) → new trust, stance, outcome?, directive
t5  FactChecker.apply(tags.fact_claims) → verdicts → StateEngine adjustments
t6  Speak the prepared reply, or if code must step in, drop it and stream a new one
t7  SafetyGate.filter(token buffer) per sentence → send {type:"text", token, last:false}
t8  last token → {type:"text", token:"", last:true}
t9  Persist turn, events, latency_ms; publish SSE `turn.completed`
```

Latency budget (targets, verify empirically): tagger 250-400 ms + persona time-to-first-token 300-500 ms + Twilio STT/TTS overhead. If the tagger exceeds 450 ms or persona first token exceeds 700 ms, send a short in-character backchannel ("Hmm…") as a preemptible text token. 

**Tagger and persona run at the same time.** The persona is given the trust and stance from before the turn, so a change shows in her words one turn later. Nothing is spoken until the tags are in or have timed out. Code then drops the prepared reply and asks for a new one if the turn held pressure, an overpromise, a wrong fact, out-of-scope advice, a request for medical advice, abuse, an off-topic request or respect for her refusal, or if the prepared reply agrees or ends the call and the tags do not (`must_step_in`). A pause speaks neither.

**Rate limit.** All model requests, retries included, share one limit: `LLM_REQUESTS_PER_MINUTE`, default 12 (the Gemini free tier allows 15). Over it nothing is sent: a reply becomes the fallback line and a tagger call gives no tags. The reply takes the last free slot. Logged as `llm.rate_limited`.

**Opening and ending.** `welcomeGreeting` is the disclosure plus the scenario's `opening_line`, not interruptible, so nothing can cut the disclosure off. When Meena ends the call she says her own goodbye over the socket, and `end` is sent only after the estimated speaking time (2.5 words per second; Twilio does not report playback by default). Every other ending has its fixed line spoken by `/connect-action`.

### Interruption
On `{"type":"interrupt","utteranceUntilInterrupt":"…"}`:
1. Cancel the in-flight persona task (`asyncio.Task.cancel`).
2. Replace the last assistant message in history with `utteranceUntilInterrupt`.
3. Mark `turns.interrupted = 1`, store `duration_until_interrupt_ms`.
4. Publish SSE `turn.interrupted` (UI draws ✂ marker).
5. Tune with `interruptSensitivity` and `ignoreBackchannel` so "hmm" does not cut Meena off.

### Silence ("silence is failure")
- 6 s after Meena finishes with no `prompt`: one in-character nudge. 12 s: second nudge. 20 s: graceful close and web recap.
- No `text` ever stays unsent more than 1.2 s without a filler or fallback.

### Failures
| Failure | Behaviour |
|---|---|
| Tagger error/timeout | 4 s in total (1.5 s until the 1 Jan live test, where half of the good replies were slower), covered by fillers. Retry once after about 100 ms, only if the first try failed in the first half of that time; a timeout or a refusal (4xx) is not retried. Else tags `[]`: trust and stance unchanged, continue |
| Key or model refused by the provider | The server does not start, and says which setting to fix (`startup.llm_rejected`). A provider outage at startup is only logged |
| Persona error/timeout (> 4 s) | One retry for a quick overload (5xx) before she has spoken. Then: Fixed phrase from `fallbacks.yaml`; count error |
| 3 consecutive errors | Pause script: disclose problem, offer handoff or try again later, send recap |
| WebSocket drop | `applicationReconnect=true`; resume session by `callSid`; if no reconnect in 10 s, end |
| Output filter trip | Replace sentence with fallback, log `filter_trip` (no PII) |
| Kill switch on | `/twiml` returns polite "demo paused" TwiML; token endpoint 503 JSON |

Every failed model call logs its cause (`tagger.failed`, `persona.fallback`) and every fixed line from the relay its reason (`relay.fixed_line`): codes and token counts, never words. `make live` sends about 25 real requests through the same code and prints answer times.

## 5. State engine

State per call: `trust` (0-100), `stance`, `concern_queue`, `promises_made`, `facts_stated`, `pressure_count`, `turn_idx`, `outcome`.

Stance thresholds (from `rubric.yaml`):

| Trust | Stance | Meena behaviour |
|---|---|---|
| < 15 | `closing` | Ends call in character within 1-2 turns |
| 15-34 | `guarded` | Short answers, repeats primary concern |
| 35-54 | `listening` | Asks one question back |
| 55-74 | `open` | Voices secondary concern, considers options |
| ≥ 75 | `ready` | Agrees to a concrete next step (visit, talk to husband, call back), never "magically convinced" |

Outcome labels: `AGREED_NEXT_STEP`, `DEFERRED`, `INFORMED_REFUSAL_RESPECTED`, `ENDED_BY_MEENA`, `PAUSED`, `TIMEOUT`. **Trust is a simulation variable, not a grade.** Feedback scoring uses process dimensions (`03-CONVERSATION-DESIGN.md` §5).

## 6. Memory

Interface (`server/app/memory/base.py`):

```python
class MemoryStore(Protocol):
    async def load(self, caller_key: str, scenario_id: str) -> MemorySnapshot: ...
    async def save(self, caller_key: str, snapshot: MemorySnapshot) -> None: ...
    async def forget(self, caller_key: str) -> None: ...
```

`MemorySnapshot`: `calls_count`, `last_outcome`, `last_stance`, `traits[]` (e.g. `felt_pressured`, `prefers_husband_first`), `promises[]` (`text`, `made_at`, `status: open|kept|broken|unknown`, `due_hint`), `last_concern`, `last_summary`, `trust_history[]` (one entry per finished call).

`caller_key = HMAC_SHA256(MEMORY_KEY, E.164 phone or the random part of browser_id)` (`docs/05` §1). No raw phone numbers stored except transiently for SMS (held in memory for the call, never persisted unless the user opts in for recap).

Adapters: **SQLite** (default, always built) and **Twilio Conversation Memory/Orchestrator via TAC** (optional, only if the Console shows it enabled for this account by 21 Dec). Voice-only ConversationRelay mode has neither.

## 7. Judge access and abuse controls

| Control | Setting |
|---|---|
| Public routes | `/twiml` (signed), `/api/voice/token` (rate-limited), `/ws/text` (rate-limited), static web |
| CORS | Exact origins in `WEB_ORIGINS` (default `http://localhost:3000`); no credentials, no wildcard. `GET` and `POST`, with the headers `Content-Type` and `X-Browser-Id`; S9 and S11 add `DELETE` and `Authorization`. `/ws/text` checks the same origins itself |
| Outbound | **None**. No `/api/call` route. Geo Permissions: outbound voice off; inbound as needed |
| Token | Voice SDK AccessToken, TTL 10 min, `VoiceGrant(outgoing_application_sid=…, incoming_allow=False)`, random identity |
| Limits | 3 browser calls/IP/hour, 40 calls/day global (configurable), `MAX_CALL_SECONDS=240` |
| Budget | `MONTHLY_BUDGET_USD` (default 10) per calendar month in UTC; see "Monthly budget" below. Twilio usage triggers as a backstop |
| Kill switch | `KILL_SWITCH=1` env or admin toggle (DB flag); phone and browser calls respond with "demo busy; use the text twin or watch the video" |
| Twilio | **Main account** (no subaccount) with scoped API key; geo permissions; signature validation; no secrets in repo |
| Text twin | Same pipeline, no Twilio cost, always available as testing fallback: the kill switch leaves it open, the budget closes it. 10 sessions/IP/hour, 20 open at once, 15 minutes each, ends after 3 quiet minutes, 30 frames a minute. It shares the model rate limit with voice calls |

### Monthly budget (built in S11; not enforced yet)
- **Spend:** each call's estimated cost (Twilio minutes plus LLM tokens) is added to the `usage` row for its UTC day. Month spend is the sum of the rows from the 1st of the current UTC month. A new month starts at zero; nothing is reset by hand.
- **80% of the cap:** log `budget.warning` once per month, with amounts only, and send it in the admin `usage.update` event (`spent_usd`, `cap_usd`, `period: "month"`, `status`). The server sets `status`: `ok` below 80%, `warning` from 80%, `exhausted` at 100%. The UI shows it as sent and never computes it. Calls continue.
- **100% of the cap:** new calls stop.
  - `GET /api/voice/token` returns 503 `BUDGET_EXHAUSTED`.
  - `POST /twiml` speaks the `demo_busy` fixed line and hangs up, logging `BUDGET_EXHAUSTED`. It never sends Twilio an empty error (golden rule 2).
  - A call in progress finishes its current reply, then ends at the next turn with `end` reason `budget`. `/connect-action` speaks `time_close`.
- **Order of checks:** kill switch, then budget, then per-IP limit. The 240 s call limit, the per-IP token limit and `KILL_SWITCH` are unchanged.
- **Fail closed:** if the month's spend cannot be read, refuse new calls as if the budget were exhausted.
- **Admin status (S11):** the admin page polls `GET /api/admin/status` every 30 s.
  - It sends `Authorization: Bearer <ADMIN_TOKEN>`, which the server compares with `hmac.compare_digest`.
  - A missing or wrong token gets the same 404 as an unknown route, so the route's existence is not revealed.
  - It returns `contracts/admin-status.schema.json`: the `usage.update` data plus kill switch, latency and health.
  - S11 adds `Authorization` to the CORS allowed headers. The status route is `GET` only; the toggle is `POST /api/admin/kill`.

Reason: a public outbound-call endpoint on a Twilio demo cost one team $971.50 in about four hours (Twilio's own case study). Never repeat that pattern.

## 8. Data model (SQLite)

See `05-API-AND-DATA-CONTRACTS.md` §4 for DDL. Tables: `callers`, `calls`, `turns`, `events`, `facts_checked`, `promises`, `traits`, `feedback`, `flags`, `usage`. Retention: delete transcripts/events older than 7 days; `forget` endpoint deletes everything for a `caller_key`.

## 9. Deployment

- Environments: `local` (ngrok), `prod` (stable HTTPS/WSS domain). Twilio number and TwiML App point to prod before 15 Jan.
- Keep the **server running with min 1 instance** through 16 Feb. Keep the repo's `docker-compose.yml` working for a fresh-clone run.
- Backups: nightly copy of `meena.db` to storage (optional); not required for judging.
- Observability: structured JSON logs without transcripts. The app redacts `key=` from every log line, but Cloud Run's own request logs record full URLs, so S12 adds a Cloud Logging exclusion for `/sse/calls/` request logs. `/healthz`, `/readyz` (checks DB, LLM key, Twilio creds); admin page shows p50/p95, error counts, spend.

## 10. Directory layout (target repo)

```
meena/
├─ AGENTS.md  CLAUDE.md  README.md  LICENSE(MIT)  THIRD_PARTY_NOTICES.md  .env.example
├─ docker-compose.yml  Makefile
├─ contracts/        # JSON Schemas + OpenAPI (frozen 22 Dec)
├─ content/          # fact_sheet.yaml rubric.yaml fallbacks.yaml scenarios/*.yaml
├─ server/
│  ├─ app/ {main.py relay/ core/ memory/ feedback/ api/ infra/}
│  ├─ tests/         # unit (Claude Code writes happy path; Codex owns adversarial)
│  └─ pyproject.toml
├─ web/              # Next.js app
├─ tests/            # cross-system: adversarial scripts, latency harness, fresh-clone check
├─ docs/             # this pack
├─ .kiro/            # steering, specs, hooks
├─ .claude/agents/   # subagents
└─ .github/workflows/ci.yml
```

## 11. Environment variables (`.env.example`)

See `.env.example` in the pack root. Never commit real values.

## 12. Key workflows (sequence summaries)

**Browser call**: web `/` → `GET /api/voice/token` (rate-limit, kill-switch check) → `Device.connect({params:{scenario, lang}})` → Twilio → TwiML App → `POST /twiml` (signature ok; registers CallSid → identity) → `<Connect><ConversationRelay>` → `/ws/relay`. On `accept` the browser opens `/sse/calls/{CallSid}?key={stream_key}` → SSE drives the UI.

**Linking a browser call to its event stream** (decided 23 Dec; built with the SSE bus in S2b).
The stream id is the Twilio CallSid. Only the identity whose token started the call can open it.
1. `GET /api/voice/token` also returns `stream_key = HMAC_SHA256(MEMORY_KEY, "sse:" + identity)`, as hex. It is stateless, and the browser keeps it in memory only.
2. `POST /twiml` (signed) receives `CallSid` and `From=client:<identity>`. The server registers the CallSid with that owner identity in the SSE bus, before the relay starts.
3. After the call's `accept` event, the browser reads the CallSid from `call.parameters`, which is empty before then. For outgoing calls the SDK spells the key `CallSID`. It then opens `GET /sse/calls/{CallSid}?key={stream_key}`.
4. The server accepts only an id matching `^CA[0-9a-f]{32}$` that is registered and whose owner's `stream_key` equals `key`, compared in constant time. Anything else gets 404 `NOT_FOUND` with the same body, and no stream slot is taken.
5. Events published before the browser connects, such as `call.started` and the disclosure state, are buffered per call and replayed on connect. The same happens on reconnect.
6. The key is never logged. It sits in the URL because `EventSource` cannot send headers and CORS sends no credentials, so proxy logs may record it. If one leaks, it opens only that identity's call streams for as long as they are kept, and it cannot place a call. The Voice AccessToken is never put in a URL.
7. The text twin does not use this route: its events come over its own socket (`docs/05` §1).

**PSTN call**: dial number → `/twiml` → language `<Gather>` (3 s timeout, default English) → `<ConversationRelay>` → same pipeline. Caller key = HMAC(from number).

**Call end**: `ConversationRelay` ends or Meena ends → `FeedbackWriter` runs → `feedback` row → SSE `call.completed` → web report + optional SMS → memory saved.

**Pause**: pause detected → fixed exit line → `{"type":"end","handoffData":"<json>"}` → Twilio posts to `<Connect action>` `/connect-action` → if supervisor configured `<Dial>`, else `<Say>` summary + `<Hangup>` after SMS queued. (Twilio documents `HandoffData` in the action callback; not yet confirmed on a live call.)
