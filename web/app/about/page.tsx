import type { Metadata } from "next";
import Link from "next/link";

import { ArchitectureDiagram } from "@/components/about/architecture-diagram";
import { Planned } from "@/components/about/planned-badge";
import { FEATURES_LIVE } from "@/lib/launch";

export const metadata: Metadata = {
  title: "About",
  description: "How Meena works, the Twilio products it uses, its safety rules and its limits.",
};

const REPO = "https://github.com/vinay2214-cloud/meena";

// [name, use, planned]: planned items show a badge until FEATURES_LIVE (lib/launch.ts).
// The browser call ran end to end on 30 Dec 2026 (token, /twiml, websocket, speech recognition,
// clean end), so the Voice JavaScript SDK is not planned. Phone (PSTN) calls are untested, so
// Programmable Voice, which answers the phone number, stays planned.
const TWILIO = [
  ["Programmable Voice", "Answers the practice phone number and runs the call with TwiML.", true],
  ["Voice JavaScript SDK", "Lets you call Meena from this browser over WebRTC.", false],
  ["ConversationRelay", "Turns speech into text and back, handles turn-taking, and lets you interrupt Meena.", true],
  ["Messaging", "A text recap after the call. A stretch goal, off by default; the recap is on the web.", true],
] as const;

const FONTS = [
  ["Geist", "/licenses/Geist-OFL.txt"],
  ["Geist Mono", "/licenses/GeistMono-OFL.txt"],
  ["Noto Sans Telugu", "/licenses/NotoSansTelugu-OFL.txt"],
  ["Noto Sans Devanagari", "/licenses/NotoSansDevanagari-OFL.txt"],
] as const;

const link =
  "rounded-sm text-primary underline underline-offset-4 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none";

function Section({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="scroll-mt-24">
      <h2 id={id} className="text-xl font-semibold tracking-tight">
        {title}
      </h2>
      <div className="mt-3 space-y-3 text-muted-foreground [&_strong]:text-foreground">{children}</div>
    </section>
  );
}

export default function AboutPage() {
  return (
    <div className="mx-auto w-full max-w-3xl space-y-12 px-4 py-10 sm:px-6 lg:py-16">
      <header>
        <h1 className="text-title font-semibold tracking-tight sm:text-display">How Meena works</h1>
        <p className="mt-4 text-base text-muted-foreground sm:text-xl">
          Meena is an AI character for practice. A health worker rehearses a hard immunisation
          conversation with her, and she remembers how earlier calls went.
        </p>
        {!FEATURES_LIVE && (
          <p className="mt-3 text-sm text-muted-foreground">
            Items marked <span className="font-medium text-foreground">Planned</span> are designed
            but not built yet.
          </p>
        )}
      </header>

      <section aria-labelledby="judges" className="rounded-xl border bg-card p-5 shadow-card sm:p-6">
        <h2 id="judges" className="text-xl font-semibold tracking-tight">
          Judges: test it in 60 seconds
          <Planned />
        </h2>
        <ol className="mt-4 list-decimal space-y-2 pl-5">
          <li>
            On <Link href="/" className={link}>Practice</Link>, tick the consent box, press{" "}
            <strong>Call Meena</strong>, then <strong>Start call</strong>.
          </li>
          <li>
            Ask what worries her, then talk over her mid-sentence. Watch the ✂ marker, the event
            chips and the trust meter react.
          </li>
          <li>
            End the call and open the report. Call again: Meena remembers what you promised.
          </li>
        </ol>
      </section>

      <Section id="how" title="Model proposes, code disposes">
        <p>
          A language model labels what you did, such as an open question or pressure. Plain code
          then decides how much Meena trusts you, checks any facts you state, and applies the
          safety rules. A second model speaks as Meena from that state. The model never changes
          trust on its own.
        </p>
        <figure className="flex flex-col items-center gap-2 pt-2">
          <ArchitectureDiagram />
          <figcaption className="text-sm">One call, from your voice to this screen.</figcaption>
        </figure>
        {/* Update when the conversation engine (tagger, state engine, persona, memory) is live. */}
        <p className="text-sm">
          Right now the live server only relays calls. The conversation engine shown here is being
          built.
        </p>
      </Section>

      <Section id="twilio" title="Twilio products used">
        <dl className="space-y-3">
          {TWILIO.map(([name, use, planned]) => (
            <div key={name}>
              <dt className="font-semibold text-foreground">
                {name}
                <Planned when={planned} />
              </dt>
              <dd>{use}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section id="safety" title="Safety">
        <ul className="list-disc space-y-2 pl-5">
          <li>Every call starts by saying Meena is an AI character and this is practice.</li>
          <li>
            Meena gives no medical advice: no doses, diagnoses or medicine names. A filter checks
            everything she says before it is spoken.
            <Planned />
          </li>
          <li>
            Saying no after being properly informed is a valid outcome. You are never rewarded for
            &ldquo;winning&rdquo; her over.
            <Planned />
          </li>
          <li>Meena is synthetic. Don&apos;t share real patient information.</li>
          <li>Meena never places calls. You can only call her.</li>
        </ul>
      </Section>

      <Section id="limits" title="Honest limits">
        <ul className="list-disc space-y-2 pl-5">
          <li>
            <strong>This practice tool has not been shown to improve outcomes.</strong> Evidence
            that AI practice partners build skills is thin. What Meena offers is access: any hour,
            a consistent character, specific feedback.
          </li>
          <li>
            The health facts Meena checks against are a draft until a clinician reviews them.
          </li>
          <li>
            The labelling model can be wrong. The report cites turns so you can judge for yourself.
            <Planned />
          </li>
          <li>
            The latency shown is server response time, not the full delay you hear on the line.
          </li>
          <li>English only for now. Hindi and Telugu stay off until they pass a listening test.</li>
        </ul>
      </Section>

      <Section id="data" title="Your data">
        <ul className="list-disc space-y-2 pl-5">
          <li>
            You are identified by a scrambled key, not your phone number.
            <Planned />
          </li>
          <li>
            In the browser, a random ID kept in this browser&apos;s storage lets Meena recognise you
            next time. It says nothing about who you are, and Forget me removes it.
            <Planned />
          </li>
          <li>No audio is stored.</li>
          <li>
            Transcripts are deleted after 7 days.
            <Planned />
          </li>
          <li>
            <Link href="/memory" className={link}>Forget me</Link> deletes what Meena remembers
            about you at any time.
            <Planned />
          </li>
          <li>Each internet connection can start only a few calls per hour.</li>
          <li>
            A monthly budget caps the total cost; when it runs out, new calls wait until next month.
            <Planned />
          </li>
        </ul>
      </Section>

      <Section id="licences" title="Licences">
        <p>
          Meena is open source under the{" "}
          <a href={`${REPO}/blob/main/LICENSE`} className={link} rel="noreferrer">MIT licence</a>.
          Every third-party component and its licence is listed in{" "}
          <a href={`${REPO}/blob/main/THIRD_PARTY_NOTICES.md`} className={link} rel="noreferrer">
            third-party notices
          </a>
          .
        </p>
        <p>
          Fonts are under the SIL Open Font License 1.1:{" "}
          {FONTS.map(([name, href], i) => (
            <span key={name}>
              <a href={href} className={link}>{name}</a>
              {i < FONTS.length - 1 ? ", " : "."}
            </span>
          ))}
        </p>
      </Section>
    </div>
  );
}
