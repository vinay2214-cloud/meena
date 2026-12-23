// SSE events for the console. Every type here is GENERATED from contracts/sse-event.schema.json
// (lib/contracts/generated/sse-event.ts) or derived from it; nothing restates the contract.
import { sseEventSchema, type SseEvent } from "./generated/sse-event";
import { matchesSchema } from "./validate";

export type CallEvent = SseEvent;
export type SseEventType = CallEvent["type"];
export type CallEventOf<K extends SseEventType> = Extract<CallEvent, { type: K }>;
type DataOf<K extends SseEventType> = CallEventOf<K>["data"];

export type ServerCallState = DataOf<"state.changed">["state"];
export type TaggedEvent = DataOf<"turn.tags">["events"][number];
export type FactCheck = DataOf<"turn.tags">["fact_checks"][number];
export type PromiseTag = DataOf<"turn.tags">["promises"][number];
export type EventCode = TaggedEvent["code"];
export type ReasonCode = DataOf<"trust.changed">["reason_codes"][number];
export type Stance = DataOf<"trust.changed">["stance"];
export type Outcome = DataOf<"call.completed">["outcome"];
export type SafetyKind = DataOf<"safety.flag">["kind"];
export type UsageStatus = DataOf<"usage.update">["status"];

/** Every SSE event type, in schema order. */
export const SSE_EVENT_TYPES: readonly SseEventType[] = sseEventSchema.oneOf.map(
  (branch) => branch.properties.type.const,
);

type Branch = (typeof sseEventSchema.oneOf)[number];
type TrustBranch = Extract<Branch, { properties: { type: { const: "trust.changed" } } }>;
const trustBranch = sseEventSchema.oneOf.find(
  (b): b is TrustBranch => b.properties.type.const === "trust.changed",
);
/** trust.changed reason codes, read from the schema. */
export const REASON_CODES: readonly ReasonCode[] =
  trustBranch?.properties.data.properties.reason_codes.items.enum ?? [];

/** Parses one SSE `data` payload. Returns null for anything that does not match the contract. */
export function parseCallEvent(raw: string): CallEvent | null {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return null;
  }
  return matchesSchema(sseEventSchema, value) ? (value as CallEvent) : null;
}
