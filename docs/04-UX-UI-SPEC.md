# 04 · UX / UI Specification

Goal: a judge should think **"this is a real product"** within 5 seconds on a phone or laptop, understand what Meena does in 15, and be able to test it safely in 60.

## 1. Design principles

1. **The call is the hero.** The orb and live transcript are always visible; everything else supports them.
2. **Show the machinery honestly.** Latency chip, event chips and trust meter make the "code owns the state" idea visible. Label latency as *server response time*, not mouth-to-ear.
3. **Warm, calm, respectful.** This is about dignity for frontline workers and a mother. No gamified scoring, confetti or "you failed".
4. **Describe, don't grade.** Feedback language is observational. No letter grades, no pass/fail.
5. **Accessible by default.** Captions always on, keyboard operable, high contrast, reduced-motion fallback.
6. **Works on a mid-range phone.** Orb has a CSS fallback; no heavy assets.

## 2. Visual language: "Calm clinic at dusk"

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | #FAF7F2 (warm paper) | #0E1522 (ink) | page |
| `--surface` | #FFFFFF | #151F32 | cards |
| `--surface-2` | #F2EDE4 | #1B2840 | subtle fills |
| `--text` | #14213D | #EAF0FA | body |
| `--muted` | #5B6678 | #9AA8C0 | secondary |
| `--primary` | #0F766E (teal) | #2DD4BF | actions, trainee |
| `--accent` | #F59E0B (saffron) | #FBBF24 | Meena warmth, highlights |
| `--danger` | #B42318 | #F97066 | kill switch, errors |
| `--success` | #15803D | #4ADE80 | kept promise |
| `--cool` / `--warm` | #64748B → #F59E0B | same | orb tint from guarded → open |

Contrast: verify all text pairs ≥ 4.5:1 (use a contrast checker in CI or by hand).
Radius 16 px cards, 12 px controls; soft 1-2 layer shadows; 1 px hairline borders (`--text` at 8% opacity).
Type: **Geist** (UI), **Geist Mono** (numbers, latency), **Noto Sans Telugu / Noto Sans Devanagari** (OFL) for scripts. Scale: 12/14/16/20/28/40. Verify font licences at scaffold time.
Motion: 150-250 ms; springs for orb/state; no animation > 400 ms except orb idle. `prefers-reduced-motion` → static gradient orb + opacity changes only.
Iconography: lucide.

## 3. Information architecture

```
/            Judge console (call + live view)       ← the demo
/text        Text twin (same pipeline)
/report/[id] Post-call report
/memory      What Meena remembers (promises, traits, history)
/about       How it works, Twilio products used, safety, honest limits, licences
/admin       Kill switch, budget, health, latency (token-gated)
```

Top bar: wordmark **Meena**, tabs (Practice · Memory · About), badge "AI character · practice only", theme toggle. Footer: repo link, licence, "Not medical advice".

## 4. Screens

### 4.1 `/` Judge console (desktop)

```
┌────────────────────────────────────────────────────────────────────────────┐
│ Meena   Practice  Memory  About                    [AI practice only] ◐    │
├───────────────────────────────┬────────────────────────────────────────────┤
│  Rehearse the hard           │  LIVE TRANSCRIPT                             │
│  immunisation conversation   │  Meena  "I told the other didi already…"     │
│                              │         ⏱ 0.8 s                               │
│        ╭───────────╮         │  You    "Can I ask what worries you?"        │
│        │   ORB     │         │         ✓ OPEN_Q  +4                          │
│        ╰───────────╯         │  Meena  "He had fever last time."   ⏱ 0.9 s  │
│     Listening… 02:14 left    │  ✂ interrupted at "…last time he"            │
│  [Mute] [Pause] [End]        │ ───────────────────────────────────────────  │
│                              │  TRUST  ▓▓▓▓▓░░░░░  Meena is listening       │
│  Scenario ▾  S1 Fever fear   │  (simulation, not your score)                 │
│  Language ▾  English         │  EVENTS  OPEN_Q · REFLECT · ASK_PERMISSION    │
│  ☑ I understand Meena is an  │  FACTS   ✓ F01 consistent                     │
│    AI; practice only         │                                              │
│  [ Call Meena ]  or dial +1… │  LATENCY p50 0.9 s · last 0.8 s               │
└───────────────────────────────┴────────────────────────────────────────────┘
```

