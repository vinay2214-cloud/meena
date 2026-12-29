import { describe, expect, it } from "vitest";

import { getReport, formatDuration, parseReport, summaryText, BANDS, DIMENSIONS } from "@/lib/report";
import { MOCK_REPORT, mockReportFetch } from "@/lib/mock-report";

describe("parseReport", () => {
  it("accepts the mock", () => {
    expect(parseReport(MOCK_REPORT)).toEqual(MOCK_REPORT);
  });

  it("rejects grades, a third moment, unknown codes and bad bands", () => {
    expect(parseReport({ ...MOCK_REPORT, grade: "B" })).toBeNull();
    const m = MOCK_REPORT.try_differently[0]!;
    expect(parseReport({ ...MOCK_REPORT, try_differently: [m, m, m] })).toBeNull();
    expect(parseReport({ ...MOCK_REPORT, outcome: "PASSED" })).toBeNull();
    expect(parseReport({ ...MOCK_REPORT, dimensions: [{ id: "closing_well", band: "excellent", counts: {} }] })).toBeNull();
    const bad = { ...MOCK_REPORT.turns[0]!, events: [{ code: "NICE", delta: 1 }] };
    expect(parseReport({ ...MOCK_REPORT, turns: [bad] })).toBeNull();
    expect(parseReport({ ...MOCK_REPORT, fact_checks: [{ idx: 3, fact_id: "X1", stance: "consistent" }] })).toBeNull();
  });
});

describe("mock report", () => {
  it("cites only turns that exist, and counts match the tagged events per dimension", () => {
    const idx = new Set(MOCK_REPORT.turns.map((t) => t.idx));
    for (const c of [MOCK_REPORT.strength, ...MOCK_REPORT.try_differently]) {
      for (const t of c.turns) expect(idx.has(t)).toBe(true);
    }
    const tagged: Record<string, number> = {};
    for (const t of MOCK_REPORT.turns) for (const e of t.events) tagged[e.code] = (tagged[e.code] ?? 0) + 1;
    for (const d of MOCK_REPORT.dimensions) {
      for (const [code, n] of Object.entries(d.counts)) expect(tagged[code]).toBe(n);
    }
  });

  it("serves the fixture call and 404s any other id", async () => {
    expect((await getReport("demo-0001", undefined, mockReportFetch)).outcome).toBe("DEFERRED");
    await expect(getReport("other", undefined, mockReportFetch)).rejects.toMatchObject({ code: "NOT_FOUND" });
  });
});

describe("copy", () => {
  it("covers all four dimensions and three bands, none of them grades", () => {
    expect(DIMENSIONS).toHaveLength(4);
    for (const b of Object.values(BANDS)) expect(`${b.label} ${b.meaning}`).not.toMatch(/score|fail|pass|grade/i);
  });

  it("formats durations and the copied summary with turn citations and the evidence note", () => {
    expect(formatDuration(95)).toBe("1 min 35 s");
    expect(formatDuration(60)).toBe("1 min");
    expect(formatDuration(42)).toBe("42 s");
    const text = summaryText(MOCK_REPORT, "Decided to wait for now");
    expect(text).toContain("Practice call 1 with Meena: Decided to wait for now, 1 min 35 s.");
    expect(text).toContain("(turn 7, 8)");
    expect(text).toContain("This practice tool has not been shown to improve outcomes.");
  });
});
