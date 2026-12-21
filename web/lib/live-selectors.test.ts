import { describe, expect, it } from "vitest";

import { callSessionReducer, initialCallSession, type MeenaTurn, type UserTurn } from "@/lib/call-session";
import { parseCallEvent } from "@/lib/contracts/events";
import { sseStreamFixture } from "@/lib/contracts/generated/sse-stream.fixture";
import { callFactChecks, latencyStats, latestTagged } from "@/lib/live-selectors";

const user = (idx: number, extra: Partial<UserTurn> = {}): UserTurn => ({
  role: "user",
  idx,
  text: "x",
  lang: "en-IN",
  tags: [],
  factChecks: [],
  ...extra,
});
const meena = (idx: number, latencyMs: number | null): MeenaTurn => ({
  role: "meena",
  idx,
  text: "y",
  status: "complete",
  latencyMs,
  fillerUsed: false,
});
const tag = (code: "OPEN_Q" | "REFLECT") => ({ code, evidence: "e", delta: 1 });

describe("latestTagged", () => {
  it("returns the newest user turn that has tags", () => {
    const turns = [user(1, { tags: [tag("OPEN_Q")] }), meena(2, 800), user(3, { tags: [tag("REFLECT")] }), user(5)];
    expect(latestTagged(turns)?.idx).toBe(3);
    expect(latestTagged([meena(2, 1)])).toBeNull();
  });
});

describe("callFactChecks", () => {
  it("keeps one check per fact with the latest stance last", () => {
    const turns = [
      user(1, { factChecks: [{ fact_id: "F01", stance: "contradicts" }, { fact_id: "F02", stance: "consistent" }] }),
      user(3, { factChecks: [{ fact_id: "F01", stance: "consistent" }] }),
    ];
    expect(callFactChecks(turns)).toEqual([
      { fact_id: "F02", stance: "consistent" },
      { fact_id: "F01", stance: "consistent" },
    ]);
  });
});

describe("latencyStats", () => {
  it("gives the median and the last value, ignoring turns without latency", () => {
    expect(latencyStats([meena(2, 900), meena(4, null), meena(6, 700), meena(8, 1200)])).toEqual({ p50: 900, last: 1200 });
    expect(latencyStats([meena(2, 800), meena(4, 1000)])).toEqual({ p50: 900, last: 1000 });
    expect(latencyStats([user(1)])).toBeNull();
  });
});

describe("on the fixture replay", () => {
  it("shows the tagged events and Meena's latency", () => {
    let s = callSessionReducer(initialCallSession, { type: "connect", callId: null });
    for (const line of sseStreamFixture) {
      const event = parseCallEvent(line);
      if (event) s = callSessionReducer(s, { type: "event", event });
    }
    expect(latestTagged(s.turns)?.tags.map((t) => t.code)).toEqual(["OPEN_Q", "ASK_PERMISSION"]);
    expect(latencyStats(s.turns)).toEqual({ p50: 820, last: 820 });
    expect(callFactChecks(s.turns)).toEqual([]);
  });
});
