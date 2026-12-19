# Requirements: Meena web console (Kiro-owned frontend)

Scope: `web/` only. Server and contracts are inputs. Full product requirements: `docs/01-PRD.md`. Notation: EARS-style acceptance criteria (verify against Kiro's current spec template; keep the content, adapt the format if needed).

## R1 · Judge console
**User story:** As a judge, I want to start a call with Meena from my browser and see what is happening, so that I can evaluate the voice agent in under a minute.
- WHEN the page loads, THE console SHALL show the orb in `idle`, a consent checkbox, scenario and language selectors, the phone number, and a "Call Meena" button disabled until consent is ticked.
- WHEN the user ticks consent and presses Call, THE console SHALL request microphone permission, fetch a token from `/api/voice/token`, and connect via the Twilio Voice SDK.
- WHILE a call is active, THE console SHALL show state label, remaining time, mute, pause and end controls.
- WHEN the server reports kill switch or rate limit, THE console SHALL show the `busy` state with a link to the text twin.
- IF microphone permission is denied, THEN THE console SHALL explain how to enable it and offer the text twin.

## R2 · Live transcript
- WHEN a `turn.user` or `turn.meena.delta` event arrives, THE transcript SHALL append or extend the bubble within 100 ms.
- WHEN a `turn.interrupted` event arrives, THE transcript SHALL truncate Meena's bubble with an ellipsis and insert a ✂ marker.
- THE transcript SHALL use `aria-live="polite"` and never steal focus.
- WHEN a `turn.meena.completed` event arrives, THE bubble SHALL show a latency chip labelled "server response time".

## R3 · Trust, events, facts
- WHEN `turn.tags` arrives, THE console SHALL show event chips with code label, evidence on hover, and Δ trust.
- WHEN `trust.changed` arrives, THE trust meter SHALL ease to the new value and show the stance label; tooltip: "A simulation variable. Not your score."
- WHEN a fact claim arrives, THE console SHALL show a badge "Consistent with F##" or "Conflicts with F##" with the source link.

## R4 · Orb
- THE orb SHALL reflect `listening`, `thinking`, `speaking`, `interrupted`, `paused`, `ended`, `error`, `busy`.
- WHERE `prefers-reduced-motion` is set, THE orb SHALL use a static gradient and opacity changes only.
- WHERE WebGL is unavailable or the device is low-power, THE orb SHALL use the CSS/Motion fallback.
- THE orb tint SHALL move from cool to warm as trust rises.

## R5 · Post-call report
- WHEN `call.completed` arrives, THE console SHALL offer "View report"; the report page SHALL show outcome, one strength, up to two try-differently moments with turn citations, four process bands, moments timeline, fact checks, promises, SMS recap preview.
- THE report SHALL NOT show letter grades, pass/fail, or a single "correct reply".
- THE report SHALL include "This practice tool has not been shown to improve outcomes."

## R6 · Memory page
- THE memory page SHALL list traits, promises (open/kept/broken), last summary and call history with a trust sparkline.
- WHEN the user confirms "Forget me", THE page SHALL call `DELETE /api/memory` and show an empty state.

## R7 · About page
- THE about page SHALL include architecture diagram, Twilio products used, safety statements, honest limits, data handling, licences, and a 60-second judge test path.

## R8 · Admin
- WHERE a valid admin token is supplied, THE admin page SHALL show kill switch toggle (with confirm), budget meter, calls today, error counts, p50/p95 latency, health checks.
- IF no valid token, THEN THE admin page SHALL return a 401 page without leaking structure.

## R9 · Text twin
- THE `/text` page SHALL provide a chat UI over `/ws/text/{session}` with the same state, events and trust panels.

## R10 · Quality
- THE console SHALL meet WCAG 2.2 AA, Lighthouse a11y ≥ 95 and mobile performance ≥ 80.
- THE console SHALL work at 390x844, 768x1024 and 1440x900 in light and dark.
- THE console SHALL never display raw errors; messages are plain-language and offer a next step.
- THE console SHALL record third-party components in `THIRD_PARTY_NOTICES.md`.
