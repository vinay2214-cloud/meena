import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { MOCK_REPORT } from "@/lib/mock-report";
import { NOT_PROVEN, ReportBody, sparklinePoints } from "./report-body";

const html = (r = MOCK_REPORT) => renderToStaticMarkup(<ReportBody report={r} />);

describe("ReportBody", () => {
  it("shows the evidence note, strength, moments, question and every R5 section", () => {
    const out = html();
    expect(out).toContain(NOT_PROVEN);
    for (const heading of [
      "What went well", "Try differently", "To think about", "How the conversation went", "Moments",
      "Fact checks", "Promises", "Text recap preview", "Transcript",
    ]) expect(out).toContain(`>${heading}</h2>`);
    expect(out).toContain(MOCK_REPORT.reflection_question);
  });

  it("links each citation to its transcript turn", () => {
    const out = html();
    for (const t of [1, 5, 7, 8]) {
      expect(out).toContain(`href="#turn-${t}"`);
      expect(out).toContain(`id="turn-${t}"`);
    }
  });

  it("names bands in words, never as a number or grade", () => {
    const out = html();
    expect(out).toContain("Emerging");
    expect(out).toContain("Not yet");
    expect(out).not.toMatch(/\bscore:|\/100|\bfail|\bpass\b|grade/i);
  });

  it("marks the interrupted turn and gives the trust line a text equivalent", () => {
    const out = html();
    expect(out).toContain("✂ you cut in");
    // Starts at trust_start (30), not the first turn's trust (39); 43.5 rounds to 44.
    expect(out).toMatch(/Trust went from .*>30<.* to .*>44</);
  });

  it("scales the sparkline to the data, so small changes are visible", () => {
    const ys = sparklinePoints([39, 49, 39]).split(" ").map((p) => Number(p.split(",")[1]));
    expect(ys[0]! - ys[1]!).toBeGreaterThan(15);
  });

  it("says so when no strength was tagged, instead of inventing one", () => {
    const out = html({ ...MOCK_REPORT, strength: null });
    expect(out).toContain("No helpful moment was tagged in this call.");
  });
});
