import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { MOCK_MEMORY } from "@/lib/mock-memory";
import { MemoryDetails } from "./memory-view";

const html = (m = MOCK_MEMORY) => renderToStaticMarkup(<MemoryDetails memory={m} />);

describe("MemoryDetails", () => {
  it("shows calls, the last outcome and stance, summary, promises and traits", () => {
    const out = html();
    expect(out).toMatch(/>2<\/span> calls with Meena/);
    expect(out).toContain("Decided to wait for now");
    expect(out).toContain("Meena is listening");
    expect(out).toContain(MOCK_MEMORY.last_summary!);
    expect(out).toContain("I will come back on Tuesday");
    expect(out).toContain("Wants to talk to her husband first");
  });

  it("labels each promise status in words, not colour alone", () => {
    const out = html({
      ...MOCK_MEMORY,
      promises: (["open", "kept", "broken", "unknown"] as const).map((status, i) => ({
        text: `p${i}`,
        made_at: "2026-12-17T12:00:00Z",
        status,
        due_hint: null,
      })),
    });
    for (const word of ["Open", "Kept", "Broken", "Not sure"]) expect(out).toContain(`>${word}<`);
    expect(out).toContain("made 17 Dec");
  });

  it("says when there are no promises or traits", () => {
    const out = html({ ...MOCK_MEMORY, promises: [], traits: [] });
    expect(out).toContain("No promises yet.");
    expect(out).toContain("Nothing yet.");
  });
});
