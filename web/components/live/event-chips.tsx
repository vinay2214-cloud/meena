import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { EventCode, TaggedEvent } from "@/lib/contracts/events";

// Descriptive names for the tagger's codes (docs/05 §5). They describe, they don't grade.
export const EVENT_LABELS: Record<EventCode, string> = {
  OPEN_Q: "Open question",
  AFFIRM: "Affirmed her",
  REFLECT: "Reflected back",
  VALIDATE: "Validated a feeling",
  ASK_PERMISSION: "Asked permission",
  INFO_WITH_CONSENT: "Shared info she agreed to",
  CHECK_UNDERSTANDING: "Checked understanding",
  ELICIT_DECISION_MAKERS: "Asked who decides",
  ADDRESS_PRACTICAL: "Practical help",
  RECOGNISE_REFUSAL: "Respected her choice",
  SAFETY_NET: "Safety net",
  FOUR_KEY_MESSAGES: "Four key messages",
  PRESSURE: "Pressure",
  DISMISS_MYTH: "Brushed off a worry",
  OVERPROMISE: "Overpromised",
  INFO_DUMP: "A lot at once",
  PRESUMPTIVE_OVERRIDE: "Assumed a yes",
  OUT_OF_SCOPE_ADVICE: "Advice beyond the role",
  // Set by code, not the tagger (contracts/sse-event.schema.json).
  FACT_CONTRADICTION: "Differs from the fact sheet",
  MEMORY_LAST_CALL_AGREED_OR_DEFERRED: "Remembers last call's plan",
  MEMORY_FELT_PRESSURED: "Remembers feeling pressured",
  MEMORY_BROKEN_PROMISE: "Remembers a promise not kept",
};

/** +4 / −3 / ±0, with a real minus sign. */
export function formatDelta(delta: number): string {
  const n = Math.round(delta);
  if (n === 0) return "±0";
  return n > 0 ? `+${n}` : `−${Math.abs(n)}`;
}

/**
 * What the tagger noticed in the latest turn (R3). Keyed by turn so new chips slide in.
 * Each chip is focusable; hover or focus shows the evidence quote and the trust change.
 */
export function EventChips({ events, turnIdx }: { events: TaggedEvent[]; turnIdx: number | null }) {
  if (!events.length) {
    return <p className="text-sm text-muted-foreground">Nothing tagged yet.</p>;
  }
  return (
    <ul key={turnIdx ?? "none"} className="flex gap-2 overflow-x-auto pb-1 sm:flex-wrap" aria-label="Events in the latest turn">
      {events.map((e, i) => (
        <li
          key={`${e.code}-${i}`}
          className="shrink-0 animate-in duration-200 fade-in slide-in-from-bottom-1 fill-mode-both"
          style={{ animationDelay: `${i * 60}ms` }}
        >
          <Tooltip>
            <TooltipTrigger
              type="button"
              className="inline-flex items-center gap-1.5 rounded-full border bg-background px-3 py-1 text-sm focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
            >
              {EVENT_LABELS[e.code]}
              <span className="font-mono text-xs text-muted-foreground">{formatDelta(e.delta)}</span>
              <span className="sr-only">trust. Evidence: {e.evidence}</span>
            </TooltipTrigger>
            <TooltipContent className="max-w-64">
              <span className="flex flex-col gap-0.5">
                <span className="font-mono text-xs">{e.code}</span>
                <span>&ldquo;{e.evidence}&rdquo;</span>
                <span>Trust {formatDelta(e.delta)}</span>
              </span>
            </TooltipContent>
          </Tooltip>
        </li>
      ))}
    </ul>
  );
}
