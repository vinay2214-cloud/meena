# Design: Meena web console

Source of truth for visual and interaction detail: `docs/04-UX-UI-SPEC.md`. Data contracts: `contracts/` and `docs/05-API-AND-DATA-CONTRACTS.md`.

## Architecture
- Next.js 16 App Router, React 19, TypeScript strict, Tailwind v4 tokens in `web/styles/tokens.css`, shadcn/ui components generated into `web/components/ui`.
- State: a single `useCallSession` hook consuming SSE and Twilio Voice SDK events, exposing a reducer-driven state machine (`idle → connecting → disclosure → listening ⇄ thinking ⇄ speaking → paused/ended/error/busy`).
- Data: `lib/api.ts` (typed fetch), `lib/sse.ts` (EventSource with backoff and "reconnecting" pill), `lib/voice.ts` (Twilio Voice SDK wrapper; volume callbacks feed the orb).
- Mock mode: `NEXT_PUBLIC_MOCK=1` replays `contracts/examples/sse-stream.ndjson` so UI work does not depend on the server.

## Components
| Component | Notes |
|---|---|
| `Orb` | Props: `state`, `inputLevel`, `outputLevel`, `trust`. CSS/Motion fallback first; WebGL variant (ElevenLabs UI Orb) behind `NEXT_PUBLIC_ORB_WEBGL=1` after licence is read |
| `CallControls` | Mute, Pause, End; keyboard shortcuts (M, P, Esc) with visible hints |
| `Transcript` | Bubbles via AI Elements pattern; ✂ marker; latency chip |
| `TrustMeter` | Number + label + tooltip; tint tokens |
| `EventChips` | Slide-in; evidence on hover/focus |
| `FactBadges` | Fact IDs with source popover |
| `ConsentDialog` | Plain-language consent, mic test |
| `ReportView`, `ProcessBands`, `MomentsTimeline` | Descriptive bands: Not yet / Emerging / Consistent |
| `MemoryPanel` | Traits, promises, history sparkline |
| `AdminPanel` | Kill switch, budget, latency histogram, health |

## Layout
Desktop two-column (call left, live panels right); mobile single column with bottom-sheet transcript and fixed bottom controls. Breakpoints: 640 / 1024.

## States and edge cases
- SSE drop: keep UI, show pill, auto-reconnect with backoff; on reconnect fetch `/api/calls/{id}` to resync.
- Out-of-order events: order by `idx` then `ts`.
- Call ends unexpectedly: move to `ended`, link to partial report.
- Kill switch mid-call: current call finishes; new calls blocked.

## Security
- No secrets in client; only public config from `/api/config`. Admin token held in memory/session storage; never in URL.
- Token endpoint calls rate-limited; do not retry in a tight loop.

## Testing
Playwright with mocked SSE per route; axe checks; screenshot baselines for the demo path in light/dark at three viewports.
