"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";

import { LivePanel } from "@/components/console/live-panel";
import { Button } from "@/components/ui/button";
import { useCallSession } from "@/hooks/use-call-session";
import { ApiError } from "@/lib/api";
import { isActive, stateLabel } from "@/lib/call-labels";
import { MOCK_MODE } from "@/lib/config";
import { LANGUAGES, SCENARIOS } from "@/lib/console-config";
import type { CallEventSourceFactory } from "@/lib/sse";
import { MAX_MESSAGE, type TextChat, type TextErrorData } from "@/lib/text-twin";

const START_FAILED = "I couldn't start the text practice. Try again in a minute.";

async function transport() {
  // The mock and its fixture load only in mock builds.
  if (MOCK_MODE) {
    const m = await import("@/lib/mock-text-twin");
    return { create: m.mockCreateTextSession, open: m.openMockTextChat };
  }
  const t = await import("@/lib/text-twin");
  return { create: t.createTextSession, open: t.openTextChat };
}

/** /text (T12, R9): the same practice as a call, typed. Events reuse the console's reducer. */
export function TextTwinView() {
  const id = useId();
  const chat = useRef<TextChat | null>(null);
  const opener = useRef<Awaited<ReturnType<typeof transport>>["open"] | null>(null);
  const [scenario, setScenario] = useState(SCENARIOS[0]!.id);
  const [consent, setConsent] = useState(false);
  const [starting, setStarting] = useState(false);
  const [disclosure, setDisclosure] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [draft, setDraft] = useState("");

  const onError = useRef<(e: TextErrorData) => void>(() => {});
  const sourceFactory = useMemo<CallEventSourceFactory>(
    () => (sessionId, handlers) => {
      chat.current = opener.current!(sessionId, { ...handlers, onError: (e) => onError.current(e) });
      return chat.current;
    },
    [],
  );
  const { state, start, reset, markBusy, fail } = useCallSession({ sourceFactory });
  useEffect(() => {
    // A fatal error frame ends the session; a non-fatal one is shown and the chat goes on.
    onError.current = (e) => (e.fatal ? fail(e.message) : setNotice(e.message));
  }, [fail]);

  const begin = useCallback(async () => {
    setStarting(true);
    setNotice(null);
    try {
      const t = await transport();
      opener.current = t.open;
      const session = await t.create({ scenario_id: scenario, lang: LANGUAGES[0]!.code });
      setDisclosure(session.disclosure);
      await start(session.session_id);
    } catch (err) {
      if (err instanceof ApiError && err.isBusy) markBusy(err.message);
      else setNotice(err instanceof ApiError ? err.message : START_FAILED);
    } finally {
      setStarting(false);
    }
  }, [scenario, start, markBusy]);

  const again = () => {
    chat.current = null;
    setDisclosure(null);
    setNotice(null);
    setDraft("");
    reset();
  };

  const status = state.status;
  const active = isActive(status);
  const label = stateLabel(status, state.message);

  const composer = (
          <form
            className="mt-3 flex flex-col gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              const text = draft.trim();
              if (!text) return;
              setNotice(null);
              chat.current?.say(text);
              setDraft("");
            }}
          >
            <label htmlFor={`${id}-msg`} className="text-sm font-medium">
              Your reply
            </label>
            <textarea
              id={`${id}-msg`}
              value={draft}
              maxLength={MAX_MESSAGE}
              rows={2}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  e.currentTarget.form?.requestSubmit();
                }
              }}
              aria-describedby={`${id}-hint`}
              className="rounded-lg border border-input bg-background px-3 py-2 text-base focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
            />
            <div className="flex items-center justify-between gap-3">
              <span id={`${id}-hint`} className="text-sm text-muted-foreground">
                Enter sends, Shift+Enter adds a line. Sending while Meena replies cuts in.
              </span>
              <Button type="submit" size="lg" disabled={!draft.trim()}>
                Send
              </Button>
            </div>
          </form>
  );

  return (
    <div className="mx-auto grid w-full max-w-7xl flex-1 gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:py-10">
      <section aria-labelledby="text-heading" className="flex flex-col gap-5 rounded-xl border bg-card p-5 shadow-card sm:p-6">
        <h1 id="text-heading" className="text-xl font-semibold tracking-tight sm:text-title">
          Practise by text
        </h1>
        <p className="text-muted-foreground">
          The same practice as a call, typed instead of spoken. Meena is an AI character.
          {MOCK_MODE && " Demo data: replays a recorded chat."}
        </p>
        <p role="status" className="text-base font-medium">
          {label}
        </p>

        {status === "idle" && (
          <form
            className="flex flex-col gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              if (consent && !starting) void begin();
            }}
          >
            <label className="flex flex-col gap-1.5 text-sm font-medium">
              Scenario
              <select
                value={scenario}
                onChange={(e) => setScenario(e.target.value)}
                className="h-11 rounded-lg border border-input bg-background px-3 text-base font-normal"
              >
                {SCENARIOS.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-start gap-3 text-sm">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
                className="mt-0.5 size-5 shrink-0 accent-primary"
              />
              <span>
                I understand Meena is an AI character and this is practice only. I won&apos;t share
                real patient information.
              </span>
            </label>
            <Button type="submit" size="lg" className="w-fit" disabled={!consent || starting}>
              {starting ? "Starting…" : "Start text practice"}
            </Button>
          </form>
        )}

        {disclosure && status !== "idle" && (
          <p className="rounded-lg bg-muted px-4 py-3 text-sm">{disclosure}</p>
        )}
        {notice && (
          <p role="alert" className="text-sm text-danger">
            {notice}
          </p>
        )}

        {active && (
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="lg" onClick={() => chat.current?.pause()}>
              Pause
            </Button>
            <Button
              variant="destructive"
              size="lg"
              // Same as the console's End: the dark tinted fill is below 4.5:1, an outline is not.
              className="dark:border-destructive/50 dark:bg-transparent"
              onClick={() => chat.current?.end()}
            >
              End
            </Button>
          </div>
        )}

        {(status === "ended" || status === "error" || status === "busy") && (
          <div className="flex flex-wrap gap-2">
            {state.reportUrl && (
              <Button asChild size="lg">
                <Link href={state.reportUrl}>View report</Link>
              </Button>
            )}
            <Button variant="outline" size="lg" onClick={again}>
              Start again
            </Button>
          </div>
        )}
      </section>

      <section aria-labelledby="text-live-heading" className="flex min-h-80 flex-col rounded-xl border bg-card p-5 shadow-card sm:p-6">
        <h2 id="text-live-heading" className="text-sm font-semibold tracking-wide text-muted-foreground uppercase">
          Conversation
        </h2>
        <LivePanel state={state} composer={active ? composer : null} />
      </section>
    </div>
  );
}
