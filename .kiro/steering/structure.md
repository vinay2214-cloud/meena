---
inclusion: always
---
# Structure and ownership

- `web/` (yours): `app/` routes (`/`, `/text`, `/report/[id]`, `/memory`, `/about`, `/admin`), `components/`, `lib/` (sse, api client, voice), `styles/tokens.css`.
- `contracts/`, `content/`, `docs/`: read-only for you; propose changes by PR comment.
- `server/`, `tests/`: not yours.
- Mock data: `contracts/examples/*` until the server is live.
- Branches: `kiro/<task>`. Small PRs. `AGENTS.md` is canonical.
