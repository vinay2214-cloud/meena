// Typed SSE events for the console, plus a runtime parser for the trust boundary.
//
// The envelope and the event-type list are GENERATED from contracts/sse-event.schema.json.
// That schema does not define per-type `data` yet (its $comment defers them to the 22 Dec freeze),
// so the data shapes below follow docs/05-API-AND-DATA-CONTRACTS.md §3. When the schema gains
// oneOf branches, replace EventDataMap with the generated types.
import type { SseEvent } from "./generated/sse-event";
import type { TurnTags } from "./generated/turn-tags";

export type SseEventType = SseEvent["type"];
export type EventCode = TurnTags["events"][number]["code"];
export type FactStance = NonNullable<TurnTags["fact_claims"]>[number]["stance"];
export type PromiseTag = NonNullable<TurnTags["promises"]>[number];

export type ServerCallState =
  | "disclosure"
  | "listening"
  | "thinking"
  | "speaking"
  | "paused"
  | "ended"
  | "error";
export type Stance = "closing" | "guarded" | "listening" | "open" | "ready";
export type Outcome =
  | "AGREED_NEXT_STEP"
  | "DEFERRED"
  | "INFORMED_REFUSAL_RESPECTED"
  | "ENDED_BY_MEENA"
  | "PAUSED"
  | "TIMEOUT";
export type SafetyKind = "filter_trip" | "oos_advice" | "pause";

export interface TaggedEvent {
  code: EventCode;
  evidence: string;
  delta: number;
}
export interface FactCheck {
  fact_id: string;
  stance: FactStance;
}

export interface EventDataMap {
  "call.started": {
    scenario_id: string;
    lang: string;
    call_number: number;
    memory_snapshot_summary: string | null;
  };
  "state.changed": { state: ServerCallState };
  "turn.user": { idx: number; text: string; lang: string };
  "turn.tags": {
    idx: number;
    events: TaggedEvent[];
    fact_checks: FactCheck[];
    promises: PromiseTag[];
  };
  "trust.changed": { trust: number; stance: Stance; delta: number; reason_codes: EventCode[] };
  "turn.meena.delta": { idx: number; text_delta: string };
  "turn.meena.completed": {
    idx: number;
    text: string;
    latency_ms: number;
    interrupted: boolean;
    filler_used: boolean;
  };
  "turn.interrupted": { idx: number; truncated_text: string; duration_until_interrupt_ms: number };
  "safety.flag": { kind: SafetyKind; idx: number };
  "call.completed": { outcome: Outcome; duration_s: number; report_url: string };
  "feedback.ready": { report_url: string };
  "usage.update": { spent_usd: number; daily_cap_usd: number };
}

type Envelope = Omit<SseEvent, "type" | "data">;
export type CallEvent = {
  [K in SseEventType]: Envelope & { type: K; data: EventDataMap[K] };
}[SseEventType];
export type CallEventOf<K extends SseEventType> = Extract<CallEvent, { type: K }>;

// ---- runtime validation -------------------------------------------------------------------

type Check = (v: unknown) => boolean;
const isObj = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const str: Check = (v) => typeof v === "string";
const num: Check = (v) => typeof v === "number" && Number.isFinite(v);
const int: Check = (v) => Number.isInteger(v) && (v as number) >= 0;
const bool: Check = (v) => typeof v === "boolean";
const oneOf =
  (...values: readonly string[]): Check =>
  (v) =>
    typeof v === "string" && values.includes(v);
const arrayOf =
  (item: Check): Check =>
  (v) =>
    Array.isArray(v) && v.every(item);
const nullable =
  (c: Check): Check =>
  (v) =>
    v === null || c(v);
const shape =
  (fields: Record<string, Check>, optional: Record<string, Check> = {}): Check =>
  (v) =>
    isObj(v) &&
    Object.entries(fields).every(([k, c]) => c(v[k])) &&
    Object.entries(optional).every(([k, c]) => v[k] === undefined || c(v[k]));
