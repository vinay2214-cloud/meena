// GET /api/memory (docs/05 §1): contracts/memory.schema.json, generated into
// lib/contracts/generated/memory.ts. An unknown or missing browser ID gets the empty snapshot.
import { apiFetch } from "@/lib/api";
import { browserIdHeaders, forgetBrowserId } from "@/lib/browser-id";
import { MOCK_MODE } from "@/lib/config";
import { memorySchema, type MemorySnapshot } from "@/lib/contracts/generated/memory";
import { matchesSchema } from "@/lib/contracts/validate";

export type { MemorySnapshot };
export type PromiseMemory = MemorySnapshot["promises"][number];
export type PromiseStatus = PromiseMemory["status"];
export type TrustHistoryEntry = MemorySnapshot["trust_history"][number];

export const parseMemory = (json: unknown): MemorySnapshot | null =>
  matchesSchema(memorySchema, json) ? (json as MemorySnapshot) : null;

export const EMPTY_MEMORY: MemorySnapshot = {
  calls_count: 0,
  last_outcome: null,
  last_stance: null,
  traits: [],
  promises: [],
  last_concern: null,
  last_summary: null,
  trust_history: [],
};

/** True when Meena remembers nothing: a first-time caller, or right after "Forget me". */
export const isEmptyMemory = (m: MemorySnapshot) =>
  m.calls_count === 0 &&
  m.traits.length === 0 &&
  m.promises.length === 0 &&
  m.trust_history.length === 0 &&
  !m.last_summary;

const mockFetch = async () => (await import("@/lib/mock-memory")).mockMemoryFetch;

/** GET /api/memory for this browser's ID; without one the server returns the empty snapshot. */
export async function getMemory(signal?: AbortSignal, fetchImpl?: typeof fetch): Promise<MemorySnapshot> {
  return apiFetch("/api/memory", {
    signal,
    headers: browserIdHeaders(),
    parse: parseMemory,
    fetchImpl: fetchImpl ?? (MOCK_MODE ? await mockFetch() : undefined),
  });
}

/**
 * DELETE /api/memory ("Forget me"). Only after the 204 is the stored browser ID removed, so a
 * failed delete leaves both the data and the ID in place. The next call starts as a new caller.
 */
export async function deleteMemory(signal?: AbortSignal, fetchImpl?: typeof fetch): Promise<void> {
  await apiFetch("/api/memory", {
    method: "DELETE",
    signal,
    headers: browserIdHeaders(),
    fetchImpl: fetchImpl ?? (MOCK_MODE ? await mockFetch() : undefined),
  });
  forgetBrowserId();
}

/** Known traits in plain words; any other trait is shown with its underscores as spaces. */
const TRAIT_LABELS: Record<string, string> = {
  felt_pressured: "Felt pressured last time",
  prefers_husband_first: "Wants to talk to her husband first",
};

export const traitLabel = (trait: string) =>
  TRAIT_LABELS[trait] ?? trait.charAt(0).toUpperCase() + trait.slice(1).replaceAll("_", " ");

/** Each call's start and end trust, oldest first: the points of the memory sparkline. */
export const historyPoints = (history: readonly TrustHistoryEntry[]): number[] =>
  history.flatMap((c) => [c.trust_start, c.trust_end]);
