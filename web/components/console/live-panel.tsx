"use client";

import { EventChips } from "@/components/live/event-chips";
import { FactBadges } from "@/components/live/fact-badges";
import { TrustMeter } from "@/components/live/trust-meter";
import { formatSeconds } from "@/components/transcript/latency-chip";
import { Transcript } from "@/components/transcript/transcript";
import { TooltipProvider } from "@/components/ui/tooltip";
import type { CallSessionState } from "@/lib/call-session";
import { callFactChecks, latencyStats, latestTagged } from "@/lib/live-selectors";

function Heading({ id, children }: { id: string; children: string }) {
  return (
    <h3 id={id} className="mb-2 text-sm font-semibold tracking-wide text-muted-foreground uppercase">
      {children}
    </h3>
  );
}

/** Right-hand column of the judge console (UI spec §4.1): transcript, then trust, events, facts. */
export function LivePanel({ state, composer }: { state: CallSessionState; composer?: React.ReactNode }) {
  const tagged = latestTagged(state.turns);
  const latency = latencyStats(state.turns);

  return (
    <TooltipProvider>
      {/* Fixed height so a growing transcript never shifts the page (UI spec §9). */}
      <Transcript turns={state.turns} lang={state.lang} className="h-72 lg:h-96" />
      {/* The text twin's reply box, kept next to the conversation it answers. */}
      {composer}

      <div className="mt-4 flex flex-col gap-5 border-t pt-4">
        <TrustMeter trust={state.trust} />
        <section aria-labelledby="events-heading">
          <Heading id="events-heading">Events</Heading>
          <EventChips events={tagged?.tags ?? []} turnIdx={tagged?.idx ?? null} />
        </section>
        <section aria-labelledby="facts-heading">
          <Heading id="facts-heading">Facts</Heading>
          <FactBadges checks={callFactChecks(state.turns)} />
        </section>
        {latency && (
          <p className="font-mono text-sm text-muted-foreground">
            Server response time · median {formatSeconds(latency.p50)} · last {formatSeconds(latency.last)}
          </p>
        )}
      </div>
    </TooltipProvider>
  );
}
