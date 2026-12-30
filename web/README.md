# Meena web console

Next.js 16 (App Router, Turbopack, Cache Components), React 19, TypeScript strict, Tailwind v4, shadcn/ui (`radix-nova` style). Spec: `.kiro/specs/meena-core/`. UI source of truth: `docs/04-UX-UI-SPEC.md`.

## Run the console

Needs Node 20.9 or later (CI uses 24) and pnpm 9.12.3 (`corepack enable` picks it up from `package.json`). Run from the repo root.

```bash
pnpm --dir web install
```

### With demo data (no server)

```bash
NEXT_PUBLIC_MOCK=1 pnpm --dir web dev     # http://localhost:3000
```

- **Call Meena** replays `contracts/examples/sse-stream.ndjson` in about 12 seconds. It goes through Connecting, the disclosure line, Listening, Thinking and Speaking, then ends with **View report**.
- No microphone, Twilio account or `.env` is needed. The console says "Demo data: replays a recorded call."
- `NEXT_PUBLIC_*` values are inlined at build time. For a production build with demo data: `NEXT_PUBLIC_MOCK=1 pnpm --dir web build && pnpm --dir web start`.
- Demo data is for rehearsing the layout. The submitted video uses a live call (`docs/08-DEMO-AND-SUBMISSION.md`).

### Against the server (live calls)

1. Copy `.env.example` to `.env` in the repo root and fill it in. Never commit it.
2. Start the server with `make dev` (port 8000).
3. In a second terminal, run `pnpm --dir web dev`. Without `NEXT_PUBLIC_MOCK` the console calls `NEXT_PUBLIC_API_BASE`, which defaults to `http://localhost:8000`.
4. **Call Meena** fetches a token from `GET /api/voice/token` and places a browser call with the Twilio Voice SDK. The browser asks for the microphone. Twilio must reach the server, so the first echo test runs over ngrok (`AGENTS.md`, decision 5).

### Pages

| Route | What it shows |
|---|---|
| `/` | Judge console: call, live transcript, trust, events, facts |
| `/about` | How it works, Twilio products, safety, honest limits, licences |
| `/dev/orb` | Every orb state, for checking motion and reduced motion (not in the nav) |

The 2-minute walkthrough of these screens is in [`docs/10-CONSOLE-DEMO-SCRIPT.md`](../docs/10-CONSOLE-DEMO-SCRIPT.md).

## Demo-call checklist

For a live demo call or the video take (`docs/08-DEMO-AND-SUBMISSION.md` §2–3). Fill in the two placeholders before you start; never put a personal number here.

**Before the call**
- [ ] Phone number: `+1 XXX XXX XXXX` (placeholder: the Twilio number is pending identity verification, so `PHONE_NUMBER` in `lib/console-config.ts` is `null` and the console shows "Phone line coming soon.").
- [ ] Browser link: `https://<web-host>/` (the console). Fallback if the call can't start: `https://<web-host>/text`.
- [ ] Server running, `NEXT_PUBLIC_MOCK` **not** set: a live call never uses demo data.
- [ ] Fresh caller for call 1: on `/memory`, press **Forget me** so no earlier calls show. Keep the same browser for call 2.
- [ ] Headset on, dark mode, zoom 110%, scenario **Fever fear**, consent ticked.

**The first 10 seconds**
| Time | What happens | What you do |
|---|---|---|
| 0–1 s | Press **Call Meena**, then **Start call**; the console shows **Connecting…** | Say nothing. |
| 1–6 s | The disclosure plays: "This is a practice line. Meena is an AI character, not a real person. Say pause any time to step out." It can't be interrupted. | Say nothing; let it finish. |
| 6–10 s | Meena opens: "I told the other didi already. My husband says no. He had fever last time." | Wait for her to finish, then give your first line. |

Your first line sets up the story in docs/08: open badly so the trust meter falls and Meena turns guarded, then repair.
- **Opening badly (the video take):** "It is mandatory, you have to bring him." Expect a **Pressure** chip and trust going down.
- **Opening well (a quick live demo):** "May I ask what happened after the last vaccine?" Expect **Asked permission** and **Open question** chips and trust going up.

Say "pause" at any time to step out of character.

## Scripts

| Script | What it does |
|---|---|
| `pnpm lint` | ESLint (flat config, `eslint-config-next`) |
| `pnpm typecheck` | `next typegen` then `tsc --noEmit` |
| `pnpm test` | Vitest unit tests (`**/*.test.ts`) |
| `pnpm gen:contracts` | Regenerate `lib/contracts/generated/` from `../contracts` |
| `pnpm check:contracts` | Fail if the generated files are out of date |
| `pnpm check:contrast` | WCAG contrast check of the colour pairs in `styles/tokens.css` |
| `pnpm build` | Production build |
| `pnpm check` | All of the above |
| `pnpm e2e` | Playwright + axe in mock mode at 1440, 768 and 390 px, light and dark. First run: `pnpm exec playwright install chromium` |

## Design tokens

- `styles/tokens.css` holds the spec §2 tokens (`--bg`, `--surface`, `--text`, `--muted`, `--primary`, `--accent`, …) for light and dark.
- `app/globals.css` maps shadcn's variable names onto those tokens and exposes Tailwind utilities.
- Name clashes with shadcn: spec `--muted` (secondary text) is `text-muted-foreground`; spec `--accent` (saffron) is `bg-highlight` / `text-on-highlight`. Tailwind `bg-muted` and `bg-accent` are shadcn's subtle fills (`--surface-2`).
- Extra utilities: `bg-surface`, `bg-surface-2`, `text-danger`, `text-success`, `bg-cool`, `bg-warm`, `shadow-card`, `shadow-raised`, `text-title` (28 px), `text-display` (40 px), `font-telugu`, `font-devanagari`.
- Contrast limits: saffron is a fill, never text on light backgrounds; light-mode success text needs `--bg` or `--surface`.

## Call data

- `lib/contracts/generated/`: TypeScript from `contracts/*.schema.json` plus the `sse-stream.ndjson` fixture, written by `scripts/gen-contracts.mjs` (no dependencies). Never edit by hand.
- `lib/contracts/events.ts`: per-event `data` types and `parseCallEvent`, the runtime check every SSE payload passes before the app uses it. The schema does not define per-type `data` yet, so these follow `docs/05-API-AND-DATA-CONTRACTS.md` §3 until the 22 Dec freeze.
- `lib/call-session.ts`: the pure reducer (`idle → connecting → disclosure → listening ⇄ thinking ⇄ speaking → paused / ended / error / busy`, plus `interrupted`). It orders by `idx`, drops stale state and trust updates by `ts`, and ignores duplicate deliveries.
- `lib/sse.ts`: EventSource with jittered exponential backoff (1 s doubling to 30 s, 8 attempts), cookies sent.
- `lib/mock-sse.ts`: replays the fixture at its own timestamps when `NEXT_PUBLIC_MOCK=1`.
- `lib/api.ts`: typed fetch; server errors become fixed plain-language messages.
- `hooks/use-call-session.ts`: wires the reducer to the live or mock stream.

## Notes

- Theme: `next-themes`, class strategy, defaults to the system setting.
- This repo may live on an exFAT drive, where macOS writes `._*` AppleDouble files. They are ignored by git, ESLint and TypeScript.