// Report links are rendered as hrefs later: allow same-origin paths only.
const relativePath: Check = (v) => typeof v === "string" && /^\/(?!\/)[\w\-./]*$/.test(v);

const EVENT_CODES = [
  "OPEN_Q", "AFFIRM", "REFLECT", "VALIDATE", "ASK_PERMISSION", "INFO_WITH_CONSENT",
  "CHECK_UNDERSTANDING", "ELICIT_DECISION_MAKERS", "ADDRESS_PRACTICAL", "RECOGNISE_REFUSAL",
  "SAFETY_NET", "FOUR_KEY_MESSAGES", "PRESSURE", "DISMISS_MYTH", "OVERPROMISE", "INFO_DUMP",
  "PRESUMPTIVE_OVERRIDE", "OUT_OF_SCOPE_ADVICE",
] as const satisfies readonly EventCode[];
// Fails to compile if the contract gains a code that is missing above.
const allCodesListed: Exclude<EventCode, (typeof EVENT_CODES)[number]> extends never ? true : never = true;
void allCodesListed;
const eventCode = oneOf(...EVENT_CODES);

// Record<SseEventType, …> makes the compiler reject a missing or extra event type.
const DATA_CHECKS: Record<SseEventType, Check> = {
  "call.started": shape({
    scenario_id: str,
    lang: str,
    call_number: int,
    memory_snapshot_summary: nullable(str),
  }),
  "state.changed": shape({
    state: oneOf("disclosure", "listening", "thinking", "speaking", "paused", "ended", "error"),
  }),
  "turn.user": shape({ idx: int, text: str, lang: str }),
  "turn.tags": shape({
    idx: int,
    events: arrayOf(shape({ code: eventCode, evidence: str, delta: num })),
    fact_checks: arrayOf(
      shape({ fact_id: str, stance: oneOf("consistent", "contradicts", "unrelated") }),
    ),
    promises: arrayOf(shape({ text: str }, { due_hint: nullable(str) })),
  }),
  "trust.changed": shape({
    trust: num,
    stance: oneOf("closing", "guarded", "listening", "open", "ready"),
    delta: num,
    reason_codes: arrayOf(eventCode),
  }),
  "turn.meena.delta": shape({ idx: int, text_delta: str }),
  "turn.meena.completed": shape({
    idx: int,
    text: str,
    latency_ms: num,
    interrupted: bool,
    filler_used: bool,
  }),
  "turn.interrupted": shape({ idx: int, truncated_text: str, duration_until_interrupt_ms: num }),
  "safety.flag": shape({ kind: oneOf("filter_trip", "oos_advice", "pause"), idx: int }),
  "call.completed": shape({
    outcome: oneOf(
      "AGREED_NEXT_STEP",
      "DEFERRED",
      "INFORMED_REFUSAL_RESPECTED",
      "ENDED_BY_MEENA",
      "PAUSED",
      "TIMEOUT",
    ),
    duration_s: num,
    report_url: relativePath,
  }),
  "feedback.ready": shape({ report_url: relativePath }),
  "usage.update": shape({ spent_usd: num, daily_cap_usd: num }),
};

/** Every SSE event type in the contract. */
export const SSE_EVENT_TYPES = Object.keys(DATA_CHECKS) as SseEventType[];

/** Parses one SSE `data` payload. Returns null for anything that does not match the contract. */
export function parseCallEvent(raw: string): CallEvent | null {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!isObj(value)) return null;
  const { v, call_id, ts, type, data } = value;
  if (v !== 1 || !str(call_id) || !str(ts) || Number.isNaN(Date.parse(ts as string))) return null;
  if (typeof type !== "string" || !Object.hasOwn(DATA_CHECKS, type)) return null;
  if (!DATA_CHECKS[type as SseEventType](data)) return null;
  return value as unknown as CallEvent;
}
