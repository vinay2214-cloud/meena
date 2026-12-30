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
| @twilio/voice-sdk | github.com/twilio/twilio-voice.js | 2.19.2 | Apache-2.0; bundles rtcpeerconnection-shim (BSD-3-Clause), backoff (MIT), loglevel (MIT) | browser calling (`web/lib/voice.ts`, loaded only when a call starts); brings @twilio/voice-errors 1.7.0 (BSD-3-Clause), events 3.3.0 (MIT), loglevel 1.9.2 (MIT), tslib (0BSD); no NOTICE file shipped | ☑ `LICENSE.md` incl. bundled-licence sections; transitive licences checked with `pnpm licenses list` |
| twilio (Python) | github.com/twilio/twilio-python | 9.14.1 | MIT | TwiML builders, signature validation (`server/`) | ☑ `LICENSE` |
| FastAPI | github.com/fastapi/fastapi | 0.168.3 | MIT | server framework | ☑ `LICENSE` |
| pydantic | github.com/pydantic/pydantic | 2.14.4 | MIT | settings and message validation | ☑ `LICENSE` |
| uvicorn | github.com/Kludex/uvicorn | 0.58.0 | BSD-3-Clause | ASGI server | ☑ `LICENSE.md` |
| sse-starlette | github.com/sysid/sse-starlette | 4.0.1 | BSD-3-Clause | server-sent events | ☑ `LICENSE` |
| PyYAML | github.com/yaml/pyyaml | 6.0.5 | MIT | reads `content/*.yaml` | ☑ `LICENSE` |
| httpx2 | github.com/pydantic/httpx2 | 2.18.1 | BSD-3-Clause | HTTP client for google-genai; Starlette's `TestClient` in tests | ☑ `LICENSE.md` |
| pytest (dev) | github.com/pytest-dev/pytest | 9.2.0 | MIT | tests | ☑ `LICENSE` |
| ruff (dev) | github.com/astral-sh/ruff | 0.17.8 | MIT | lint, format | ☑ `LICENSE` |
| mypy (dev) | github.com/python/mypy | 2.5.0 | MIT (bundled typeshed: Apache-2.0) | type checks | ☑ `LICENSE` |
| types-PyYAML (dev) | github.com/python/typeshed | 6.0.12.20261220 | Apache-2.0 | type stubs | ☑ `LICENSE` |
| certifi (transitive, via twilio) | github.com/certifi/python-certifi | 2026.11.20 | MPL-2.0 | CA certificate bundle; used unmodified (allowed by rule 10) | ☑ `LICENSE` |
| pathspec (dev, transitive, via mypy) | PyPI | 1.1.1 | MPL-2.0 | used by mypy; dev only, not in the image; unmodified | ☑ `LICENSE` |
| aiohappyeyeballs (transitive, via twilio's aiohttp) | github.com/aio-libs/aiohappyeyeballs | 2.7.1 | PSF-2.0 | async connection helper; used unmodified (allowed by rule 10) | ☑ `LICENSE` |
| typing_extensions (transitive) | github.com/python/typing_extensions | 4.16.0 | PSF-2.0 | typing backports; used unmodified (allowed by rule 10) | ☑ `LICENSE` |
| google-genai | github.com/googleapis/python-genai | 3.12.0 | Apache-2.0 | default LLM client (`server/app/llm/gemini_client.py`); no NOTICE file shipped | ☑ `LICENSE` |
| google-auth (transitive, via google-genai) | github.com/googleapis/google-cloud-python | 2.63.7 | Apache-2.0 | Google credentials | ☑ `LICENSE` |
| tenacity (transitive, via google-genai) | github.com/jd/tenacity | 9.1.4 | Apache-2.0 | retry helper | ☑ `LICENSE` |
| distro (transitive, via google-genai) | github.com/python-distro/distro | 1.9.0 | Apache-2.0 | platform detection | ☑ `LICENSE` |
| sniffio (transitive, via google-genai) | github.com/python-trio/sniffio | 1.3.1 | MIT OR Apache-2.0 | async library detection | ☑ `LICENSE` |
| cryptography (transitive, via google-auth) | github.com/pyca/cryptography | 51.0.1 | Apache-2.0 OR BSD-3-Clause | cryptographic primitives | ☑ `LICENSE` |
| pyasn1 (transitive, via google-auth) | github.com/pyasn1/pyasn1 | 0.6.5 | BSD-2-Clause | ASN.1 parsing | ☑ `LICENSE.rst` |
| pyasn1-modules (transitive, via google-auth) | github.com/pyasn1/pyasn1-modules | 0.4.2 | BSD-2-Clause | ASN.1 definitions | ☑ `LICENSE.txt` |
| cffi (transitive, via cryptography) | github.com/python-cffi/cffi | 2.1.1 | MIT-0 | C bindings; MIT without the attribution clause (allowed by rule 10) | ☑ `LICENSE` |
| pycparser (transitive, via cffi) | github.com/eliben/pycparser | 3.12 | BSD-3-Clause | C parser | ☑ `LICENSE` |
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
