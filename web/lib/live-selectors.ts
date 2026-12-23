// What the live panels show, derived from the call-session turns.
import type { Turn, UserTurn } from "@/lib/call-session";
import type { FactCheck } from "@/lib/contracts/events";

/** The most recent user turn the tagger has labelled; its events are the "latest" chips. */
export function latestTagged(turns: Turn[]): UserTurn | null {
  for (let i = turns.length - 1; i >= 0; i--) {
    const t = turns[i];
    if (t.role === "user" && t.tags.length) return t;
  }
  return null;
}

/** Fact checks over the whole call, one per fact id, keeping the latest stance. */
export function callFactChecks(turns: Turn[]): FactCheck[] {
  const byId = new Map<string, FactCheck>();
  for (const t of turns) {
    if (t.role !== "user") continue;
    for (const c of t.factChecks) {
      byId.delete(c.fact_id); // re-insert so the newest check sorts last
      byId.set(c.fact_id, c);
    }
  }
  return [...byId.values()];
}

/** Median and last server response time over Meena's turns, in ms. */
export function latencyStats(turns: Turn[]): { p50: number; last: number } | null {
  const ms = turns.flatMap((t) => (t.role === "meena" && t.latencyMs !== null ? [t.latencyMs] : []));
  if (!ms.length) return null;
  const sorted = [...ms].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  const p50 = sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  return { p50, last: ms[ms.length - 1] };
}
