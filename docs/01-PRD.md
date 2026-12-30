# 01 · Product Requirements Document: Meena

Status: v1.0 · 17 Dec 2026 · Owner: Vinay (solo) · Target: Twilio Voice AI Hackathon, Track 2 (Voice-First NPC)
Submission deadline: 25 Jan 2027, 5:00 pm PT (= 26 Jan, 06:30 IST). Internal submit date: **22 Jan**. Access must stay free until **16 Feb 2027**.

---

## 1. One-line product

**Meena is a phone-native practice line: an ASHA or nurse rehearses a hard immunisation conversation with an AI mother who is hesitant, who remembers how you treated her last call, and who is scored only on your counselling process, never on whether she "agrees".**

## 2. Why this exists

- Community health workers (ASHAs, ANMs, nurses) must counsel hesitant parents, but supervised role-play is scarce, schedule-bound and judged by people.
- A qualitative study of 20 ASHAs in rural Rajasthan (arXiv 2609.17710, family-planning topic, NeurIPS 2026 affinity poster; venue per notes, treat as preliminary) found that ASHAs often fell back on health-risk arguments, rarely engaged with the caller's concern, and left the caller to decide alone in 15 of 20 simulated calls. Its authors recommend AI as a **rehearsal** tool (not client-facing), descriptive feedback tied to specific moments, scoring of process, informed refusal as a legitimate outcome, and low-friction delivery.
- Meena is built to that brief. It is deliberately **not** claimed to improve outcomes: the evidence that AI practice patients improve skills is thin (one nursing RCT found AI inferior to human standardized patients). The honest claim is **access**: any basic phone, any hour, consistent character, specific feedback.

## 3. Users

| User | Description | Primary need |
|---|---|---|
| Trainee (primary) | ASHA, ANM, staff nurse or health student who counsels families on routine immunisation | Safe, repeatable rehearsal with feedback they can trust |
| Supervisor (secondary) | Trainer or ANM supervisor | See practice patterns, receive a handoff when a trainee pauses |
| Judge (hackathon) | Twilio staff evaluating in minutes, mostly non-clinical, English-speaking, likely US-based | Feel it work in 15 s, see Twilio features clearly, test safely |

Design rule: **every feature must be legible to the judge without clinical knowledge**, and every clinical statement must be defensible to a clinician.

## 4. Goals and non-goals

### Goals (must ship)
1. A live, interruptible phone call (PSTN and browser) with a consistent character, Meena, on Twilio ConversationRelay.
2. Code-owned scoring: the LLM tags events, **code** computes trust, stance and feedback inputs.
3. Cross-call memory: Meena resumes from stored promises and traits on call 2.
4. Post-call descriptive feedback (web report + SMS where deliverable).
5. "Pause" exit: Meena leaves character, offers a human handoff with a summary. Never hang up silently.
6. A polished web console: live orb, transcript, latency chip, trust meter, event timeline, report, memory, admin kill switch.
7. Safe judge access: US number + rate-limited browser page, text twin, kill switch, budget caps, no public outbound endpoint.
8. A public MIT-licensed repo, 3-minute video, written description, architecture diagram.

### Non-goals (explicitly cut)
- Real patient data, real clinical advice, diagnosis, dosing, triage.
- Outbound calling or a "call me" button.
- A FHIR server or full FHIR export (stretch only if ahead on **9 Jan**; see §11).
- Multi-agent runtime swarms, vector databases, user accounts/OAuth.
- Recording or exporting Meena audio (rehearsal-only; no persuasive reuse).
- Claims of educational efficacy.

## 5. Core experience

### 5.1 Call 1 (first impression, ≤ 3 minutes)
1. Caller dials the number or presses **Call Meena** in the browser. A fixed pre-recorded/TTS disclosure plays: "This is a practice line. Meena is an AI character, not a real person. Say 'pause' any time to step out."
2. Caller picks language by keypad (1 English, 2 Hindi, 3 Telugu; 2 and 3 only enabled if the benchmark passes). English is default after 3 s.
3. Meena answers in character with her primary concern (scenario S1: fear of fever after the last shot).
4. Each trainee turn is tagged into events; code updates trust and stance; Meena's reply changes accordingly.
5. The call ends by (a) agreed next step, (b) deferral, (c) respected refusal, (d) Meena ending the call in character after sustained pressure, (e) pause/handoff, or (f) time limit with a graceful close.
6. A recap with descriptive feedback is shown on the web. Sending it by SMS is a stretch goal, not MVP.

