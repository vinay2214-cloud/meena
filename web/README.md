# Meena web console

Next.js 16 (App Router, Turbopack, Cache Components), React 19, TypeScript strict, Tailwind v4, shadcn/ui (`radix-nova` style). Spec: `.kiro/specs/meena-core/`. UI source of truth: `docs/04-UX-UI-SPEC.md`.

## Run

```bash
pnpm install
pnpm dev            # http://localhost:3000
```

## Scripts

| Script | What it does |
|---|---|
| `pnpm lint` | ESLint (flat config, `eslint-config-next`) |
| `pnpm typecheck` | `next typegen` then `tsc --noEmit` |
| `pnpm check:contrast` | WCAG contrast check of the colour pairs in `styles/tokens.css` |
| `pnpm build` | Production build |
| `pnpm check` | All of the above |

## Design tokens

- `styles/tokens.css` holds the spec §2 tokens (`--bg`, `--surface`, `--text`, `--muted`, `--primary`, `--accent`, …) for light and dark.
- `app/globals.css` maps shadcn's variable names onto those tokens and exposes Tailwind utilities.
- Name clashes with shadcn: spec `--muted` (secondary text) is `text-muted-foreground`; spec `--accent` (saffron) is `bg-highlight` / `text-on-highlight`. Tailwind `bg-muted` and `bg-accent` are shadcn's subtle fills (`--surface-2`).
- Extra utilities: `bg-surface`, `bg-surface-2`, `text-danger`, `text-success`, `bg-cool`, `bg-warm`, `shadow-card`, `shadow-raised`, `text-title` (28 px), `text-display` (40 px), `font-telugu`, `font-devanagari`.
- Contrast limits: saffron is a fill, never text on light backgrounds; light-mode success text needs `--bg` or `--surface`.

## Notes

- Theme: `next-themes`, class strategy, defaults to the system setting.
- This repo may live on an exFAT drive, where macOS writes `._*` AppleDouble files. They are ignored by git, ESLint and TypeScript.
