# Third-party notices (template: complete as you add dependencies)

This project is MIT-licensed. For every third-party component copied or installed, record name, source, version, licence, and what it is used for. Keep NOTICE files where Apache-2.0 requires them.

| Component | Source | Version | Licence | Use | Verified LICENSE file read? |
|---|---|---|---|---|---|
| shadcn/ui | github.com/shadcn-ui/ui | | MIT | UI primitives | ☐ |
| Radix UI | github.com/radix-ui/primitives | | MIT | primitives | ☐ |
| Tailwind CSS | github.com/tailwindlabs/tailwindcss | | MIT | styling | ☐ |
| Motion | github.com/motiondivision/motion | | MIT | animation | ☐ |
| Recharts (via shadcn chart) | github.com/recharts/recharts | | MIT | charts | ☐ |
| lucide | github.com/lucide-icons/lucide | | ISC | icons | ☐ |
| Magic UI (components used) | github.com/magicuidesign/magicui | | MIT | CTA polish | ☐ |
| ElevenLabs UI Orb (optional) | github.com/elevenlabs/ui | | MIT per page copy | orb | ☐ read LICENSE before use |
| LiveKit Agents UI visuals (optional) | github.com/livekit/components-js | | Apache-2.0 (npm) | visualiser | ☐ read LICENSE, NOTICE |
| shadcn AI Elements | via shadcn registry | | Apache-2.0 (npm) | message bubbles | ☐ |
| @twilio/voice-sdk | npm | | Apache-2.0 (npm; verify) | browser calling | ☐ |
| twilio (Python) | PyPI | | MIT | Twilio helpers | ☐ |
| FastAPI, pydantic, uvicorn | PyPI | | MIT/BSD | server | ☐ |
| google-genai (Python) | PyPI | | Apache-2.0 (verify) | default LLM client | ☐ |
| anthropic (Python, optional) | PyPI | | MIT (verify) | optional LLM client | ☐ |
| Geist, Noto Sans Telugu/Devanagari | fonts | | OFL | typography | ☐ |

Not used (licence conflict with a public OSI-licensed repo): Aceternity UI, React Bits, Origin UI repo root (AGPL-3.0), Tremor (React 18 peer).

## AI tools used and their principal uses (disclosure)
- Claude Code: server implementation, integration.
- Codex: adversarial tests, code review, security review.
- Kiro: specifications and frontend implementation.
- LLM at runtime via the provider-neutral `LLMClient`: Google Gemini (default) or Anthropic Claude (optional): tagger, persona, feedback writer.
Human-authored: product idea decisions, clinical wording review, demo narration, Devpost description.

## Data sources for content
See `content/fact_sheet.yaml` (MoHFW, NHM). Content status: DRAFT_UNREVIEWED unless signed.