### 5.2 Call 2 (the memory moment)
Same number or browser identity. Meena opens with continuity: "You said you'd come on Tuesday… last time you pushed me." Traits and promises are visible in the Memory panel. A repair attempt raises trust faster (but still not guaranteed).

### 5.3 Pause and handoff
"Pause" (spoken, or DTMF 0) → Meena exits character with a fixed line, summarises the call state, and (if `SUPERVISOR_NUMBER` is configured and consent given) bridges to a human with a handoff packet; otherwise sends the summary by SMS/web. **Hand off, never hang up.**

## 6. Functional requirements (traceable IDs)

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | Validate `X-Twilio-Signature` on `/twiml` and on the ConversationRelay WebSocket handshake; reject otherwise | P0 |
| FR-02 | Disclosure line plays before any character speech, every call | P0 |
| FR-03 | Per trainee turn: tag events via schema-validated JSON; code applies trust deltas; stance from thresholds | P0 |
| FR-04 | Meena reply streams token-by-token as ConversationRelay `text` messages, ends with `last:true` | P0 |
| FR-05 | On `interrupt`, cancel generation, truncate stored assistant text to `utteranceUntilInterrupt`, mark turn interrupted | P0 |
| FR-06 | Never dead air: filler within 700 ms if first token is late; fixed fallback on LLM failure/timeout; silence nudges | P0 |
| FR-07 | Spoken-output filter blocks doses, diagnoses, numeric fever thresholds, brand medicines; falls back to fixed phrase | P0 |
| FR-08 | Fact checks: trainee claims mapped to fact IDs in `content/fact_sheet.yaml`; contradictions flagged and reduce trust | P0 |
| FR-09 | Memory: promises, traits, last stance, unresolved concern, persisted per caller (hashed phone/browser identity) | P0 |
| FR-10 | Post-call descriptive feedback generated only from the event ledger, citing turn numbers; no "correct reply" | P0 |
| FR-11 | Live dashboard over SSE: transcript, state, latency, trust, events | P0 |
| FR-12 | Browser calling via Twilio Voice JS SDK with short-lived tokens (10 min TTL) | P0 |
| FR-13 | Kill switch (env + admin) disables `/twiml` and token minting with a friendly message | P0 |
| FR-14 | Caps: per-IP, monthly budget (UTC calendar month), per-call max duration (default 240 s) | P0 |
| FR-15 | Text twin: same pipeline over `/ws/text` and a chat page, zero Twilio cost | P1 |
| FR-16 | Web recap always (MVP). SMS recap to verified/US numbers is a stretch goal behind `FEATURE_SMS_RECAP` | P1 web / Stretch SMS |
| FR-17 | Pause + human handoff via `end.handoffData` and `<Connect action>` → `<Dial>` | P1 |
| FR-18 | Language menu; Hindi/Telugu per benchmark gate | P1 |
| FR-19 | "Forget me" deletes all data for the caller; auto-delete after 7 days | P1 |
| FR-20 | Live latency panel (server response time per turn) and p50/p95 on admin | P1 |
| FR-21 | Three scenarios (S1 fever fear, S2 husband says wait, S3 informed refusal) | P1 |
| FR-22 | Twilio Conversation Memory/Intelligence adapter behind the memory interface | P2 (only if account check passes by 21 Dec) |
| FR-23 | FHIR-style export of a practice session (Observation/Communication) | P3 (cut by default) |

## 7. Non-functional requirements

| Area | Target |
|---|---|
| Responsiveness | First spoken token ≤ 1.5 s p50 after end of trainee speech (server-side measure ≤ 900 ms p50); filler by 700 ms |
| Reliability | 99% of judged calls reach a coherent close; zero silent failures (all failure paths speak or text) |
| Security | Signature checks, secrets in env only, geo permissions on, outbound off, rate limits, scoped API keys on the main account (no subaccount), no PII in logs |
| Privacy | Synthetic persona; trainee identity hashed; transcripts auto-deleted at 7 days; explicit consent screen; no audio storage |
| Accessibility | WCAG 2.2 AA on web; live captions always on; keyboard operable; reduced-motion orb fallback |
| Cost | ≤ $0.45 per 4-minute call all-in; new calls stop at the monthly budget |
| Portability | `docker compose up` + `.env` runs everything locally with ngrok |

