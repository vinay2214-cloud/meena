# 00 · Start Here

**Project:** Meena, a phone practice line for hard immunisation conversations. Twilio Voice AI Hackathon, Track 2 (Voice-First NPC). Deadline 25 Jan 2027, 5pm PT (26 Jan 06:30 IST). Your internal target: **submit 22 Jan**.

## What is in this pack

| File | Read it when |
|---|---|
| `docs/01-PRD.md` | First. What we build, for whom, what is cut |
| `docs/02-ARCHITECTURE.md` | Before any backend work |
| `docs/03-CONVERSATION-DESIGN.md` | Before prompts, scoring or content |
| `docs/04-UX-UI-SPEC.md` | Before any frontend work (Kiro) |
| `docs/05-API-AND-DATA-CONTRACTS.md` + `contracts/` | Before touching an interface |
| `docs/06-AGENT-WORKFLOW.md` | Who does what, prompts to paste into each tool |
| `docs/07-TEST-AND-QA-PLAN.md` | Gates, adversarial tests, gold set |
| `docs/08-DEMO-AND-SUBMISSION.md` | Video script, Devpost text, checklist |
| `docs/09-RISKS-AND-OPEN-ITEMS.md` | Risks, unverified facts, decisions |
| `docs/10-CONSOLE-DEMO-SCRIPT.md` | 2-minute walkthrough of the console with demo data (not the submission video) |
| `AGENTS.md`, `CLAUDE.md`, `.kiro/`, `.claude/agents/` | Read automatically by the tools |
| `content/` | Fact sheet (draft), rubric, fallbacks, scenarios |

## First 90 minutes

1. Create the public GitHub repo `meena`, add MIT `LICENSE`, copy this pack to the root, commit.
2. Submit the **$25 promo code form** (link in the PRD) today. Fulfilment pauses 23 Dec-4 Jan.
3. Re-read the live Devpost rules and FAQ. This pack's facts came from stored copies and your pasted rules.
4. Upgrade Twilio and create a scoped API key on the main account (no subaccount). Buy a US number; it is pending identity verification, so test with browser calls (Voice JS SDK + ngrok) until then. Trial accounts cannot use ConversationRelay.
5. In Claude Code, paste prompt **C0** (docs/06 §7). In Kiro, open the repo and run prompt **K0**. In Codex, paste **X0**.
6. Copy `.env.example` to `.env` and fill it. Never commit `.env`.

## The five things that decide the score

1. A live call in the first 10-15 seconds of the video.
2. Meena feels like a person: short turns, barge-in works, no dead air.
3. Memory visibly changes the second call.
4. The console shows the machinery honestly (events, trust, latency).
5. Honest framing: access to practice, not proven outcomes.

## Rules you must hold yourself to

- Do not change the idea after 20 Dec.
- Freeze features 14 Jan. After that, bug fixes only.
- Nothing clinical goes live unreviewed without the "draft" label.
- Keep your own hands on: the description text, the narration, the clinical wording decisions.
