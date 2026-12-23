import { describe, expect, it } from "vitest";

import {
  callSessionReducer,
  initialCallSession,
  type CallAction,
  type CallSessionState,
  type MeenaTurn,
  type UserTurn,
} from "@/lib/call-session";
import { parseCallEvent, type CallEvent } from "@/lib/contracts/events";
import { sseStreamFixture } from "@/lib/contracts/generated/sse-stream.fixture";

const fixtureEvents: CallEvent[] = sseStreamFixture.map((line) => {
  const e = parseCallEvent(line);
  if (!e) throw new Error(`fixture line does not parse: ${line}`);
  return e;
});

let clock = 0;
function ev<E extends CallEvent>(type: E["type"], data: E["data"], ts?: string): CallEvent {
  clock += 1;
  return {
    v: 1,
    call_id: "c1",
    ts: ts ?? new Date(Date.UTC(2026, 11, 17, 12, 0, clock)).toISOString(),
    type,
    data,
  } as CallEvent;
}

function run(actions: CallAction[], from: CallSessionState = initialCallSession) {
  return actions.reduce(callSessionReducer, from);
}
const events = (list: CallEvent[]): CallAction[] => list.map((event) => ({ type: "event", event }));
const connected = () => run([{ type: "connect", callId: "c1" }]);
const meena = (s: CallSessionState, idx: number) =>
  s.turns.find((t): t is MeenaTurn => t.role === "meena" && t.idx === idx);
const user = (s: CallSessionState, idx: number) =>
  s.turns.find((t): t is UserTurn => t.role === "user" && t.idx === idx);

describe("callSessionReducer: fixture replay", () => {
  const s = run([{ type: "connect", callId: null }, ...events(fixtureEvents)]);

  it("ends with the outcome and report link", () => {
    expect(s.status).toBe("ended");
    expect(s.callId).toBe("demo-0001");
    expect(s.result).toEqual({ outcome: "DEFERRED", durationS: 95, reportUrl: "/report/demo-0001" });
    expect(s.reportUrl).toBe("/report/demo-0001");
  });

  it("records call metadata", () => {
    expect(s).toMatchObject({ scenarioId: "S1", lang: "en-IN", callNumber: 1, memorySummary: null });
  });

  it("builds the transcript in idx order with tags and latency", () => {
    expect(s.turns.map((t) => [t.role, t.idx])).toEqual([
      ["user", 1],
      ["meena", 2],
    ]);
    expect(user(s, 1)?.tags.map((t) => t.code)).toEqual(["OPEN_Q", "ASK_PERMISSION"]);
    expect(meena(s, 2)).toMatchObject({
      text: "He had fever last time. I did not sleep.",
      status: "complete",
      latencyMs: 820,
    });
  });

  it("tracks trust and stance", () => {
    expect(s.trust).toEqual({
      value: 39,
      stance: "listening",
      delta: 9,
      reasonCodes: ["OPEN_Q", "ASK_PERMISSION"],
    });
  });
});

