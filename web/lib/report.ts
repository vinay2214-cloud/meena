// GET /api/calls/{id}/report (docs/05 §1). PROVISIONAL: contracts/ has no report schema or
// report.json example yet (docs/05 §7 lists one). This shape is assembled only from documented
// parts: the outcome, event, fact-check and promise shapes of contracts/sse-event.schema.json,
// the dimensions and bands of content/rubric.yaml, and the FeedbackWriter rules in docs/03 §5
// (one strength, up to two moments to try differently, one reflection question, turn citations).
// The server sets every band; the UI never computes one. Replace with a generated type once a
// report contract lands; only this file and the mock should need to change.
import { apiFetch } from "@/lib/api";
import { MOCK_MODE } from "@/lib/config";
import type { EventCode, FactCheck, Outcome } from "@/lib/contracts/events";
import { sseEventSchema } from "@/lib/contracts/generated/sse-event";
import { matchesSchema } from "@/lib/contracts/validate";

/** Same values as PromiseMemory.status in server/app/memory/base.py. */
export type PromiseStatus = "open" | "kept" | "broken" | "unknown";

export const DIMENSIONS = [
  "exploring_concern",
  "permission_and_information",
  "decision_and_practicalities",
  "closing_well",
] as const;
export type Dimension = (typeof DIMENSIONS)[number];
export type Band = "not_yet" | "emerging" | "consistent";

/** Dimension names from UI spec §4.4. */
export const DIMENSION_LABELS: Record<Dimension, string> = {
  exploring_concern: "Exploring",
  permission_and_information: "Permission & information",
  decision_and_practicalities: "Decision & practicalities",
  closing_well: "Closing",
};

/** Band names (UI spec §4.4) and meanings (content/rubric.yaml). Descriptive, never grades. */
export const BANDS: Record<Band, { label: string; meaning: string; step: number }> = {
  not_yet: { label: "Not yet", meaning: "No clear examples in this call", step: 0 },
  emerging: { label: "Emerging", meaning: "One or two clear examples", step: 1 },
  consistent: {
    label: "Consistent",
    meaning: "Three or more clear examples with no strong negatives in this dimension",
    step: 2,
  },
};

export interface Citation {
  text: string;
  turns: number[];
}

export interface ReportTurn {
  idx: number;
  role: "trainee" | "meena";
  text: string;
  interrupted: boolean;
  /** Trust after this turn (a simulation variable), when it changed. */
  trust: number | null;
  events: { code: EventCode; delta: number }[];
}

export interface CallReport {
  call_id: string;
  scenario_id: string;
  call_number: number;
  duration_s: number;
  outcome: Outcome;
  strength: Citation;
  try_differently: Citation[];
  reflection_question: string;
  dimensions: { id: Dimension; band: Band; counts: Partial<Record<EventCode, number>> }[];
  turns: ReportTurn[];
  fact_checks: (FactCheck & { idx: number })[];
  promises: { text: string; status: PromiseStatus; due_hint: string | null }[];
  /** What the text recap says, or would say while FEATURE_SMS_RECAP is off. */
  sms_preview: { text: string; sent: boolean } | null;
}

// ---- validation: enums come from the generated SSE schema so they can't drift ---------------
type Branch = (typeof sseEventSchema.oneOf)[number];
const dataProps = (type: string) =>
  ((sseEventSchema.oneOf as readonly Branch[]).find((b) => b.properties.type.const === type)!.properties
    .data as { properties: Record<string, unknown> }).properties;
const tags = dataProps("turn.tags") as {
  events: { items: { properties: { code: unknown } } };
  fact_checks: { items: { properties: { fact_id: unknown; stance: unknown } } };
};
const OUTCOME = dataProps("call.completed").outcome;
const CODE = tags.events.items.properties.code;
const turnIdx = { type: "integer", minimum: 1 } as const;
const citation = {
  type: "object",
  additionalProperties: false,
  required: ["text", "turns"],
  properties: { text: { type: "string", minLength: 1 }, turns: { type: "array", items: turnIdx } },
} as const;
const nullable = (s: object) => ({ oneOf: [s, { type: "null" }] });

export const reportSchema = {
  type: "object",
  additionalProperties: false,
  required: [
    "call_id", "scenario_id", "call_number", "duration_s", "outcome", "strength", "try_differently",
    "reflection_question", "dimensions", "turns", "fact_checks", "promises", "sms_preview",
  ],
  properties: {
    call_id: { type: "string" },
    scenario_id: { type: "string" },
    call_number: { type: "integer", minimum: 1 },
    duration_s: { type: "integer", minimum: 0 },
    outcome: OUTCOME,
    strength: citation,
    try_differently: { type: "array", maxItems: 2, items: citation },
    reflection_question: { type: "string" },
    dimensions: {
      type: "array",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["id", "band", "counts"],
        properties: {
          id: { enum: DIMENSIONS },
          band: { enum: ["not_yet", "emerging", "consistent"] },
          counts: { type: "object" },
        },
      },
    },
    turns: {
      type: "array",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["idx", "role", "text", "interrupted", "trust", "events"],
        properties: {
          idx: turnIdx,
          role: { enum: ["trainee", "meena"] },
          text: { type: "string" },
          interrupted: { type: "boolean" },
          trust: nullable({ type: "number", minimum: 0, maximum: 100 }),
          events: {
            type: "array",
            items: {
              type: "object",
              additionalProperties: false,
              required: ["code", "delta"],
              properties: { code: CODE, delta: { type: "number" } },
            },
          },
        },
      },
    },
    fact_checks: {
      type: "array",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["idx", "fact_id", "stance"],
        properties: { idx: turnIdx, ...tags.fact_checks.items.properties },
      },
    },
    promises: {
      type: "array",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["text", "status", "due_hint"],
        properties: {
          text: { type: "string", maxLength: 120 },
          status: { enum: ["open", "kept", "broken", "unknown"] },
          due_hint: nullable({ type: "string" }),
        },
      },
    },
    sms_preview: nullable({
      type: "object",
      additionalProperties: false,
      required: ["text", "sent"],
      properties: { text: { type: "string" }, sent: { type: "boolean" } },
    }),
  },
} as const;

export const parseReport = (json: unknown): CallReport | null =>
  matchesSchema(reportSchema, json) ? (json as CallReport) : null;

export async function getReport(id: string, signal?: AbortSignal, fetchImpl?: typeof fetch): Promise<CallReport> {
  const impl = fetchImpl ?? (MOCK_MODE ? (await import("@/lib/mock-report")).mockReportFetch : undefined);
  return apiFetch(`/api/calls/${encodeURIComponent(id)}/report`, { signal, parse: parseReport, fetchImpl: impl });
}

/** "1 min 35 s". */
export function formatDuration(s: number): string {
  const m = Math.floor(s / 60);
  const r = s % 60;
  return m ? `${m} min${r ? ` ${r} s` : ""}` : `${r} s`;
}

/** Plain text for "Copy summary": outcome, strength, moments and the question, with turns. */
export function summaryText(r: CallReport, outcomeLabel: string): string {
  const cite = (c: Citation) => (c.turns.length ? ` (turn ${c.turns.join(", ")})` : "");
  return [
    `Practice call ${r.call_number} with Meena: ${outcomeLabel}, ${formatDuration(r.duration_s)}.`,
    `What went well: ${r.strength.text}${cite(r.strength)}`,
    ...r.try_differently.map((m) => `Try differently: ${m.text}${cite(m)}`),
    `To think about: ${r.reflection_question}`,
    "This practice tool has not been shown to improve outcomes.",
  ].join("\n");
}
