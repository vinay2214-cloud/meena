// GET /api/calls/{id}/report (docs/05 §1): contracts/report.schema.json, generated into
// lib/contracts/generated/report.ts. Descriptive, never a grade. The server sets every band;
// the UI never computes one.
import { apiFetch } from "@/lib/api";
import { browserIdHeaders } from "@/lib/browser-id";
import { MOCK_MODE } from "@/lib/config";
import { reportSchema, type CallReport } from "@/lib/contracts/generated/report";
import { matchesSchema } from "@/lib/contracts/validate";

export type { CallReport };
export type Citation = NonNullable<CallReport["strength"]>;
export type ReportTurn = CallReport["turns"][number];
export type Dimension = CallReport["dimensions"][number]["id"];
export type Band = CallReport["dimensions"][number]["band"];
export type PromiseStatus = CallReport["promises"][number]["status"];

/** In content/rubric.yaml order, which is also the order the contract requires. */
export const DIMENSIONS: readonly Dimension[] = reportSchema.properties.dimensions.items.properties.id.enum;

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

export const parseReport = (json: unknown): CallReport | null =>
  matchesSchema(reportSchema, json) ? (json as CallReport) : null;

export async function getReport(id: string, signal?: AbortSignal, fetchImpl?: typeof fetch): Promise<CallReport> {
  const impl = fetchImpl ?? (MOCK_MODE ? (await import("@/lib/mock-report")).mockReportFetch : undefined);
  // Another browser's call is the same 404 as an unknown one (docs/05 §1).
  return apiFetch(`/api/calls/${encodeURIComponent(id)}/report`, {
    signal,
    headers: browserIdHeaders(),
    parse: parseReport,
    fetchImpl: impl,
  });
}

/** Trust before turn 1, then after every turn that changed it: the sparkline's points. */
export function trustPoints(r: CallReport): number[] {
  return [r.trust_start, ...r.turns.flatMap((t) => (t.trust === null ? [] : [t.trust]))];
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
    ...(r.strength ? [`What went well: ${r.strength.text}${cite(r.strength)}`] : []),
    ...r.try_differently.map((m) => `Try differently: ${m.text}${cite(m)}`),
    `To think about: ${r.reflection_question}`,
    "This practice tool has not been shown to improve outcomes.",
  ].join("\n");
}