describe("callSessionReducer: lifecycle", () => {
  it("ignores events while idle", () => {
    const s = run(events([ev("state.changed", { state: "listening" })]));
    expect(s).toBe(initialCallSession);
  });

  it("goes idle → connecting → server states", () => {
    let s = connected();
    expect(s.status).toBe("connecting");
    s = run(events([ev("state.changed", { state: "disclosure" })]), s);
    expect(s.status).toBe("disclosure");
    s = run(events([ev("state.changed", { state: "listening" })]), s);
    expect(s.status).toBe("listening");
  });

  it("ignores events for another call", () => {
    const other = { ...ev("state.changed", { state: "listening" }), call_id: "c2" } as CallEvent;
    expect(run(events([other]), connected()).status).toBe("connecting");
  });

  it("keeps the call state when the stream reconnects", () => {
    const s = run(
      [
        ...events([ev("state.changed", { state: "speaking" })]),
        { type: "connection", status: "reconnecting" },
      ],
      connected(),
    );
    expect(s.status).toBe("speaking");
    expect(s.connection).toBe("reconnecting");
  });

  it("does not leave a terminal state on later state changes", () => {
    const s = run(
      events([
        ev("call.completed", { outcome: "TIMEOUT", duration_s: 240, report_url: "/report/c1" }),
        ev("state.changed", { state: "listening" }),
      ]),
      connected(),
    );
    expect(s.status).toBe("ended");
  });

  it("shows busy with a plain message", () => {
    const s = run([{ type: "busy", message: "The demo is resting." }], connected());
    expect(s).toMatchObject({ status: "busy", message: "The demo is resting." });
  });

  it("fails into error but never overwrites ended", () => {
    expect(run([{ type: "fail", message: "dropped" }], connected()).status).toBe("error");
    const ended = run(events([ev("state.changed", { state: "ended" })]), connected());
    expect(run([{ type: "fail", message: "dropped" }], ended).status).toBe("ended");
  });

  it("hangs up into ended, but not from idle or a terminal state", () => {
    const live = run(events([ev("state.changed", { state: "speaking" })]), connected());
    expect(run([{ type: "hangup" }], live).status).toBe("ended");
    expect(run([{ type: "hangup" }])).toBe(initialCallSession);
    const busy = run([{ type: "busy", message: "resting" }], connected());
    expect(run([{ type: "hangup" }], busy).status).toBe("busy");
  });

  it("moves connecting to in-call when the voice call is answered, and only then", () => {
    expect(run([{ type: "accepted" }], connected()).status).toBe("in-call");
    const live = run(events([ev("state.changed", { state: "listening" })]), connected());
    expect(run([{ type: "accepted" }], live).status).toBe("listening");
    const inCall = run([{ type: "accepted" }], connected());
    expect(run(events([ev("state.changed", { state: "disclosure" })]), inCall).status).toBe("disclosure");
  });

  it("follows a stream only while a call is under way, and then ignores other calls", () => {
    const inCall = run([{ type: "accepted" }], run([{ type: "connect", callId: null }]));
    const following = run([{ type: "stream", callId: "c1" }], inCall);
    expect(following.callId).toBe("c1");
    const other = { ...ev("state.changed", { state: "listening" }), call_id: "c2" } as CallEvent;
    expect(run(events([other]), following).status).toBe("in-call");
    expect(run(events([ev("state.changed", { state: "listening" })]), following).status).toBe("listening");
    expect(run([{ type: "stream", callId: "c1" }]).callId).toBeNull();
  });

  it("resets to idle", () => {
    expect(run([{ type: "reset" }], connected())).toBe(initialCallSession);
  });
});

