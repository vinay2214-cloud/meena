import { beforeEach, describe, expect, it } from "vitest";

import { EMPTY_MEMORY, deleteMemory, getMemory, historyPoints, isEmptyMemory, parseMemory, traitLabel } from "@/lib/memory";
import { MOCK_MEMORY, mockMemoryFetch, resetMockMemory } from "@/lib/mock-memory";
import { OUTCOME_LABELS } from "@/lib/outcomes";
import { sseEventSchema } from "@/lib/contracts/generated/sse-event";

describe("parseMemory", () => {
  it("accepts contracts/examples/memory.example.json and the empty snapshot", () => {
    expect(parseMemory(MOCK_MEMORY)).toEqual(MOCK_MEMORY);
    expect(parseMemory(EMPTY_MEMORY)).toEqual(EMPTY_MEMORY);
  });

  it("needs every field, as the contract requires", () => {
    const noHistory: Partial<typeof MOCK_MEMORY> = { ...MOCK_MEMORY };
    delete noHistory.trust_history;
    expect(parseMemory(noHistory)).toBeNull();
    expect(parseMemory({ ...MOCK_MEMORY, promises: [{ text: "Tuesday", made_at: "2026-12-17T12:00:00Z" }] })).toBeNull();
  });

  it("rejects what the contract rejects", () => {
    expect(parseMemory({ ...MOCK_MEMORY, extra: 1 })).toBeNull(); // extra="forbid"
    expect(parseMemory({ ...MOCK_MEMORY, traits: ["Felt Pressured"] })).toBeNull(); // trait pattern
    expect(parseMemory({ ...MOCK_MEMORY, calls_count: -1 })).toBeNull();
    expect(parseMemory({ ...MOCK_MEMORY, last_outcome: "PASSED" })).toBeNull();
    const promise = MOCK_MEMORY.promises[0]!;
    expect(parseMemory({ ...MOCK_MEMORY, promises: [{ ...promise, text: "x".repeat(121) }] })).toBeNull();
    expect(parseMemory({ ...MOCK_MEMORY, promises: [{ ...promise, made_at: "yesterday" }] })).toBeNull();
    const call = MOCK_MEMORY.trust_history[0]!;
    expect(parseMemory({ ...MOCK_MEMORY, trust_history: [{ ...call, trust_end: 101 }] })).toBeNull();
    expect(parseMemory({ ...MOCK_MEMORY, trust_history: Array(21).fill(call) })).toBeNull();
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

describe("historyPoints", () => {
  it("runs through each call's start and end, oldest first", () => {
    expect(historyPoints(MOCK_MEMORY.trust_history)).toEqual([30, 7.5, 22, 46]);
    expect(historyPoints([])).toEqual([]);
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
