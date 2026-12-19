# 08 · Demo, Video and Submission Kit

Twilio requires (per rules and FAQ as retrieved from stored copies; re-read live): a public code repo with an open-source licence visible at the top; a text description; a YouTube video **under 3 minutes**, public, showing the project working on the device it is built for (live call, no mock-ups); the phone number (or trigger) used; testing access free until judging ends (**16 Feb 2027**). Judges may judge from the video and description alone. Optional: architecture diagram. All in English.

## 1. Demo principles

1. Live call in the first **10-15 seconds**. No logo intro.
2. One story: a trainee fumbles, Meena reacts, the trainee repairs on the next call, and Meena **remembers**.
3. Show Twilio features by name when they happen: ConversationRelay, barge-in, memory, SMS.
4. Honest limits in one sentence.
5. Real audio, no pre-recorded Meena. Use the best of ≥ 3 unedited takes; tighten with cuts only between sections.

## 2. Second-by-second script (target 2:50)

Split screen: phone (or browser call) left, console right. Narration in your own voice (the hackathon FAQ advises human-written descriptions; AI may help with subtitles).

| Time | Visible | Audio / action |
|---|---|---|
| 0:00-0:06 | Phone dials; console shows `Connecting` → `Disclosure` | Disclosure line plays. Meena: "I told the other didi already. My husband says no." |
| 0:06-0:30 | Transcript fills; events chips appear | You (trainee) open badly ("It is mandatory"). PRESSURE chip, trust falls, Meena guarded |
| 0:30-0:42 | ✂ marker at the cut | You interrupt Meena mid-sentence; she stops mid-word. Caption: "Barge-in: Twilio ConversationRelay interrupt → history truncated" |
| 0:42-1:10 | Trust rises; ASK_PERMISSION, REFLECT chips; fact badge F01 ✓ | You ask permission, reflect her fear; Meena voices fever worry; you give one consented fact. Latency chip visible |
| 1:10-1:25 | Trust dips on a pressure line, then Meena closes in character | "I have to go now, the baby is calling." Outcome: ENDED_BY_MEENA (or DEFERRED if you repair in time) |
| 1:25-1:40 | SMS arrives on phone; web report opens | Descriptive feedback, turn-cited; one strength, one try-differently |
| 1:40-2:10 | Call 2 from same number; Memory panel shows promise + trait | Meena: "You said you'd come Tuesday… last time you pushed me." You repair; trust recovers; agreement to next step |
| 2:10-2:30 | Pause button / say "pause" | Meena exits character, handoff card with summary; then **kill the LLM key once**: fixed fallback line, no silence |
| 2:30-2:50 | Architecture slide (one image) | "Twilio ConversationRelay for voice, code-owned scoring, memory across calls, web recap. Evidence for AI practice patients is thin; this is about access, not proven outcomes." |
| 2:50-3:00 | End card | Number, browser link, repo URL |

Hindi/Telugu 10-second exchange with English subtitles **only if** the 20 Dec benchmark passed and a native speaker approved the lines.

## 3. Recording checklist

- Quiet room, headset mic, phone on speaker near a second mic **or** capture browser audio with an OS recorder plus phone screen mirroring. Verify the call audio is clearly audible in the final video.
- Clean browser profile, 1080p, console zoom 110%, dark mode (high contrast) unless light looks better on test.
- Pre-seed: fresh caller identity for call 1; keep the same identity for call 2. Reset DB before each take.
- Practice with the text twin first; then 2 dry voice runs; then record.
- Do not show real phone numbers beyond the demo number; blur personal info.
- No third-party trademarks or copyrighted music in the video.
- Upload to YouTube **Public** (not unlisted), set English captions; verify playback while logged out.

## 4. Devpost text (draft structure, write in your own words)

**Title:** Meena: a practice line for hard immunisation conversations (use your own wording)

1. **What it does** (2 sentences): the line, the character, the memory.
2. **Who it's for and why:** frontline health workers; scarcity of role-play; evidence from the Rajasthan ASHA study; the honest evidence limit.
3. **How it works:** call flow, event tagging vs code-owned scoring, barge-in, fillers, fallbacks.
4. **How we use Twilio:** ConversationRelay (voice, STT/TTS, interruptions), Voice JS SDK for browser access, SMS recap (only if the stretch goal ships), (optional) Agent Connect/Conversation Memory if enabled, scoped API key + geo permissions + usage triggers.
5. **What's new since 1 Dec:** the project was built entirely from 17 Dec 2026; no earlier code reused. List AI coding tools used (Claude Code, Codex, Kiro) and their roles.
6. **Safety and ethics:** synthetic character, disclosure, no advice, informed refusal valid, content review status, data retention 7 days.
7. **Challenges:** latency budget, STT in Indian languages, keeping the LLM from owning state.
8. **What's next:** supervised pilots, clinician-reviewed content, localisation, ASHA-facing evaluation.
9. **Testing instructions:** number, browser link, text twin, 60-second path, how to say "pause".

Include: licence name, repo URL, architecture diagram, video URL, third-party notices pointer.

## 5. Testing instructions block (paste into Devpost)

```
Fastest: open https://<web-domain>, tick consent, press "Call Meena" (allow microphone).
Or call +1 <number> (US number; standard international rates may apply from outside the US).
Try: ask what worries her; ask permission before giving information; interrupt her mid-sentence;
say "pause" to step out. Call again within a day to see her remember you.
No microphone? Use https://<web-domain>/text (same agent, text only).
If the demo is resting (kill switch/budget), the page says so and the text version stays up.
```

## 6. Submission checklist

| Item | Status |
|---|---|
| Devpost registration with correct country; eligibility re-read live | |
| Promo code received/redeemed before 25 Jan | |
| Repo public, MIT licence visible, README complete | |
| Fact sheet status disclosed | |
| Description (in your own words), screenshots, architecture diagram | |
| YouTube video public, < 3:00, live call at 0:00 | |
| Phone number + browser link + text twin in testing instructions | |
| Server and number kept live until 16 Feb | |
| Budget alarm set; kill switch tested | |
| Submitted **by 22 Jan** (deadline 26 Jan 06:30 IST) | |

After submission: no edits allowed after the deadline; keep everything running; watch the Devpost email for questions and winner notice (announced around 19 Feb; winners must claim within ten business days; tax forms such as W-8BEN may apply, which you must handle yourself).

## 7. Backup plans

| If | Then |
|---|---|
| Browser audio is poor on video | Use PSTN call recorded via speaker + mic |
| Telugu/Hindi unreliable | English-only demo; describe localisation as future work |
| Memory/Orchestrator unavailable | SQLite memory (already default); say so honestly |
| LLM latency spikes during take | Switch to smaller model or record at off-peak; keep fillers |
| Budget exhausted | Kill switch to text twin + video; top up from own funds |