**States** (drive orb, label, and controls):

| State | Orb | Label | Controls |
|---|---|---|---|
| `idle` | slow breathing, cool tint | "Ready" | Call enabled after consent |
| `connecting` | pulse | "Connecting…" | End |
| `disclosure` | steady | "Practice line. Meena is an AI character." | Pause, End |
| `listening` | ring reacts to **input volume** | "Listening…" | Mute, Pause, End |
| `thinking` | shimmer | "Meena is thinking…" | same |
| `speaking` | waveform driven by **output volume** | "Meena" | same |
| `interrupted` | brief cut + ripple | "You cut in" | same |
| `paused` | dims, cool | "Stepped out of character" | Handoff, End |
| `ended` | settles | "Call ended · View report" | CTA to `/report/[id]` |
| `error` | amber flicker | plain-language error + fallback (text twin) | Retry |
| `busy` (kill switch) | grey | "Demo is resting · use the text version" | Text twin link |

Orb tint interpolates `--cool` → `--warm` with trust (low = cool slate, high = warm saffron). Audio levels come from the Twilio Voice SDK `volume` event (verify exact event signature at integration; fall back to simulated level from SSE `state` if not available).

### 4.2 Mobile (≤ 640 px)
Single column: orb + state + big primary button; transcript below as a bottom sheet (drag up); trust meter becomes a thin bar under the orb; events as horizontally scrolling chips; controls fixed at bottom (thumb reach). "Dial instead" shows the number as a `tel:` link.

### 4.3 Pre-call modal / consent
- Plain-language: "Meena is an AI character for practice. Don't share real patient information. Calls may be limited for cost."
- Language chips (EN default; HI/TE visible only if enabled by `FEATURE_LANG_*`).
- Mic permission explainer; test mic button with level bar.

### 4.4 `/report/[id]`

Sections (top to bottom):
1. **Header**: scenario, duration, outcome label (e.g. "Deferred with a plan"), call number ("Call 2 with Meena").
2. **What went well** (one strength) and **Try differently** (≤ 2 moments) with turn citations; each moment is a clickable chip that scrolls the transcript.
3. **Four process bars** (Exploring, Permission & information, Decision & practicalities, Closing) shown as descriptive bands (Not yet / Emerging / Consistent), not scores. A small "How this is calculated" popover shows event counts.
4. **Moments timeline**: horizontal turn strip with event dots and trust sparkline.
5. **Fact checks**: badges with fact IDs and source links.
6. **Promises**: made / kept / open list.
7. **SMS recap preview** card (what was or would be sent).
8. Actions: **Call again** (call 2), **Forget my data**, **Copy summary**.
Note banner: "This practice tool has not been shown to improve outcomes."

### 4.5 `/memory`
- "What Meena remembers about you": traits as chips, promises as checklist (open/kept/broken), last summary, call history timeline with trust sparkline.
- Explain simply: "Meena remembers so practice feels like a relationship, not a quiz."
- **Forget me** button with confirm dialog.

### 4.6 `/about`
Architecture diagram (SVG, same as video), Twilio products used with one line each, safety box (AI disclosure, no advice, informed refusal valid), honest limits (evidence is thin; unreviewed content flagged), data handling, licences and third-party notices, "Judges: test in 60 seconds" (3 steps).

### 4.7 `/admin` (token-gated)
Kill switch toggle (big, red, confirm), budget meter (spent vs daily cap), calls today, active calls, error counts, latency histogram p50/p95, health checks (Twilio creds, LLM, DB), recent filter trips. Layout reference: `satnaing/shadcn-admin` pattern (MIT).

## 5. Components and sources (verify licences at scaffold time)

