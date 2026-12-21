# Third-party notices (template: complete as you add dependencies)

This project is MIT-licensed. For every third-party component copied or installed, record name, source, version, licence, and what it is used for. Keep NOTICE files where Apache-2.0 requires them.

| Component | Source | Version | Licence | Use | Verified LICENSE file read? |
|---|---|---|---|---|---|
| Next.js | github.com/vercel/next.js | 16.5.3 | MIT | web framework (`web/`) | ☑ `license.md` |
| React, React DOM | github.com/facebook/react | 19.3.1 | MIT | UI runtime | ☑ `LICENSE` |
| shadcn/ui | github.com/shadcn-ui/ui | CLI 4.24.1, style `radix-nova` | MIT | UI primitives generated into `web/components/ui` (fresh `shadcn init`) | ☑ `LICENSE.md` |
| cn | github.com/shadcn-ui/cn | 0.5.2 | MIT | class-name merging (installed by shadcn init) | ☑ `LICENSE` |
| class-variance-authority | github.com/joe-bell/cva | 0.7.1 | Apache-2.0 | component variants (installed by shadcn init); no NOTICE file shipped | ☑ `LICENSE` |
| tw-animate-css | github.com/Wombosvideo/tw-animate-css | 1.5.0 | MIT | animation utilities (installed by shadcn init) | ☑ `LICENSE` |
| next-themes | github.com/pacocoursey/next-themes | 0.4.6 | MIT | light/dark theme switching | ☑ `license.md` |
| Vitest (dev only) | github.com/vitest-dev/vitest | 5.1.2 | MIT; bundled code BSD-3-Clause/ISC/MIT | web unit tests; brings Vite 8.4.4, Rolldown 1.5.1, chai 6.3.0 (MIT) and expect-type 1.4.0 (Apache-2.0) | ☑ `LICENSE.md` incl. bundled-licence list; transitive licences checked with `pnpm licenses list` |
| Radix UI | github.com/radix-ui/primitives | radix-ui 1.9.1 | MIT | primitives | ☑ `LICENSE` |
| Tailwind CSS | github.com/tailwindlabs/tailwindcss | 4.3.3 | MIT | styling | ☑ `LICENSE` |
| Motion | github.com/motiondivision/motion | | MIT | animation | ☐ |
| Recharts (via shadcn chart) | github.com/recharts/recharts | | MIT | charts | ☐ |
| lucide | github.com/lucide-icons/lucide | lucide-react 1.94.0 | ISC | icons | ☑ `LICENSE` |
| Magic UI (components used) | github.com/magicuidesign/magicui | | MIT | CTA polish | ☐ |
| ElevenLabs UI Orb (optional) | github.com/elevenlabs/ui | | MIT per page copy | orb | ☐ read LICENSE before use |
| LiveKit Agents UI visuals (optional) | github.com/livekit/components-js | | Apache-2.0 (npm) | visualiser | ☐ read LICENSE, NOTICE |
| shadcn AI Elements | via shadcn registry | | Apache-2.0 (npm) | message bubbles | ☐ |
| @twilio/voice-sdk | npm | | Apache-2.0 (npm; verify) | browser calling | ☐ |
| twilio (Python) | PyPI | | MIT | Twilio helpers | ☐ |
| FastAPI, pydantic, uvicorn | PyPI | | MIT/BSD | server | ☐ |
| google-genai (Python) | PyPI | | Apache-2.0 (verify) | default LLM client | ☐ |
| anthropic (Python, optional) | PyPI | | MIT (verify) | optional LLM client | ☐ |
| Geist, Geist Mono | Google Fonts via `next/font/google` (self-hosted at build); upstream github.com/vercel/geist-font | Google Fonts build | OFL-1.1, © 2024 The Geist Project Authors, no Reserved Font Name | UI type; numbers and latency | ☑ `google/fonts` `ofl/geist/OFL.txt`, `ofl/geistmono/OFL.txt` (read 19 Dec 2026). Shipped verbatim as `web/public/licenses/Geist-OFL.txt`, `GeistMono-OFL.txt` (served at `/licenses/`) |
| Noto Sans Telugu, Noto Sans Devanagari | Google Fonts via `next/font/google` (self-hosted at build, not preloaded); upstream github.com/notofonts/telugu, /devanagari | Google Fonts build | OFL-1.1, © 2022 The Noto Project Authors, no Reserved Font Name | Telugu and Hindi script | ☑ `google/fonts` `ofl/notosanstelugu/OFL.txt`, `ofl/notosansdevanagari/OFL.txt` (read 19 Dec 2026). Shipped verbatim as `web/public/licenses/NotoSansTelugu-OFL.txt`, `NotoSansDevanagari-OFL.txt` (served at `/licenses/`) |

Not used (licence conflict with a public OSI-licensed repo): Aceternity UI, React Bits, Origin UI repo root (AGPL-3.0), Tremor (React 18 peer).

## AI tools used and their principal uses (disclosure)
- Claude Code: server implementation, integration.
- Codex: adversarial tests, code review, security review.
- Kiro: specifications and frontend implementation.
- LLM at runtime via the provider-neutral `LLMClient`: Google Gemini (default) or Anthropic Claude (optional): tagger, persona, feedback writer.
Human-authored: product idea decisions, clinical wording review, demo narration, Devpost description.

## Data sources for content
See `content/fact_sheet.yaml` (MoHFW, NHM). Content status: DRAFT_UNREVIEWED unless signed.
