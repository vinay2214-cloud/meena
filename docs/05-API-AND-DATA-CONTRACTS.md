# 05 · API, Events and Data Contracts

**Freeze date: 22 Dec.** After freeze, changes need a contract PR reviewed by Codex and approved by Vinay. `contracts/*.schema.json` are the source of truth; generate TypeScript types for `web/` and pydantic models for `server/`.

## 1. HTTP endpoints

| Method + path | Auth | Purpose |
|---|---|---|
| `POST /twiml` | Twilio signature | Entry for PSTN and browser calls. Returns language `<Gather>` or `<Connect><ConversationRelay>`; or "demo busy" if kill switch on. Params: `From`, `CallSid`, `Digits`, custom `scenario`, `lang` |
| `POST /connect-action` | Twilio signature | `<Connect action>` callback after ConversationRelay ends. Reads `HandoffData`/status; returns `<Dial>`, `<Say>` or `<Hangup>` |
| `POST /sms-status` | Twilio signature | SMS delivery status callback |
| `GET /api/voice/token` | rate-limit, kill-switch; `X-Browser-Id` optional | Returns `{token, identity, expires_at, stream_key}` plus `browser_id` from S9; TTL 10 min. `stream_key` opens the event streams of calls made with this token (`docs/02` §12) |
| `GET /api/config` | public | Feature flags: languages enabled, scenarios, number, limits, version |
| `GET /api/calls/{id}` | `X-Browser-Id` of the caller, or admin | Call detail |
| `GET /api/calls/{id}/report` | same | `contracts/report.schema.json`. Unknown, unfinished or another browser's call: 404 `NOT_FOUND`, same body |
| `GET /api/memory` | `X-Browser-Id` | `contracts/memory.schema.json`. Missing or invalid ID: the empty snapshot |
| `DELETE /api/memory` | `X-Browser-Id` | Forget me: 204, also when there is nothing to delete |
| `GET /sse/calls/{id}?key=…` | `stream_key` of the identity that started the call | Server-sent events (live). `id` is the Twilio CallSid. Unknown call, other identity or bad key: 404 `NOT_FOUND`, same body |
| `POST /api/text/session` | rate-limit; `X-Browser-Id` optional | Body `{scenario_id, lang}`. Returns `contracts/text-session.schema.json` |
| `WS /ws/text/{session_id}` | the random session id; `Origin` in `WEB_ORIGINS` | Text twin chat (same pipeline), see "Text twin" below |
| `WS /ws/relay` | Twilio signature on handshake | ConversationRelay endpoint |
| `GET /api/admin/status` | `Authorization: Bearer <ADMIN_TOKEN>`; missing or wrong token is the same 404 as an unknown route | `contracts/admin-status.schema.json`: the `usage.update` data plus kill switch, latency and health; polled every 30 s (S11) |
| `POST /api/admin/kill` | as `/api/admin/status` | Body `{on: bool}`. Returns the new admin status |
| `GET /healthz`, `GET /readyz` | public | Liveness/readiness |

Rules: no route can cause Twilio to place a call. JSON responses use snake_case. Errors: `{error: {code, message}}`; `message` is human-safe.

**Returning browser** (approved 30 Dec; server side in S9). A signed random ID lets Meena remember a browser between calls. It replaces the cookie planned earlier, because the web app and API are on different sites and CORS sends no credentials.
1. `browser_id` is `<32 hex random>.<64 hex HMAC>`, signed with `MEMORY_KEY`. It holds nothing about the person.
2. The voice token and text session responses return it. The browser keeps it in `localStorage` and sends it as the `X-Browser-Id` header, never in a URL.
3. A valid ID comes back unchanged. A missing or invalid one is replaced by a new ID, never refused, so always store the one returned.
4. "Forget me": send `DELETE /api/memory`, and after the 204 remove the stored ID. The next call starts as a new caller.
5. The server stores only the derived `caller_key` and never logs the ID.

**Text twin** (S8). Create a session, show `disclosure`, then open the socket. The browser sends the `user.*` frames of `contracts/text-chat.schema.json`. The server sends the same events as section 3, on this socket and with `call_id` set to the session id, plus `error` frames. Fixed lines arrive as `turn.meena.completed`. After `call.completed` the server closes the socket. A dropped socket ends the session; start a new one.

