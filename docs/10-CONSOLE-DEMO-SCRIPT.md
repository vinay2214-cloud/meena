# 10 · Console demo script (2 minutes)

A spoken walkthrough of the web console for a live demo or a rehearsal. It follows the screens and words as they appear today, using demo data (`NEXT_PUBLIC_MOCK=1`, see `web/README.md` "Run the console").

This is not the submission video. The video needs a live call with real audio (`docs/08-DEMO-AND-SUBMISSION.md` §2). Demo data replays one recorded call and never talks to Twilio.

## Before you start
- Start the console with `NEXT_PUBLIC_MOCK=1 pnpm --dir web dev` and open http://localhost:3000.
- Use dark mode (theme toggle, top right), browser zoom 110%, a window of about 1440×900 and a clean browser profile.
- Reload `/` just before you begin, so the console reads **Ready**.
- The recorded call lasts **12 seconds** from **Start call** to **Call ended**. Don't talk over it. Narrate the panels after it ends.
- Some beats need pages that are open PRs today. If a PR isn't merged, skip that beat (see the fallback column). The time saved goes to the About page.

| Beat | Needs |
|---|---|
| View report | #45 (`/report/[id]`) |
| Memory | #44 (`/memory`) |

## Script

| Time | On screen | Do | Say |
|---|---|---|---|
| 0:00-0:15 | `/`: heading "Rehearse the hard immunisation conversation", orb, **Ready**, badge "AI character · practice only" | Nothing yet | "Meena is a practice line. A health worker rehearses a hard immunisation conversation with an AI mother who remembers earlier calls. The badge stays on every screen: she's an AI character, and this is practice only." |
| 0:15-0:25 | Scenario **Fever fear**, "Her son had a fever after the last shot.", the consent checkbox, **Call Meena** greyed out | Tick "I understand Meena is an AI character…", click **Call Meena** | "Today's scenario is Fever fear. The call button stays off until you agree that this is practice and you won't share real patient information." |
| 0:25-0:35 | Dialog "Before you call Meena": the disclosure text, **Test microphone**, level bar | Click **Start call** | "One more reminder before the call. On a live call the browser asks for the microphone here, and no audio is stored." |
| 0:35-0:47 | The call runs by itself: **Connecting…**, then "Practice line. Meena is an AI character." with **04:00 left**, then **Listening…**. Your line appears, then **Meena is thinking…**, then the chips **Open question +4** and **Asked permission +5**, trust **39 (+9)**, then **Meena is speaking** and "He had fever last time. I did not sleep." with **0.8 s** | Watch. Point at each panel as it fills | (Stay quiet for the first seconds.) "Every call opens with the disclosure. The trainee asks permission and an open question…" |
| 0:47-1:05 | **Call ended**, with **View report** and **Call again**. On the right: **TRUST 39 (+9)**, "Meena is listening · simulation, not your score", EVENTS chips, "No facts checked yet.", "Server response time · median 0.8 s · last 0.8 s" | Hover **TRUST**: the tooltip says "A simulation variable. Not your score." Hover **Asked permission**: it shows the evidence "may I ask" | "Code, not the model, moved her trust by nine points, because the tagger found two behaviours with evidence quoted from the trainee's words. Trust is a simulation variable, not a score. The latency shown is server response time." |
| 1:05-1:35 | **View report** (`/report/demo-0001`): "Call 1 with Meena", **Decided to wait for now**, "Fever fear · 1 min 35 s", the note "This practice tool has not been shown to improve outcomes." | Click **Turn 5** under Try differently: the transcript scrolls to that turn. Scroll back up to **How the conversation went** | "The report describes, it doesn't grade. There's one strength and up to two moments to try differently, each citing turns. The four areas read Not yet, Emerging or Consistent, never a number. Deciding to wait is a valid outcome." |
| | *Fallback without #45* | Skip to the next beat | |
| 1:35-1:50 | **Memory** tab: "What Meena remembers about you", the promise "I will come back on Tuesday when your husband is home" marked **Open**, the trait "Wants to talk to her husband first" | Click **Forget me**, show the dialog "Forget everything about you?", click **Keep my data** | "Meena is designed to bring this up on the next call: you said Tuesday. Forget me deletes all of it, after a confirmation." |
| | *Fallback without #44* | Go to **About** and spend the time on "Model proposes, code disposes" | |
| 1:50-2:00 | **About**: "How Meena works", the architecture diagram, then scroll to **Honest limits** | Scroll | "In the design, Twilio ConversationRelay carries the voice, and code owns the scoring and the memory. The badges show what is still planned. The evidence for AI practice patients is thin, so we claim access to practice, not better outcomes." |

## If something goes wrong
- **Call Meena stays greyed out:** the consent box isn't ticked.
- **The call doesn't start, or there's no "Demo data: replays a recorded call." line under the orb:** the console isn't in demo mode. Restart it with `NEXT_PUBLIC_MOCK=1`.
- **View report or Memory shows "I couldn't find that page":** that page's PR isn't merged yet. Use the fallback row.
- **You need to run it again:** click **Call again**. The console goes back to **Ready** and the same recording replays.
