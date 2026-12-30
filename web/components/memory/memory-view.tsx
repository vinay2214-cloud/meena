"use client";

import { CircleCheck, CircleDashed, CircleHelp, CircleX } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { STANCE_LABELS } from "@/components/live/trust-meter";
import { Sparkline } from "@/components/report/report-body";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ApiError } from "@/lib/api";
import { MOCK_MODE } from "@/lib/config";
import {
  deleteMemory,
  EMPTY_MEMORY,
  getMemory,
  historyPoints,
  isEmptyMemory,
  traitLabel,
  type MemorySnapshot,
  type PromiseStatus,
  type TrustHistoryEntry,
} from "@/lib/memory";
import { OUTCOME_LABELS } from "@/lib/outcomes";
import { cn } from "@/lib/utils";

type Load =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; memory: MemorySnapshot };

export const LOAD_ERROR = "I couldn't load what Meena remembers. Check your connection and try again.";
export const FORGET_ERROR = "I couldn't delete your data. Nothing was changed. Try again.";

// Icon and word for each status: colour is never the only signal.
const PROMISE: Record<PromiseStatus, { label: string; Icon: typeof CircleCheck; tone: string }> = {
  open: { label: "Open", Icon: CircleDashed, tone: "text-foreground" },
  kept: { label: "Kept", Icon: CircleCheck, tone: "text-success" },
  broken: { label: "Broken", Icon: CircleX, tone: "text-danger" },
  unknown: { label: "Not sure", Icon: CircleHelp, tone: "text-muted-foreground" },
};

const day = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

function Section({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="rounded-xl border bg-card p-5 shadow-card sm:p-6">
      <h2 id={id} className="text-sm font-semibold tracking-wide text-muted-foreground uppercase">
        {title}
      </h2>
      <div className="mt-3">{children}</div>
    </section>
  );
}

/** One line per finished call, plus a start-to-end trust line across them. */
function TrustHistory({ history }: { history: readonly TrustHistoryEntry[] }) {
  if (!history.length) return null;
  return (
    <div className="mt-4 flex flex-col gap-2">
      <h3 className="text-sm font-medium">Trust across calls</h3>
      <div className="text-primary">
        <Sparkline points={historyPoints(history)} />
      </div>
      <ol className="flex flex-col gap-1 text-sm">
        {history.map((c) => (
          <li key={c.call_number} className="flex flex-wrap gap-x-2">
            <span className="font-medium">Call {c.call_number}</span>
            <span className="text-muted-foreground">{day(c.ended_at)}</span>
            <span>· {OUTCOME_LABELS[c.outcome]}</span>
            <span className="text-muted-foreground">
              · trust <span className="font-mono">{Math.round(c.trust_start)}</span> to{" "}
              <span className="font-mono">{Math.round(c.trust_end)}</span>
            </span>
          </li>
        ))}
      </ol>
      <p className="text-sm text-muted-foreground">
        A new call starts from what she remembers, not from where the last one ended. Trust is a simulation variable, not your score.
      </p>
    </div>
  );
}