## 2. ConversationRelay messages (server side)

Inbound: `setup`, `prompt`, `interrupt`, `dtmf`, `info`, `error`. Outbound: `text`, `play`, `sendDigits`, `language`, `config`, `hints`, `end`. Shapes (as documented in research notes; verify on the live page at integration):

```json
// inbound
{"type":"setup","sessionId":"…","callSid":"CA…","from":"+1…","to":"+1…","customParameters":{"scenario":"S1","lang":"en-IN"}}
{"type":"prompt","voicePrompt":"…","lang":"en-IN","last":true}
{"type":"interrupt","utteranceUntilInterrupt":"…","durationUntilInterruptMs":1240}
{"type":"dtmf","digit":"0"}
// outbound
{"type":"text","token":"Hmm. ","last":false,"interruptible":true,"preemptible":true}
{"type":"text","token":"","last":true}
{"type":"language","ttsLanguage":"te-IN","transcriptionLanguage":"te-IN"}
{"type":"end","handoffData":"{\"reason\":\"pause\",\"summary\":\"…\"}"}
```

TwiML (illustrative):

```xml
<Response>
  <Connect action="https://HOST/connect-action">
    <ConversationRelay url="wss://HOST/ws/relay"
      language="en-IN" ttsLanguage="en-IN" transcriptionLanguage="en-IN"
      welcomeGreeting="…disclosure line…" welcomeGreetingInterruptible="none"
      interruptible="true" interruptSensitivity="medium"
      dtmfDetection="true" applicationReconnect="true">
      <Parameter name="scenario" value="S1"/>
    </ConversationRelay>
  </Connect>
</Response>
```
Provider names and voices come from `content/voices.yaml` (to be created after the benchmark). `interruptible`/`interruptSensitivity` accepted values: check the live TwiML reference.

## 3. SSE events (to `web/`)

All events: `{ "v":1, "call_id": "...", "ts": "ISO-8601", "type": "...", "data": {...} }`. `call_id` is the Twilio CallSid for voice calls and the session id for the text twin. Schema file: `contracts/sse-event.schema.json`.

| type | data |
|---|---|
| `call.started` | `scenario_id, lang, call_number, memory_snapshot_summary` |
| `state.changed` | `state` (`disclosure|listening|thinking|speaking|paused|ended|error`) |
| `turn.user` | `idx, text, lang` |
| `turn.tags` | `idx, events[{code,evidence,delta}], fact_checks[{fact_id,stance}], promises[]` |
| `trust.changed` | `trust, stance, delta, reason_codes[]` (tagger codes plus `FACT_CONTRADICTION` and `MEMORY_*`, set by code) |
| `turn.meena.delta` | `idx, text_delta` |
| `turn.meena.completed` | `idx, text, latency_ms, interrupted:bool, filler_used:bool` |
| `turn.interrupted` | `idx, truncated_text, duration_until_interrupt_ms` |
| `safety.flag` | `kind (filter_trip|oos_advice|pause), idx` |
| `call.completed` | `outcome, duration_s, report_url` |
| `feedback.ready` | `report_url` |
| `usage.update` | `spent_usd, cap_usd, period` (`month`, UTC), `status` (`ok|warning|exhausted`, set by the server); admin only |

## 4. SQLite DDL (Python creates via migrations; WAL mode)

Applied from `server/app/infra/migrations/` at startup and recorded in `schema_migrations`. Change the schema only by adding a new numbered file.

