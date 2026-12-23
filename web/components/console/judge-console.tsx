"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { CallControls } from "@/components/console/call-controls";
import { CallSetup } from "@/components/console/call-setup";
import { ConsentDialog } from "@/components/console/consent-dialog";
import { LivePanel } from "@/components/console/live-panel";
import { Orb } from "@/components/orb/orb";
import { Button } from "@/components/ui/button";
import { useCallSession } from "@/hooks/use-call-session";
import { controlsFor, formatClock, isActive, stateLabel } from "@/lib/call-labels";
import type { CallStatus } from "@/lib/call-session";
import { MOCK_MODE } from "@/lib/config";
import { LANGUAGES, MAX_CALL_SECONDS, SCENARIOS } from "@/lib/console-config";
import { cn } from "@/lib/utils";
import { startVoiceCall, type VoiceCallHandle } from "@/lib/voice";

// Announced to screen readers; turn-by-turn states are left to the transcript.
const ANNOUNCE: ReadonlySet<CallStatus> = new Set(["connecting", "disclosure", "paused", "ended", "error", "busy"]);

/** Seconds left in the call, counted from the first state after connecting. Null when no call. */
function useRemaining(status: CallStatus): number | null {
  const [elapsed, setElapsed] = useState(0);
  const running = isActive(status) && status !== "connecting";
  useEffect(() => {
    if (!running) return;
    const start = Date.now();
    const id = setInterval(() => setElapsed(Math.floor((Date.now() - start) / 1000)), 1000);
    return () => {
      clearInterval(id);
      setElapsed(0);
    };
  }, [running]);
  return running ? Math.max(0, MAX_CALL_SECONDS - elapsed) : null;
}

const textLink = "font-medium text-primary underline underline-offset-4";

