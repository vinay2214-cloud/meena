import type { CSSProperties } from "react";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { CallSessionState } from "@/lib/call-session";
import type { Stance } from "@/lib/contracts/events";

import { formatDelta } from "./event-chips";

export const STANCE_LABELS: Record<Stance, string> = {
  closing: "Meena is closing off",
  guarded: "Meena is guarded",
  listening: "Meena is listening",
  open: "Meena is opening up",
  ready: "Meena is ready for a next step",
};

const HELP = "A simulation variable. Not your score.";

/**
 * Trust as number + stance label + bar (R3). The colour follows the orb's cool-to-warm tint but
 * is never the only signal. The bar eases to the new value; the number updates at once.
 */
export function TrustMeter({ trust }: { trust: CallSessionState["trust"] }) {
  const value = trust ? Math.round(Math.min(100, Math.max(0, trust.value))) : null;
  const label = trust ? STANCE_LABELS[trust.stance] : "Starts when the call does";
  const style = {
    width: `${value ?? 0}%`,
    background: `color-mix(in oklab, var(--cool), var(--warm) ${value ?? 0}%)`,
  } as CSSProperties;

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-3">
        <Tooltip>
          <TooltipTrigger
            type="button"
            className="rounded-sm text-sm font-semibold tracking-wide text-muted-foreground uppercase underline decoration-dotted underline-offset-4 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            Trust
            <span className="sr-only">: {HELP}</span>
          </TooltipTrigger>
          <TooltipContent>{HELP}</TooltipContent>
        </Tooltip>
        <span className="font-mono text-sm">
          {value ?? "–"}
          {trust && trust.delta !== 0 && (
            <span className="ml-1.5 text-muted-foreground">({formatDelta(trust.delta)})</span>
          )}
        </span>
      </div>
      <div
        role="meter"
        aria-label="Trust"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={value ?? 0}
        aria-valuetext={value === null ? label : `${value} of 100. ${label}`}
        className="h-2.5 overflow-hidden rounded-full bg-muted"
      >
        <div
          className="h-full rounded-full transition-[width,background-color] duration-(--duration-max) ease-(--ease-standard)"
          style={style}
        />
      </div>
      <p className="text-sm">
        {label}
        <span className="text-muted-foreground"> · simulation, not your score</span>
      </p>
    </div>
  );
}
