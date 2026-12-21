import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import { FACTS } from "@/lib/contracts/generated/facts";

import { EVENT_LABELS, EventChips, formatDelta } from "./event-chips";
import { FactBadges } from "./fact-badges";
import { STANCE_LABELS, TrustMeter } from "./trust-meter";

const render = (el: React.ReactElement) => renderToStaticMarkup(<TooltipProvider>{el}</TooltipProvider>);

describe("formatDelta", () => {
  it("signs every value", () => {
    expect(formatDelta(4)).toBe("+4");
    expect(formatDelta(-3.4)).toBe("−3");
    expect(formatDelta(0)).toBe("±0");
  });
});

describe("TrustMeter", () => {
  it("shows number, stance label and the not-a-score note", () => {
    const html = render(<TrustMeter trust={{ value: 39, stance: "listening", delta: 9, reasonCodes: [] }} />);
    expect(html).toContain('aria-valuenow="39"');
    expect(html).toContain("39 of 100. Meena is listening");
    expect(html).toContain("(+9)");
    expect(html).toContain("A simulation variable. Not your score.");
    expect(html).toContain("width:39%");
  });

  it("clamps and handles no call yet", () => {
    expect(render(<TrustMeter trust={{ value: 120, stance: "ready", delta: 0, reasonCodes: [] }} />)).toContain('aria-valuenow="100"');
    expect(render(<TrustMeter trust={null} />)).toContain("Starts when the call does");
  });

  it("labels every stance", () => {
    expect(Object.keys(STANCE_LABELS).sort()).toEqual(["closing", "guarded", "listening", "open", "ready"]);
  });
});

describe("EventChips", () => {
  it("shows a descriptive label, the trust change and the evidence", () => {
    const html = render(
      <EventChips turnIdx={1} events={[{ code: "OPEN_Q", evidence: "how are you feeling", delta: 4 }]} />,
    );
    expect(html).toContain("Open question");
    expect(html).toContain("+4");
    expect(html).toContain("Evidence: how are you feeling");
  });

  it("uses no grading words", () => {
    const words = Object.values(EVENT_LABELS).join(" ").toLowerCase();
    for (const banned of ["fail", "wrong", "bad", "good", "score", "correct"]) {
      expect(words).not.toContain(banned);
    }
  });

  it("has an empty state", () => {
    expect(render(<EventChips turnIdx={null} events={[]} />)).toContain("Nothing tagged yet.");
  });
});

describe("FactBadges", () => {
  it("says consistent / conflicts with the fact id and links the source", () => {
    const html = render(
      <FactBadges
        checks={[
          { fact_id: "F01", stance: "consistent" },
          { fact_id: "F02", stance: "contradicts" },
          { fact_id: "F03", stance: "unrelated" },
        ]}
      />,
    );
    expect(html).toMatch(/Consistent with <span[^>]*>F01/);
    expect(html).toMatch(/Conflicts with <span[^>]*>F02/);
    expect(html).not.toContain("F03");
    expect(html).toContain(`href="${FACTS.F01.url.replace(/&/g, "&amp;")}"`);
    expect(html).toContain('rel="noreferrer"');
    expect(html).toContain("Draft, not yet reviewed by a clinician");
  });

  it("shows an unknown fact without a link", () => {
    const html = render(<FactBadges checks={[{ fact_id: "F99", stance: "consistent" }]} />);
    expect(html).toContain("F99");
    expect(html).not.toContain("<a ");
  });
});
