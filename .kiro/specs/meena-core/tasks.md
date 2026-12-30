# Tasks: Meena web console (Kiro)

Rules: one task = one PR on `kiro/<task>`; independent tasks can run in parallel waves; do not touch `server/`, `contracts/`, `content/fact_sheet.yaml`. Meter credits after T1 and T3 (see `docs/06-AGENT-WORKFLOW.md` §6).

- [ ] **T1 Scaffold and tokens** (R10): fresh Next.js 16 + Tailwind v4 + shadcn init; `tokens.css` from UI spec §2; app shell, top bar, footer, theme toggle; lint/typecheck/build scripts.
- [ ] **T2 Mock SSE and types** (R2,R3): `lib/sse.ts`, `lib/api.ts`, TS types generated from `contracts/`; mock replay from `contracts/examples/sse-stream.ndjson`; `useCallSession` reducer with unit tests.
- [ ] **T3 Orb (CSS/Motion)** (R4): all states, trust tint, reduced-motion; Storybook-like demo route `/dev/orb` (excluded from production nav).
- [ ] **T4 Judge console layout** (R1): desktop and mobile layouts, consent dialog, scenario/language selectors, controls, number display.
- [ ] **T5 Transcript and latency chip** (R2): bubbles, ✂ marker, streaming deltas, aria-live.
- [ ] **T6 Trust, events, facts panels** (R3): meter, chips, badges, tooltips.
- [ ] **T7 Voice SDK integration** (R1): `lib/voice.ts`, token fetch, connect/disconnect, mute, volume → orb; handle permissions and errors. Verify Twilio Voice SDK API names against current docs before coding.
- [ ] **T8 Report page** (R5): process bands, moments timeline, promises, SMS preview, call-again, forget-me.
- [ ] **T9 Memory page** (R6).
- [ ] **T10 About page + architecture diagram (SVG)** (R7).
- [ ] **T11 Admin page** (R8): token gate, kill switch confirm, budget, latency histogram (shadcn chart), health.
- [ ] **T12 Text twin page** (R9).
- [ ] ~~**T13 WebGL orb (optional)** (R4): ElevenLabs UI Orb behind flag after reading its LICENSE; mid-range phone test; keep fallback.~~ **Cut** (30 Dec 2026). The CSS/Motion orb from T3 is the only orb.
- [ ] **T14 Polish and QA** (R10): Lighthouse, axe, Playwright screenshots (3 viewports × light/dark), fix findings.
- [ ]* ~~**T15 Demo mode**: scripted replay switch for rehearsing the video layout without the server (never used as the submitted demo).~~ **Cut** (30 Dec 2026). `NEXT_PUBLIC_MOCK=1` already replays the fixtures for rehearsal.

Dependency waves: Wave 1 = T1; Wave 2 = T2, T3; Wave 3 = T4, T5, T6, T7 (T7 needs server token contract), T10; Wave 4 = T8, T9, T11, T12; Wave 5 = T14 (T13 cut).
