// GET /api/memory returns the caller's MemorySnapshot (docs/05 §1, docs/02 §6). contracts/ has no
// schema for it yet, so this mirrors the server model in server/app/memory/base.py field for field
// and reuses the outcome and stance enums from the generated SSE schema. Replace it with a
// generated type if a memory contract is added.
import { apiFetch } from "@/lib/api";
import { MOCK_MODE } from "@/lib/config";
import type { Outcome, Stance } from "@/lib/contracts/events";
import { sseEventSchema } from "@/lib/contracts/generated/sse-event";
import { matchesSchema } from "@/lib/contracts/validate";

export type PromiseStatus = "open" | "kept" | "broken" | "unknown";

export interface PromiseMemory {
  text: string;
  made_at: string;
  status: PromiseStatus;
  due_hint: string | null;
}

export interface MemorySnapshot {
  calls_count: number;
  last_outcome: Outcome | null;
  last_stance: Stance | null;
  traits: string[];
  promises: PromiseMemory[];
  last_concern: string | null;
  last_summary: string | null;
}

type Branch = (typeof sseEventSchema.oneOf)[number];
const dataOf = (type: string) =>
  (sseEventSchema.oneOf as readonly Branch[]).find((b) => b.properties.type.const === type)!.properties
    .data as { properties: Record<string, { enum: readonly string[] }> };
const OUTCOMES = dataOf("call.completed").properties.outcome!.enum;
const STANCES = dataOf("trust.changed").properties.stance!.enum;

const nullable = (s: object) => ({ oneOf: [s, { type: "null" }] });

/** JSON Schema of the server's MemorySnapshot (extra="forbid"; pydantic defaults fill gaps). */
export const memorySnapshotSchema = {
  type: "object",
  additionalProperties: false,
  required: ["calls_count", "traits", "promises"],
  properties: {
    calls_count: { type: "integer", minimum: 0 },
    last_outcome: nullable({ enum: OUTCOMES }),
    last_stance: nullable({ enum: STANCES }),
    traits: { type: "array", items: { type: "string", pattern: "^[a-z][a-z_]{0,39}$" } },
    promises: {
      type: "array",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["text", "made_at"],
        properties: {
          text: { type: "string", maxLength: 120 },
          made_at: { type: "string", format: "date-time" },
          status: { enum: ["open", "kept", "broken", "unknown"] },
          due_hint: nullable({ type: "string", maxLength: 40 }),
        },
      },
    },
    last_concern: nullable({ type: "string" }),
    last_summary: nullable({ type: "string" }),
  },
} as const;

/** Validates and fills the pydantic defaults, so the UI never meets an undefined field. */
export function parseMemory(json: unknown): MemorySnapshot | null {
  if (!matchesSchema(memorySnapshotSchema, json)) return null;
  const m = json as Partial<MemorySnapshot> & Pick<MemorySnapshot, "calls_count" | "traits" | "promises">;
  return {
    calls_count: m.calls_count,
    last_outcome: m.last_outcome ?? null,
    last_stance: m.last_stance ?? null,
    traits: m.traits,
    promises: m.promises.map((p) => ({
      text: p.text,
      made_at: p.made_at,
      status: p.status ?? "open",
      due_hint: p.due_hint ?? null,
    })),
    last_concern: m.last_concern ?? null,
    last_summary: m.last_summary ?? null,
  };
}

export const EMPTY_MEMORY: MemorySnapshot = {
  calls_count: 0,
  last_outcome: null,
  last_stance: null,
  traits: [],
  promises: [],
  last_concern: null,
  last_summary: null,
};

/** True when Meena remembers nothing: a first-time caller, or right after "Forget me". */
export const isEmptyMemory = (m: MemorySnapshot) =>
  m.calls_count === 0 && m.traits.length === 0 && m.promises.length === 0 && !m.last_summary;

const mockFetch = async () => (await import("@/lib/mock-memory")).mockMemoryFetch;

/** GET /api/memory (caller_key cookie). */
export async function getMemory(signal?: AbortSignal, fetchImpl?: typeof fetch): Promise<MemorySnapshot> {
  return apiFetch("/api/memory", {
    signal,
    parse: parseMemory,
    fetchImpl: fetchImpl ?? (MOCK_MODE ? await mockFetch() : undefined),
  });
}

/** DELETE /api/memory ("Forget me"). */
export async function deleteMemory(signal?: AbortSignal, fetchImpl?: typeof fetch): Promise<void> {
  return apiFetch("/api/memory", {
    method: "DELETE",
    signal,
    fetchImpl: fetchImpl ?? (MOCK_MODE ? await mockFetch() : undefined),
  });
}

/** Known traits in plain words; any other trait is shown with its underscores as spaces. */
const TRAIT_LABELS: Record<string, string> = {
  felt_pressured: "Felt pressured last time",
  prefers_husband_first: "Wants to talk to her husband first",
};

export const traitLabel = (trait: string) =>
  TRAIT_LABELS[trait] ?? trait.charAt(0).toUpperCase() + trait.slice(1).replaceAll("_", " ");
