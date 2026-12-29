import { beforeEach, describe, expect, it } from "vitest";

import { EMPTY_MEMORY, deleteMemory, getMemory, isEmptyMemory, parseMemory, traitLabel } from "@/lib/memory";
import { MOCK_MEMORY, mockMemoryFetch, resetMockMemory } from "@/lib/mock-memory";
import { OUTCOME_LABELS } from "@/lib/outcomes";
import { sseEventSchema } from "@/lib/contracts/generated/sse-event";

describe("parseMemory", () => {
  it("accepts the mock and fills the pydantic defaults the server may omit", () => {
    expect(parseMemory(MOCK_MEMORY)).toEqual(MOCK_MEMORY);
    expect(
      parseMemory({ calls_count: 1, traits: [], promises: [{ text: "Tuesday", made_at: "2026-12-17T12:00:00Z" }] }),
    ).toEqual({
      ...EMPTY_MEMORY,
      calls_count: 1,
      promises: [{ text: "Tuesday", made_at: "2026-12-17T12:00:00Z", status: "open", due_hint: null }],
    });
  });

  it("rejects what the server model rejects", () => {
    expect(parseMemory({ ...MOCK_MEMORY, extra: 1 })).toBeNull(); // extra="forbid"
    expect(parseMemory({ ...MOCK_MEMORY, traits: ["Felt Pressured"] })).toBeNull(); // trait pattern
    expect(parseMemory({ ...MOCK_MEMORY, calls_count: -1 })).toBeNull();
    expect(parseMemory({ ...MOCK_MEMORY, last_outcome: "PASSED" })).toBeNull();
    expect(parseMemory({ ...MOCK_MEMORY, promises: [{ text: "x".repeat(121), made_at: "2026-12-17T12:00:00Z" }] })).toBeNull();
    expect(parseMemory({ ...MOCK_MEMORY, promises: [{ text: "x", made_at: "yesterday" }] })).toBeNull();
  });
});

describe("mock /api/memory", () => {
  beforeEach(resetMockMemory);

  it("returns the snapshot, and is empty after DELETE", async () => {
    expect(await getMemory(undefined, mockMemoryFetch)).toEqual(MOCK_MEMORY);
    await deleteMemory(undefined, mockMemoryFetch);
    const after = await getMemory(undefined, mockMemoryFetch);
    expect(isEmptyMemory(after)).toBe(true);
  });
});

describe("labels", () => {
  it("has a plain-language label for every outcome in the contract", () => {
    const branch = sseEventSchema.oneOf.find((b) => b.properties.type.const === "call.completed")!;
    const outcomes = (branch.properties.data.properties as { outcome: { enum: readonly string[] } }).outcome.enum;
    expect(Object.keys(OUTCOME_LABELS).sort()).toEqual([...outcomes].sort());
    for (const label of Object.values(OUTCOME_LABELS)) expect(label).not.toMatch(/score|fail|pass|grade/i);
  });

  it("names known traits and spells out unknown ones", () => {
    expect(traitLabel("felt_pressured")).toBe("Felt pressured last time");
    expect(traitLabel("asks_about_cost")).toBe("Asks about cost");
  });
});