describe("callSessionReducer: ordering and duplicates", () => {
  it("drops a state change older than the last one applied", () => {
    const s = run(
      events([
        ev("state.changed", { state: "speaking" }, "2026-12-17T12:00:10Z"),
        ev("state.changed", { state: "thinking" }, "2026-12-17T12:00:05Z"),
      ]),
      connected(),
    );
    expect(s.status).toBe("speaking");
  });

  it("drops a trust change older than the last one applied", () => {
    const s = run(
      events([
        ev("trust.changed", { trust: 50, stance: "listening", delta: 5, reason_codes: [] }, "2026-12-17T12:00:10Z"),
        ev("trust.changed", { trust: 20, stance: "guarded", delta: -5, reason_codes: [] }, "2026-12-17T12:00:05Z"),
      ]),
      connected(),
    );
    expect(s.trust?.value).toBe(50);
  });

  it("clamps trust to 0-100", () => {
    const s = run(
      events([ev("trust.changed", { trust: 140, stance: "ready", delta: 3, reason_codes: [] })]),
      connected(),
    );
    expect(s.trust?.value).toBe(100);
  });

  it("ignores a duplicate delivery", () => {
    const delta = ev("turn.meena.delta", { idx: 2, text_delta: "Hmm. " });
    const s = run(events([delta, delta]), connected());
    expect(meena(s, 2)?.text).toBe("Hmm. ");
  });

  it("keeps two identical deltas with different timestamps", () => {
    const s = run(
      events([
        ev("turn.meena.delta", { idx: 2, text_delta: "no. " }),
        ev("turn.meena.delta", { idx: 2, text_delta: "no. " }),
      ]),
      connected(),
    );
    expect(meena(s, 2)?.text).toBe("no. no. ");
  });

  it("sorts turns by idx even when they arrive out of order", () => {
    const s = run(
      events([
        ev("turn.user", { idx: 3, text: "third", lang: "en-IN" }),
        ev("turn.user", { idx: 1, text: "first", lang: "en-IN" }),
        ev("turn.meena.delta", { idx: 2, text_delta: "second" }),
      ]),
      connected(),
    );
    expect(s.turns.map((t) => t.idx)).toEqual([1, 2, 3]);
  });

  it("uses the completed text when it arrives before any delta, and ignores late deltas", () => {
    const s = run(
      events([
        ev("turn.meena.completed", { idx: 2, text: "Full text.", latency_ms: 900, interrupted: false, filler_used: true }),
        ev("turn.meena.delta", { idx: 2, text_delta: "Full " }),
      ]),
      connected(),
    );
    expect(meena(s, 2)).toMatchObject({ text: "Full text.", status: "complete", latencyMs: 900, fillerUsed: true });
  });

  it("keeps tags that arrive before the transcript line", () => {
    const s = run(
      events([
        ev("turn.tags", { idx: 1, events: [{ code: "REFLECT", evidence: "sounds hard", delta: 3 }], fact_checks: [{ fact_id: "F01", stance: "consistent" }], promises: [] }),
        ev("turn.user", { idx: 1, text: "That sounds hard.", lang: "en-IN" }),
      ]),
      connected(),
    );
    expect(user(s, 1)).toMatchObject({
      text: "That sounds hard.",
      tags: [{ code: "REFLECT" }],
      factChecks: [{ fact_id: "F01", stance: "consistent" }],
    });
  });

  it("collects promises across turns", () => {
    const tags = (idx: number, text: string) =>
      ev("turn.tags", { idx, events: [], fact_checks: [], promises: [{ text }] });
    const s = run(events([tags(1, "I will call back"), tags(3, "Ask my husband")]), connected());
    expect(s.promises.map((p) => p.text)).toEqual(["I will call back", "Ask my husband"]);
  });
});

describe("callSessionReducer: interruptions", () => {
  it("truncates Meena's bubble and shows the cut state", () => {
    const s = run(
      events([
        ev("state.changed", { state: "speaking" }),
        ev("turn.meena.delta", { idx: 2, text_delta: "He had fever last time he " }),
        ev("turn.interrupted", { idx: 2, truncated_text: "He had fever last time he", duration_until_interrupt_ms: 1240 }),
      ]),
      connected(),
    );
    expect(s.status).toBe("interrupted");
    expect(meena(s, 2)).toMatchObject({ text: "He had fever last time he", status: "interrupted" });
  });

  it("keeps the truncated text when completed arrives afterwards", () => {
    const s = run(
      events([
        ev("turn.interrupted", { idx: 2, truncated_text: "He had", duration_until_interrupt_ms: 500 }),
        ev("turn.meena.completed", { idx: 2, text: "He had fever last time.", latency_ms: 800, interrupted: true, filler_used: false }),
        ev("turn.meena.delta", { idx: 2, text_delta: " fever" }),
      ]),
      connected(),
    );
    expect(meena(s, 2)).toMatchObject({ text: "He had", status: "interrupted", latencyMs: 800 });
  });

  it("returns to listening on the next state change", () => {
    const s = run(
      events([
        ev("turn.interrupted", { idx: 2, truncated_text: "He", duration_until_interrupt_ms: 100 }),
        ev("state.changed", { state: "listening" }),
      ]),
      connected(),
    );
    expect(s.status).toBe("listening");
  });
});
