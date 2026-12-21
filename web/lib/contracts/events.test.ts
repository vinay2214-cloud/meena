import { describe, expect, it } from "vitest";

import { parseCallEvent } from "@/lib/contracts/events";
import { sseStreamFixture } from "@/lib/contracts/generated/sse-stream.fixture";

const envelope = (type: string, data: unknown, extra: Record<string, unknown> = {}) =>
  JSON.stringify({ v: 1, call_id: "c1", ts: "2026-12-17T12:00:00Z", type, data, ...extra });

describe("parseCallEvent", () => {
  it("accepts every line of contracts/examples/sse-stream.ndjson", () => {
    expect(sseStreamFixture.length).toBeGreaterThan(0);
    for (const line of sseStreamFixture) {
      expect(parseCallEvent(line), line).not.toBeNull();
    }
  });

  it("rejects malformed JSON and non-objects", () => {
    expect(parseCallEvent("{not json")).toBeNull();
    expect(parseCallEvent("[]")).toBeNull();
    expect(parseCallEvent("null")).toBeNull();
  });

  it("rejects a wrong envelope", () => {
    expect(parseCallEvent(envelope("turn.user", { idx: 1, text: "hi", lang: "en-IN" }, { v: 2 }))).toBeNull();
    expect(parseCallEvent(envelope("turn.user", { idx: 1, text: "hi", lang: "en-IN" }, { ts: "yesterday" }))).toBeNull();
    expect(parseCallEvent(envelope("turn.unknown", {}))).toBeNull();
    expect(parseCallEvent(envelope("toString", {}))).toBeNull();
  });

  it("rejects data that does not match its type", () => {
    expect(parseCallEvent(envelope("turn.user", { idx: "1", text: "hi", lang: "en" }))).toBeNull();
    expect(parseCallEvent(envelope("state.changed", { state: "dancing" }))).toBeNull();
    expect(
      parseCallEvent(
        envelope("turn.tags", {
          idx: 1,
          events: [{ code: "NOT_A_CODE", evidence: "x", delta: 1 }],
          fact_checks: [],
          promises: [],
        }),
      ),
    ).toBeNull();
  });

  it("only accepts same-origin report links", () => {
    const completed = (report_url: string) =>
      envelope("call.completed", { outcome: "DEFERRED", duration_s: 10, report_url });
    expect(parseCallEvent(completed("/report/demo-0001"))).not.toBeNull();
    expect(parseCallEvent(completed("https://evil.example/report"))).toBeNull();
    expect(parseCallEvent(completed("//evil.example/report"))).toBeNull();
    expect(parseCallEvent(completed("javascript:alert(1)"))).toBeNull();
  });
});
