---
inclusion: fileMatch
fileMatchPattern: "web/**"
---
# Web rules (loaded only when editing web/)

- Follow `docs/04-UX-UI-SPEC.md` tokens, states and copy rules. Latency is labelled "server response time".
- Orb: build the CSS/Motion fallback first, WebGL orb second, behind a feature flag; respect `prefers-reduced-motion`.
- Transcript: `aria-live="polite"`, ✂ marker for interruptions, never block the UI on SSE reconnects.
- Captions always on. Colour is never the only signal. Provide `lang` attributes for Telugu/Hindi content.
- Feedback copy describes behaviour; no grades, no "fail".
- Test at 390x844, 768x1024, 1440x900, light and dark.
