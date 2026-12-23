import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { EVENT_LABELS } from "@/components/live/event-chips";
import {
  parseCallEvent,
  REASON_CODES,
  SSE_EVENT_TYPES,
  type EventCode,
  type ReasonCode,
} from "@/lib/contracts/events";
import { sseEventSchema } from "@/lib/contracts/generated/sse-event";
import { matchesSchema } from "@/lib/contracts/validate";

// The contract as it is on disk right now, independent of the generated copy.
type Branch = { properties: { type: { const: string }; data: { properties: Record<string, never> } } };
const onDisk = JSON.parse(
  readFileSync(fileURLToPath(new URL("../../../contracts/sse-event.schema.json", import.meta.url)), "utf8"),
) as { properties: { type: { enum: string[] } }; oneOf: Branch[] };
const branch = (t: string) => onDisk.oneOf.find((b) => b.properties.type.const === t)!;
const enumAt = (t: string, path: string[]) =>
  path.reduce<unknown>((o, k) => (o as Record<string, unknown>)[k], branch(t).properties.data) as string[];

// Compile-time: tagged-event codes and trust reason codes are the same set (tsc fails otherwise).
type Same<A, B> = [A] extends [B] ? ([B] extends [A] ? true : false) : false;
const codesAgree: Same<EventCode, ReasonCode> = true;

describe("generated SSE contract", () => {
  it("matches the schema file byte for byte (pnpm check:contracts also guards this)", () => {
    expect(sseEventSchema).toEqual(onDisk);
  });

  it("has one event type per oneOf branch, matching the envelope enum", () => {
    const branches = onDisk.oneOf.map((b) => b.properties.type.const);
    expect(SSE_EVENT_TYPES).toEqual(branches);
    expect([...SSE_EVENT_TYPES].sort()).toEqual([...onDisk.properties.type.enum].sort());
  });

  it("lists exactly the schema's trust reason codes", () => {
    const schemaCodes = enumAt("trust.changed", ["properties", "reason_codes", "items", "enum"]);
    expect(REASON_CODES).toEqual(schemaCodes);
    expect(REASON_CODES).toEqual(
      enumAt("turn.tags", ["properties", "events", "items", "properties", "code", "enum"]),
    );
    expect(codesAgree).toBe(true);
  });

  it("has an event-chip label for every reason code", () => {
    expect(Object.keys(EVENT_LABELS).sort()).toEqual([...REASON_CODES].sort());
  });
});

const env = (type: string, data: unknown) =>
  JSON.stringify({ v: 1, call_id: "CA" + "0".repeat(32), ts: "2026-12-23T10:00:00Z", type, data });

describe("parseCallEvent against the generated schema", () => {
  it("accepts codes added by code, such as FACT_CONTRADICTION and MEMORY_*", () => {
    const trust = env("trust.changed", {
      trust: 28,
      stance: "guarded",
      delta: -6,
      reason_codes: ["FACT_CONTRADICTION", "MEMORY_FELT_PRESSURED"],
    });
    expect(parseCallEvent(trust)?.type).toBe("trust.changed");
  });

  it("uses the monthly usage.update shape with a server status", () => {
    const ok = { spent_usd: 4.2, cap_usd: 20, period: "month", status: "warning" };
    expect(parseCallEvent(env("usage.update", ok))).not.toBeNull();
    expect(parseCallEvent(env("usage.update", { ...ok, status: "fine" }))).toBeNull();
    expect(parseCallEvent(env("usage.update", { spent_usd: 1, daily_cap_usd: 3 }))).toBeNull();
  });

  it("rejects extra envelope or data fields", () => {
    const extra = JSON.parse(env("feedback.ready", { report_url: "/report/x" }));
    expect(parseCallEvent(JSON.stringify({ ...extra, surprise: 1 }))).toBeNull();
    expect(parseCallEvent(env("feedback.ready", { report_url: "/report/x", more: 1 }))).toBeNull();
  });
});

describe("matchesSchema", () => {
  it("throws on a keyword it does not implement", () => {
    expect(() => matchesSchema({ type: "string", contentEncoding: "base64" }, "x")).toThrow(/contentEncoding/);
  });

  it("counts characters, not UTF-16 units, for maxLength", () => {
    expect(matchesSchema({ type: "string", maxLength: 2 }, "😀😀")).toBe(true);
  });
});
