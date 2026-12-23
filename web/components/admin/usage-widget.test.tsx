import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { sseEventSchema } from "@/lib/contracts/generated/sse-event";

import { UsageWidget, usageSummary, type UsagePayload } from "./usage-widget";

const usage = (extra: Partial<UsagePayload> = {}): UsagePayload => ({
  spent_usd: 4.2,
  cap_usd: 20,
  period: "month",
  status: "ok",
  ...extra,
});
const render = (u: UsagePayload) => renderToStaticMarkup(<UsageWidget usage={u} />);

describe("usageSummary", () => {
  it('reads "$X of $Y this month"', () => {
    expect(usageSummary(usage())).toBe("$4.20 of $20.00 this month");
    expect(usageSummary(usage({ spent_usd: 0, cap_usd: 3 }))).toBe("$0.00 of $3.00 this month");
  });
});

describe("UsageWidget", () => {
  it("has a label for every status in the schema", () => {
    const branch = sseEventSchema.oneOf.find((b) => b.properties.type.const === "usage.update");
    const statuses = (branch?.properties.data.properties as { status: { enum: readonly string[] } }).status.enum;
    for (const status of statuses) {
      expect(render(usage({ status: status as UsagePayload["status"] }))).toContain("Status: ");
    }
  });

  it("shows the status the server sent, even when the numbers suggest another", () => {
    // 19 of 20 is 95%, but the server says ok: the UI must not decide otherwise.
    const html = render(usage({ spent_usd: 19, status: "ok" }));
    expect(html).toContain(">OK<");
    expect(html).not.toContain("Warning");
    expect(render(usage({ spent_usd: 1, status: "warning" }))).toContain(">Warning<");
    expect(render(usage({ spent_usd: 20, status: "exhausted" }))).toContain(">Exhausted<");
  });

  it("exposes the summary and status to screen readers", () => {
    const html = render(usage({ status: "warning", spent_usd: 16.5 }));
    expect(html).toContain('aria-valuetext="$16.50 of $20.00 this month. Status: Warning"');
    expect(html).toContain('aria-valuenow="16.5"');
  });

  it("caps the bar at the cap and survives a zero cap", () => {
    expect(render(usage({ spent_usd: 25, status: "exhausted" }))).toContain("width:100%");
    expect(render(usage({ spent_usd: 25 }))).toContain('aria-valuenow="20"');
    expect(render(usage({ spent_usd: 0, cap_usd: 0 }))).toContain("width:0%");
  });
});
