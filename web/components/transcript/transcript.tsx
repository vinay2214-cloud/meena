"use client";

import { useEffect, useRef } from "react";

import { TooltipProvider } from "@/components/ui/tooltip";
import type { MeenaTurn, Turn, UserTurn } from "@/lib/call-session";
import { cn } from "@/lib/utils";

import { LatencyChip } from "./latency-chip";

/** Last few words before the cut, for the ✂ marker: "…last time he". */
export function cutPoint(text: string, words = 4): string {
  const parts = text.trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return "";
  return (parts.length > words ? "…" : "") + parts.slice(-words).join(" ");
}

function Speaker({ children }: { children: string }) {
  return <span className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">{children}</span>;
}

function UserBubble({ turn }: { turn: UserTurn }) {
  return (
    <li className="flex flex-col items-end gap-1">
      <Speaker>You</Speaker>
      <p lang={turn.lang || undefined} className="max-w-[85%] rounded-xl rounded-tr-sm bg-primary/10 px-3 py-2">
        {turn.text}
      </p>
    </li>
  );
}

function MeenaBubble({ turn, lang }: { turn: MeenaTurn; lang: string | null }) {
  const interrupted = turn.status === "interrupted";
  const streaming = turn.status === "streaming";
  return (
    <li className="flex flex-col items-start gap-1" aria-busy={streaming || undefined}>
      <Speaker>Meena</Speaker>
      <p lang={lang ?? undefined} className="max-w-[85%] rounded-xl rounded-tl-sm bg-highlight/15 px-3 py-2">
        {turn.text || (streaming ? <span aria-label="Meena is speaking">…</span> : null)}
        {interrupted && turn.text && <span aria-hidden="true">…</span>}
        {streaming && turn.text && (
          <span aria-hidden="true" className="ml-0.5 inline-block w-2 animate-pulse">
            ▍
          </span>
        )}
      </p>
      {turn.latencyMs !== null && <LatencyChip ms={turn.latencyMs} />}
      {interrupted && (
        <p className="text-sm text-muted-foreground">
          <span aria-hidden="true">✂ </span>
          You cut in{turn.text ? <> at &ldquo;{cutPoint(turn.text)}&rdquo;</> : null}
        </p>
      )}
    </li>
  );
}

export interface TranscriptProps {
  turns: Turn[];
  /** Session language, used for Meena's lines. */
  lang: string | null;
  className?: string;
}

/**
 * Live captions (R2). Polite live region that never takes focus. Follows new lines only while the
 * reader is already at the bottom, so scrolling up to reread is not interrupted.
 */
export function Transcript({ turns, lang, className }: TranscriptProps) {
  const scroller = useRef<HTMLDivElement>(null);
  const pinned = useRef(true);

  useEffect(() => {
    const el = scroller.current;
    if (el && pinned.current) el.scrollTop = el.scrollHeight;
  }, [turns]);

  const visible = turns.filter((t) => t.role === "meena" || t.text);

  return (
    <TooltipProvider>
      <div
        ref={scroller}
        onScroll={(e) => {
          const el = e.currentTarget;
          pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 48;
        }}
        className={cn("overflow-y-auto overscroll-contain", className)}
      >
        <ol aria-live="polite" aria-label="Live transcript" className="flex flex-col gap-4 py-2">
          {visible.map((t) =>
            t.role === "user" ? (
              <UserBubble key={`u${t.idx}`} turn={t} />
            ) : (
              <MeenaBubble key={`m${t.idx}`} turn={t} lang={lang} />
            ),
          )}
        </ol>
        {!visible.length && (
          <p className="py-10 text-center text-muted-foreground">The conversation shows here as you talk.</p>
        )}
      </div>
    </TooltipProvider>
  );
}