| Need | Use | Source | Notes |
|---|---|---|---|
| Primitives | **shadcn/ui** + Radix | shadcn-ui/ui (~128k stars at research time, MIT) | Run a fresh `npx shadcn@latest init`; do not paste old snippets; keep one primitive library |
| App shell/layout | Next.js 16 dashboard starter (Kiranism) and/or `satnaing/shadcn-admin` | MIT | Use as structure reference; do not ship unused routes |
| Voice orb | **ElevenLabs UI Orb** (WebGL, `agentState`, volume props) | elevenlabs/ui (~2.5k stars, MIT per page copy; **read LICENSE**) | Adds three + react-three-fiber; must have **CSS/Motion fallback**; test on mid-range phone |
| Audio visualiser | LiveKit Agents UI (Bar/Wave/Radial/Aura) | livekit/components-js `packages/shadcn` (Apache-2.0 for npm packages; **read LICENSE**) | Copy only visual parts; feed Twilio volume yourself |
| Conversation bubbles | **shadcn AI Elements** (Conversation, Message) | Vercel AI Elements (npm Apache-2.0; repo notes deprecation late Nov 2026 → use shadcn registry version) | Follow current docs |
| CTA polish, number tickers | Magic UI (~23.6k stars, MIT) | magicuidesign/magicui | Button shine/Number Ticker only; verify Tailwind v4/React 19 |
| Charts | shadcn chart (Recharts 3) | MIT | Latency histogram, trust sparkline |
| Animation | Motion (~36.7k stars, MIT) | motiondivision/motion | |
| Icons | lucide (ISC) | | |
| Playback | wavesurfer.js (BSD-3) | **only if** audio playback is added (default: none, no audio storage) | |
| Browser calling | `@twilio/voice-sdk` | npm; confirm package/licence | Token from `/api/voice/token` |

**Avoid** (licence conflicts with a public OSI-licensed repo): Aceternity UI (custom licence restricting redistribution), React Bits ("MIT + Commons Clause", not OSI), Origin UI repo root (AGPL-3.0; only `apps/origin` and `apps/ui` are MIT), Tremor (React 18 peer; last npm publish Jan 2025).

Attribution: record every third-party UI source, version and licence in `THIRD_PARTY_NOTICES.md`; include NOTICE files where Apache-2.0 requires.

## 6. Interaction details

| Interaction | Behaviour |
|---|---|
| Call button | Disabled until consent + mic permission; shows spinner under 300 ms feedback |
| Pause | Spoken "pause" or button; UI dims, shows handoff card with summary and supervisor option |
| Interruption | ✂ marker inserted in the transcript at the cut point; Meena bubble truncates with an ellipsis |
| Event chips | Slide in 200 ms after turn tag arrives; hover shows evidence quote and Δ trust |
| Latency chip | Per Meena bubble: server response time; tooltip "time from your last word received to Meena's first word sent" |
| Trust meter | Eases to new value; tooltip: "A simulation variable. Not your score." |
| Errors | Always human: "The line dropped. Try again or use the text version." |
| Live updates | SSE with auto-reconnect; show "reconnecting…" pill |

## 7. Copy and microcopy rules

- Plain language, ≤ 12 words per button/label. Avoid "patient", "score", "fail".
- Always say "practice", "character", "AI".
- Numbers: show `0.9 s` not `912 ms` in primary UI (ms in admin).
- Error voice: calm, first person ("I couldn't reach the line…").

## 8. Accessibility checklist

- Live transcript has `aria-live="polite"`; events announced sparingly.
- All controls reachable by Tab in logical order; focus ring visible; no keyboard trap.
- Orb is decorative (`aria-hidden`) with text state label as the accessible name.
- Colour never the only signal (trust has number + label).
- Reduced motion honoured; dark mode tested.
- Language attributes set (`lang="te"` for Telugu content).

## 9. Visual QA gates (Codex + you)

1. Screenshots at 390×844, 768×1024, 1440×900, light/dark, for each screen state.
2. Lighthouse accessibility ≥ 95; performance ≥ 80 on mobile profile (orb fallback on).
3. First meaningful paint ≤ 2 s on throttled 4G.
4. No layout shift when transcript grows.
5. Demo take screenshot review: no empty states, no placeholder text.

## 10. Build order (Kiro-led, see `06-AGENT-WORKFLOW.md`)

1. Scaffold + tokens + shell (day 1).
2. Judge console with mocked SSE (day 2-3), orb fallback first, WebGL orb second.
3. Report, memory, about, admin (days 4-6) with fixtures from `contracts/examples/`.
4. Wire to real SSE/API as the server lands (from 23 Dec).
5. Polish pass 4-10 Jan; QA pass 11-14 Jan.