export function JudgeConsole() {
  const { state, start, reset, fail, hangup, markBusy, voiceConnecting, voiceAccepted, follow } =
    useCallSession();
  const voice = useRef<VoiceCallHandle | null>(null);
  const [levels, setLevels] = useState<{ input: number; output: number } | null>(null);
  const [scenario, setScenario] = useState(SCENARIOS[0].id);
  const [lang, setLang] = useState(LANGUAGES[0].code);
  const [consent, setConsent] = useState(false);
  const [muted, setMuted] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const remaining = useRemaining(state.status);
  const { status } = state;
  const active = isActive(status);
  const label = stateLabel(status, state.message);

  // The Call / Call again buttons unmount when pressed; keep focus (and the view) on the state.
  const stateRef = useRef<HTMLParagraphElement>(null);
  const prev = useRef(status);
  useEffect(() => {
    const was = prev.current;
    prev.current = status;
    const started = was === "idle" && status !== "idle";
    const resetDone = was !== "idle" && status === "idle";
    if (started || resetDone) stateRef.current?.focus();
  }, [status]);

  // Runs only after the consent dialog's Start call; the SDK asks for the microphone here.
  const call = useCallback(() => {
    setDialogOpen(false);
    setMuted(false);
    setLevels(null);
    if (MOCK_MODE) {
      void start("mock");
      return;
    }
    voice.current?.hangup();
    voice.current = startVoiceCall({
      params: { scenario, lang },
      onVolume: (input, output) => setLevels({ input, output }),
      onStream: (callSid, key) => void follow(callSid, key),
      onState: (next, message) => {
        if (next === "connecting") voiceConnecting();
        else if (next === "in-call") voiceAccepted();
        else {
          voice.current = null;
          setLevels(null);
          if (next === "busy") markBusy(message ?? "");
          else if (next === "error") fail(message ?? "");
          else hangup();
        }
      },
    });
  }, [start, scenario, lang, voiceConnecting, voiceAccepted, follow, markBusy, fail, hangup]);

  const toggleMute = useCallback(() => {
    voice.current?.mute(!muted);
    setMuted(!muted);
  }, [muted]);
  const end = useCallback(() => {
    if (voice.current) voice.current.hangup();
    else hangup();
  }, [hangup]);
  useEffect(() => () => voice.current?.hangup(), []);

  const controls = (
    <CallControls controls={controlsFor(status)} muted={muted} onMute={toggleMute} onEnd={end} />
  );

  return (
    <div
      className={cn(
        "mx-auto grid w-full max-w-7xl flex-1 gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:py-10",
        // Room for the controls pinned to the bottom on phones.
        active && "pb-24 sm:pb-6",
      )}
    >
      <section
        aria-labelledby="practice-heading"
        className="flex flex-col gap-6 rounded-xl border bg-card p-5 shadow-card sm:p-6"
      >
        <h1 id="practice-heading" className="text-xl font-semibold tracking-tight text-balance sm:text-title">
          Rehearse the hard immunisation conversation
        </h1>

        <div className="flex flex-col items-center gap-3 py-2">
          <Orb
            state={status}
            trust={state.trust?.value ?? null}
            inputLevel={levels?.input}
            outputLevel={levels?.output}
            className="max-w-48 sm:max-w-56"
          />
          <p
            id="call-state"
            ref={stateRef}
            tabIndex={-1}
            className="scroll-mt-24 rounded-lg px-2 text-center text-base font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {label}
            {remaining !== null && (
              <span className="ml-2 font-mono text-sm text-muted-foreground">
                {formatClock(remaining)} left
              </span>
            )}
          </p>
          <p className="sr-only" aria-live="polite">
            {ANNOUNCE.has(status) ? label : ""}
          </p>
          {state.connection === "reconnecting" && (
            <span role="status" className="rounded-full bg-highlight/15 px-3 py-1 text-sm">
              Reconnecting…
            </span>
          )}
          {state.connection === "closed" && active && (
            <span role="status" className="rounded-full bg-muted px-3 py-1 text-center text-sm">
              The live view is unavailable. Your call continues.
            </span>
          )}
          {MOCK_MODE && status === "idle" && (
            <span className="text-sm text-muted-foreground">Demo data: replays a recorded call.</span>
          )}
        </div>

        {status === "ended" && (
          <div className="flex flex-wrap justify-center gap-2">
            {state.reportUrl && (
              <Button asChild size="lg">
                <Link href={state.reportUrl}>View report</Link>
              </Button>
            )}
            <Button size="lg" variant="outline" onClick={reset}>
              Call again
            </Button>
          </div>
        )}
        {(status === "error" || status === "busy") && (
          <div className="flex flex-wrap items-center justify-center gap-3">
            {status === "error" && (
              <Button size="lg" variant="outline" onClick={reset}>
                Try again
              </Button>
            )}
            <Link href="/text" className={textLink}>
              Use the text version
            </Link>
          </div>
        )}

        {active && (
          <>
            <div className="hidden justify-center sm:flex">{controls}</div>
            {/* Mobile: thumb-reach controls pinned to the bottom (UI spec §4.2). */}
            <div className="fixed inset-x-0 bottom-0 z-30 border-t bg-background/95 p-3 backdrop-blur sm:hidden">
              {controls}
            </div>
          </>
        )}

        {status === "idle" && (
          <CallSetup
            scenario={scenario}
            onScenario={setScenario}
            lang={lang}
            onLang={setLang}
            consent={consent}
            onConsent={setConsent}
            onCall={() => setDialogOpen(true)}
            calling={false}
          />
        )}
        <ConsentDialog
          open={dialogOpen}
          onOpenChange={setDialogOpen}
          languages={LANGUAGES}
          lang={lang}
          onLang={setLang}
          onStart={call}
        />
      </section>

      <section
        aria-labelledby="live-heading"
        className="flex min-h-80 flex-col rounded-xl border bg-card p-5 shadow-card sm:p-6"
      >
        <h2 id="live-heading" className="text-sm font-semibold tracking-wide text-muted-foreground uppercase">
          Live transcript
        </h2>
        <LivePanel state={state} />
      </section>
    </div>
  );
}
