---
inclusion: always
---
# Tech

Web: Next.js 16, React 19, TypeScript strict, Tailwind v4, shadcn/ui (fresh `npx shadcn@latest init`), Motion, lucide, shadcn charts. pnpm. Browser calling via `@twilio/voice-sdk` with tokens from `/api/voice/token`. Live data over SSE from `/sse/calls/{id}`.

Server (not yours): Python/FastAPI in `server/`. Contracts in `contracts/` are the source of truth; generate TS types from them; never hand-edit generated types.

Licence allow-list: MIT/Apache-2.0/BSD/ISC only. Do not use Aceternity UI, React Bits, Origin UI repo root or Tremor. Record every third-party component in `THIRD_PARTY_NOTICES.md`.

Rules for you: keep steering short; one task per PR; run `pnpm lint && pnpm typecheck && pnpm build` before finishing; never edit `server/` or `contracts/`.