export function MemoryDetails({ memory }: { memory: MemorySnapshot }) {
  return (
    <div className="flex flex-col gap-4">
      <Section id="memory-calls" title="Your calls">
        <p className="text-base">
          <span className="font-mono">{memory.calls_count}</span>{" "}
          {memory.calls_count === 1 ? "call" : "calls"} with Meena so far.
        </p>
        {(memory.last_outcome || memory.last_stance) && (
          <dl className="mt-3 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
            {memory.last_outcome && (
              <>
                <dt className="text-muted-foreground">How the last call ended</dt>
                <dd>{OUTCOME_LABELS[memory.last_outcome]}</dd>
              </>
            )}
            {memory.last_stance && (
              <>
                <dt className="text-muted-foreground">Where she was at the end</dt>
                <dd>{STANCE_LABELS[memory.last_stance]}</dd>
              </>
            )}
            {memory.last_concern && (
              <>
                <dt className="text-muted-foreground">What still worries her</dt>
                <dd>{memory.last_concern}</dd>
              </>
            )}
          </dl>
        )}
        <TrustHistory history={memory.trust_history} />
      </Section>

      {memory.last_summary && (
        <Section id="memory-summary" title="Last call, in short">
          <p className="text-base">{memory.last_summary}</p>
        </Section>
      )}

      <Section id="memory-promises" title="Promises you made">
        {memory.promises.length === 0 ? (
          <p className="text-sm text-muted-foreground">No promises yet.</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {memory.promises.map((p, i) => {
              const s = PROMISE[p.status];
              return (
                <li key={`${p.made_at}-${i}`} className="flex items-start gap-3">
                  <s.Icon aria-hidden="true" className={cn("mt-0.5 size-5 shrink-0", s.tone)} />
                  <div className="flex flex-col gap-0.5">
                    <span>{p.text}</span>
                    <span className="text-sm text-muted-foreground">
                      <span className={cn("font-medium", s.tone)}>{s.label}</span>
                      {" · "}made {day(p.made_at)}
                      {p.due_hint && <> · due {p.due_hint}</>}
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      <Section id="memory-traits" title="What she has noticed about you">
        {memory.traits.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nothing yet.</p>
        ) : (
          <ul className="flex flex-wrap gap-2">
            {memory.traits.map((t) => (
              <li key={t} className="rounded-full border bg-muted px-3 py-1 text-sm">
                {traitLabel(t)}
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}

/** /memory (T9, R6): what Meena remembers, and "Forget me" behind a confirm dialog. */
export function MemoryView() {
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [forgetting, setForgetting] = useState(false);
  const [forgetError, setForgetError] = useState<string | null>(null);
  const statusRef = useRef<HTMLParagraphElement>(null);
  const abort = useRef<AbortController | null>(null);

  const fetchMemory = useCallback(() => {
    abort.current?.abort();
    const ctrl = (abort.current = new AbortController());
    setLoad({ kind: "loading" });
    getMemory(ctrl.signal).then(
      (memory) => setLoad({ kind: "ready", memory }),
      (err: unknown) => {
        if (ctrl.signal.aborted) return;
        // No memory yet can come back as 404 from some adapters: treat it as empty, not broken.
        if (err instanceof ApiError && err.code === "NOT_FOUND") {
          setLoad({ kind: "ready", memory: EMPTY_MEMORY });
        } else setLoad({ kind: "error", message: LOAD_ERROR });
      },
    );
  }, []);

  useEffect(() => {
    // Fetch on mount; setState happens in the promise callbacks.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchMemory();
    return () => abort.current?.abort();
  }, [fetchMemory]);

  const forget = async () => {
    setForgetting(true);
    setForgetError(null);
    try {
      await deleteMemory();
      setConfirmOpen(false);
      setLoad({ kind: "ready", memory: EMPTY_MEMORY });
      // After the dialog closes, move focus to the confirmation so it is announced.
      requestAnimationFrame(() => statusRef.current?.focus());
    } catch {
      setForgetError(FORGET_ERROR);
    } finally {
      setForgetting(false);
    }
  };

  const empty = load.kind === "ready" && isEmptyMemory(load.memory);

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-10 sm:px-6 lg:py-16">
      <header className="flex flex-col gap-3">
        <h1 className="text-title font-semibold tracking-tight">What Meena remembers about you</h1>
        <p className="text-base text-muted-foreground">
          Meena remembers so practice feels like a relationship, not a quiz. She is an AI character,
          and this is practice data only.
        </p>
        {MOCK_MODE && <p className="text-sm text-muted-foreground">Demo data: a made-up caller.</p>}
      </header>

      {load.kind === "loading" && (
        <p role="status" className="text-muted-foreground">
          Loading…
        </p>
      )}

      {load.kind === "error" && (
        <div className="flex flex-col items-start gap-3">
          <p role="alert">{load.message}</p>
          <Button variant="outline" size="lg" onClick={fetchMemory}>
            Try again
          </Button>
        </div>
      )}

      {load.kind === "ready" && empty && (
        <div className="flex flex-col items-start gap-3">
          <p
            ref={statusRef}
            tabIndex={-1}
            role="status"
            className="rounded-lg text-base font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            Meena doesn&apos;t remember anything about you yet.
          </p>
          <p className="text-muted-foreground">
            Call her, and next time she will remember how it went and what you promised.
          </p>
          <Button asChild size="lg">
            <Link href="/">Back to practice</Link>
          </Button>
        </div>
      )}

      {load.kind === "ready" && !empty && (
        <>
          <MemoryDetails memory={load.memory} />
          <div className="flex flex-col items-start gap-2">
            <Button variant="destructive" size="lg" onClick={() => setConfirmOpen(true)}>
              Forget me
            </Button>
            <p className="text-sm text-muted-foreground">
              Deletes your calls, promises and notes from Meena&apos;s memory.
            </p>
          </div>
        </>
      )}

      <Dialog
        open={confirmOpen}
        onOpenChange={(open) => {
          if (forgetting) return;
          setConfirmOpen(open);
          setForgetError(null);
        }}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Forget everything about you?</DialogTitle>
            <DialogDescription>
              Meena will forget your calls, your promises and what she noticed about you. Your next
              call starts fresh. This can&apos;t be undone.
            </DialogDescription>
          </DialogHeader>
          {forgetError && (
            <p role="alert" className="text-sm text-danger">
              {forgetError}
            </p>
          )}
          <DialogFooter>
            <DialogClose asChild>
              <Button variant="outline" size="lg" disabled={forgetting}>
                Keep my data
              </Button>
            </DialogClose>
            <Button variant="destructive" size="lg" onClick={() => void forget()} disabled={forgetting}>
              {forgetting ? "Forgetting…" : "Forget me"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