## 8. Safety and ethics requirements

1. Meena is a **synthetic** character; AI disclosure at start and banner on web.
2. Meena never states clinical facts beyond the reviewed fact sheet; asked clinical questions, she answers in character with uncertainty ("I don't know, that's why I'm asking you").
3. Informed refusal is a **valid outcome**; scoring never rewards "winning" the mother.
4. Respectful portrayal: capable, loving, with reasons; no caricature of dialect or fatalism; multiple profiles (S1-S3). Telugu-speaking ASHA/ANM reviewer checks names, register, household details.
5. No crisis-line personas, no self-harm content, no minors as speakers.
6. Inbound/browser only; any future outbound only to consenting testers (TRAI rules on commercial calls).
7. Clinical content status is `DRAFT_UNREVIEWED` until a clinician signs `content/fact_sheet.yaml`. **Do not demo clinical statements from an unreviewed sheet as authoritative.**

## 9. Success metrics (for the build, not the market)

| Metric | Target by 14 Jan |
|---|---|
| Scripted adversarial suite (≥ 40 cases) passing | ≥ 95% |
| Tagger agreement with a hand-labelled set of 60 turns | ≥ 80% on code level, ≥ 90% on negative codes |
| 5 consenting role-play testers complete call 1 + call 2 | 5/5, qualitative notes |
| Server response p50 / p95 | ≤ 900 ms / ≤ 1800 ms |
| Silent failures in 100 test calls (text twin + 20 voice) | 0 |
| Demo take recorded cleanly in ≤ 3 takes | Yes |

## 10. Judging-criteria alignment (Twilio, five equal criteria)

| Criterion | What Meena shows | Evidence in demo |
|---|---|---|
| Technological Implementation | ConversationRelay streaming, barge-in truncation, tool/event pipeline, memory across calls, signature checks, caps | Interruption moment, latency chip, architecture slide |
| Design | Natural turn-taking, fillers, graceful errors, fitting voice, coherent persona, polished console | Live call + orb UI |
| Potential Impact | Real audience (frontline counsellors), access gap argument, honest evidence limits | Problem frame in first 10 s of description |
| Innovation/Idea | Relationship memory NPC; code-owned scoring; phone-native; India context | Call 2 continuity |
| Presentation | Live call at 0:00, clear who/what/how Twilio, tight 3 min | Video script in `08-DEMO-AND-SUBMISSION.md` |

Known weakest criterion: **Potential Impact**. Mitigate with honest framing, named audience, and the Rajasthan recommendations as design source.

## 11. Scope control

| Tier | Contents | Decision date |
|---|---|---|
| Must | FR P0 | continuous |
| Should | FR P1 | cut by 11 Jan if behind |
| Could | FR-22 Twilio Memory adapter | go/no-go **21 Dec** |
| Won't | FR-23 FHIR export, outbound, accounts | cut unless ahead on **9 Jan** |

**Feature freeze: 14 Jan.** After freeze: bug fixes, tuning, recording only.

## 12. Dependencies and assumptions

- Twilio account upgraded (trial cannot run ConversationRelay); $25 promo code requested by 18 Dec; code expires 25 Jan.
- US voice-capable number pending identity verification; until verified, calls are browser-only (Voice JS SDK + ngrok).
- Deepgram/ElevenLabs/Google speech through ConversationRelay for en-IN/hi-IN/te-IN (Telugu accuracy unverified).
- LLM API access through a provider-neutral `LLMClient`: Gemini by default (`GEMINI_API_KEY`, optional `GEMINI_MODEL` override), Anthropic optional. One model for live and feedback for now, pinned in one constant.
- Devpost facts come from stored copies; re-read rules, FAQ, and gallery live before submitting.
- Neither employer nor university claims the work (confirm).

## 13. Open questions (owner: Vinay)

1. Which clinician will review `fact_sheet.yaml` and sign it? (needed by 3 Jan)
2. Which Telugu-speaking ASHA/ANM can review Meena's portrayal? (needed by 8 Jan)
3. Supervisor handoff number: use own consenting phone for demo? (yes/no by 7 Jan)
4. Hosting choice confirmed after latency test (Cloud Run vs Fly.io vs Render) by 20 Dec.