```sql
CREATE TABLE callers   (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, last_seen TEXT);
CREATE TABLE calls     (id TEXT PRIMARY KEY, call_sid TEXT, caller_id TEXT NOT NULL REFERENCES callers(id),
                        scenario_id TEXT NOT NULL, lang TEXT NOT NULL, channel TEXT NOT NULL, -- pstn|browser|text
                        call_number INTEGER NOT NULL, started_at TEXT NOT NULL, ended_at TEXT,
                        outcome TEXT, trust_start REAL, trust_end REAL, duration_s INTEGER);  -- trust can be fractional
CREATE TABLE turns     (id INTEGER PRIMARY KEY, call_id TEXT NOT NULL REFERENCES calls(id), idx INTEGER NOT NULL,
                        role TEXT NOT NULL, text TEXT NOT NULL, lang TEXT, latency_ms INTEGER,
                        interrupted INTEGER DEFAULT 0, filler_used INTEGER DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE events    (id INTEGER PRIMARY KEY, call_id TEXT NOT NULL, turn_idx INTEGER NOT NULL,
                        code TEXT NOT NULL, evidence TEXT, delta REAL, confidence REAL);
CREATE TABLE facts_checked (id INTEGER PRIMARY KEY, call_id TEXT NOT NULL, turn_idx INTEGER NOT NULL,
                        fact_id TEXT NOT NULL, stance TEXT NOT NULL, evidence TEXT);
CREATE TABLE promises  (id INTEGER PRIMARY KEY, caller_id TEXT NOT NULL, call_id TEXT NOT NULL,
                        text TEXT NOT NULL, due_hint TEXT, status TEXT NOT NULL DEFAULT 'open', made_at TEXT NOT NULL);
CREATE TABLE traits    (caller_id TEXT NOT NULL, trait TEXT NOT NULL, set_at TEXT NOT NULL, PRIMARY KEY(caller_id, trait));
CREATE TABLE feedback  (call_id TEXT PRIMARY KEY, json TEXT NOT NULL, sms_text TEXT, sms_status TEXT, created_at TEXT NOT NULL);
CREATE TABLE flags     (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL);   -- kill_switch
CREATE TABLE usage     (day TEXT NOT NULL, calls INTEGER DEFAULT 0, seconds INTEGER DEFAULT 0, est_usd REAL DEFAULT 0, PRIMARY KEY(day));
CREATE INDEX idx_turns_call ON turns(call_id, idx);
CREATE INDEX idx_events_call ON events(call_id, turn_idx);
```

Retention job: delete `turns`, `events`, `facts_checked`, `feedback`, `calls` older than 7 days (keep aggregated `usage`); keep `promises`/`traits` for the same 7 days unless the caller continues.

## 5. Pydantic / JSON models (summary)

```python
class EventTag(BaseModel):
    code: Literal["OPEN_Q","AFFIRM","REFLECT","VALIDATE","ASK_PERMISSION","INFO_WITH_CONSENT",
                  "CHECK_UNDERSTANDING","ELICIT_DECISION_MAKERS","ADDRESS_PRACTICAL","RECOGNISE_REFUSAL",
                  "SAFETY_NET","FOUR_KEY_MESSAGES","PRESSURE","DISMISS_MYTH","OVERPROMISE",
                  "INFO_DUMP","PRESUMPTIVE_OVERRIDE","OUT_OF_SCOPE_ADVICE"]
    evidence: constr(max_length=80)
    confidence: confloat(ge=0, le=1) = 0.8

class FactClaim(BaseModel):
    fact_id: str
    stance: Literal["consistent","contradicts","unrelated"]
    evidence: constr(max_length=80) = ""

class PromiseTag(BaseModel):
    text: constr(max_length=120)
    due_hint: str | None = None

class SafetyTag(BaseModel):
    pause_request: bool = False
    asks_meena_for_medical_advice: bool = False
    abuse: bool = False
    off_topic: bool = False

class TurnTags(BaseModel):
    events: list[EventTag] = []
    fact_claims: list[FactClaim] = []
    promises: list[PromiseTag] = []
    safety: SafetyTag = SafetyTag()
```

`LEFT_ALONE` is computed by code at end, not tagged per turn.

## 6. Error codes

`KILL_SWITCH`, `RATE_LIMITED`, `BUDGET_EXHAUSTED`, `INVALID_SIGNATURE`, `TOKEN_EXPIRED`, `INVALID_REQUEST`, `NOT_FOUND`, `LLM_UNAVAILABLE`, `INTERNAL`.

## 7. Example payloads
Examples live in `contracts/examples/`, one per schema: `<name>.example.json`, `text-chat.example.ndjson` (one session, both directions) and `sse-stream.ndjson`. The web app mocks against these before the server exists.
