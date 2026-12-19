# 09 · Risks, Unknowns and Decision Log

## 1. Risk register

| # | Risk | Likelihood | Impact | Mitigation | Owner / date |
|---|---|---|---|---|---|
| R1 | Twilio upgrade fails or is slow for an India-based account (docs, card friction) | Med | Critical | Start today; support ticket; fallback = other event, not RefLoop | Vinay · 19-21 Dec |
| R2 | Promo code not received before 23 Dec pause | Med | High | Request by 18 Dec; self-fund (~$30-50) | Vinay · 18 Dec |
| R3 | US number unavailable/blocked for India account | Low-Med | High | Browser-only path; ask Twilio support; India toll-free is costly ($0.30/min inbound, unverified) | Vinay · 18 Dec |
| R4 | Telugu/Hindi STT poor on phone audio | High | Med | Gate on benchmark; English default | Vinay · 20 Dec |
| R5 | Weak **Potential Impact** score (thin evidence) | High | Med | Honest access framing, named audience, design from published recommendations, supervisor handoff | Vinay |
| R6 | Latency > 1.5 s feels robotic | Med | High | Fillers, small model, parallel-tag optimisation, server near Twilio | Claude Code · 10 Jan |
| R7 | Tagger mislabels, trust feels arbitrary | Med | Med | Gold set, directive-based persona, visible evidence chips, clamp caps | Codex/Vinay · 14 Jan |
| R8 | Unreviewed clinical content looks authoritative | Med | High | `DRAFT_UNREVIEWED` flag in UI, clinician sign-off, no numbers/doses | Vinay · 3 Jan |
| R9 | Persona stereotypes a rural mother | Med | High | Multiple profiles, Telugu-speaking reviewer, avoid dialect caricature | Vinay · 8 Jan |
| R10 | Toll fraud / abuse of public demo | Med | High | No outbound route, geo permissions, caps, usage triggers, kill switch, scoped API key | Claude Code/Codex · 10 Jan |
| R11 | Hosting cost/uptime until 16 Feb | Med | Med | Min-instance sizing test; budget; kill switch fallback to text/video | Vinay · 15 Jan |
| R12 | Devpost facts differ from stored copies | Med | Med | Re-read rules/FAQ live on 17 Dec, 8 Jan, 20 Jan | Vinay |
| R13 | Tool collisions among three agents | Med | Med | Directory ownership, PRs, worktrees | Vinay |
| R14 | Kiro credits burn faster than expected | Med | Low | Meter first task; shift to other tools | Vinay · 19 Dec |
| R15 | Licence conflict from copied UI code | Low | High | Allow-list in `04` §5; avoid Aceternity/React Bits/Origin root/Tremor; THIRD_PARTY_NOTICES | Kiro/Codex |
| R16 | "Solely owned" IP concerns (employer, university) | Low-Med | High | Confirm in writing; use no employer code/data; new repo | Vinay · 19 Dec |
| R17 | Scope creep (FHIR, accounts, outbound) | Med | Med | Cut list in PRD §11; feature freeze 14 Jan | Vinay |
| R18 | Another entrant builds a similar simulated-patient line | Med | Med | Differentiate on memory, India context, polish, honesty; no change of idea after 20 Dec | |
| R19 | Data protection (India DPDP) for transcripts | Low | Med | Synthetic persona, hashed IDs, 7-day retention, consent screen; get advice if scaling | Vinay |
| R20 | Prize tax / US withholding | Low | Low | Handle post-win (W-8BEN); not researched | Vinay |

## 2. Unverified items (re-check before relying)

- Whether an India-based, promo-funded account can enable Twilio Conversation Memory/Orchestrator/Intelligence.
- Telugu/Hindi accuracy and latency on PSTN audio; `multi` language auto-detect does not appear to cover Telugu (not found).
- Whether ConversationRelay's $0.07/min includes STT/TTS; whether browser calls cost the same.
- Whether `end.handoffData` appears in the `<Connect action>` callback.
- Valid values for `interruptible` and `interruptSensitivity`; Voice SDK `volume` event shape; AccessToken/VoiceGrant code (from background knowledge).
- SMS deliverability to Indian numbers (DLT); recaps target US/verified numbers; web recap always available.
- Licences of: Twilio starter repos (cr-anthropic-demo, WebRTC demo, kaustavdm multilingual), ElevenLabs UI, LiveKit Agents UI. **Read LICENSE files before copying.** Safest: write fresh code from docs.
- Star counts in the UI table are rounded, from stored copies.
- Kiro: EARS notation, exact spec paths, autopilot behaviour, credit cost per task.
- Codex: sandbox/approval modes, `config.toml` keys beyond AGENTS.md ones.
- MoHFW schedule year/version; AP-specific vaccine introductions; paracetamol dosing and fever thresholds (deliberately excluded).
- Rajasthan ASHA paper venue (NeurIPS 2026 affinity poster; may be non-archival).
- Mother-in-law as decision-maker is not supported by fetched sources (only husband); S2 uses husband only.
- Hosting cost for Cloud Run min-instance and Twilio region latency.

## 3. Decisions log

| Date | Decision | Why |
|---|---|---|
| 11 Dec | Moved from UGREEN (excludes India) to Twilio | Eligibility |
| 17 Dec | Track 2 "Meena" replaces RefLoop | Crowding, Twilio's "not a basic chatbot" FAQ, legibility, memory theme |
| 17 Dec | SQLite memory default; Twilio Memory optional | Reduces dependency risk |
| 17 Dec | No FHIR in core path | Judges not FHIR audience; scope |
| 17 Dec | Two-LLM pipeline (tagger + persona) with fillers | Code-owned state; accept latency, mitigate |
| 17 Dec | Python/FastAPI backend, Next.js web | Fits user skills, typed contracts |
| | (add rows as you decide) | |

## 4. Ethics and scientific honesty statement (use in README and Devpost)

Meena is a rehearsal tool for health workers. It uses a synthetic character, discloses that it is an AI, does not give medical advice, treats informed refusal as a valid outcome, and describes behaviour instead of grading it. Evidence that AI practice patients improve skills is limited and mixed; one nursing RCT found AI patients inferior to human standardized patients. This project claims improved **access** to practice, not improved outcomes. Clinical content is a draft pending clinician review unless the fact sheet states otherwise.
