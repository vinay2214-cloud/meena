import { describe, expect, it, vi } from "vitest";

import { sseStreamFixture } from "@/lib/contracts/generated/sse-stream.fixture";
import { replayCallEvents } from "@/lib/mock-sse";
import {
  BACKOFF_MAX_MS,
  backoffDelay,
  callEventsUrl,
  connectCallEvents,
  type CallEventHandlers,
} from "@/lib/sse";

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  onopen: ((ev: Event) => unknown) | null = null;
  onerror: ((ev: Event) => unknown) | null = null;
  closed = false;
  listeners = new Map<string, (ev: Event) => void>();
  constructor(
    public url: string,
    public init?: EventSourceInit,
  ) {
    FakeEventSource.instances.push(this);
  }
  addEventListener(name: string, fn: (ev: Event) => void) {
    this.listeners.set(name, fn);
  }
  close() {
    this.closed = true;
  }
  emit(name: string, data: string) {
    this.listeners.get(name)?.({ data } as MessageEvent<string> as Event);
  }
}

function harness(maxAttempts = 3) {
  FakeEventSource.instances = [];
  const timers: { fn: () => void; ms: number }[] = [];
  const handlers = {
    onEvent: vi.fn(),
    onStatus: vi.fn(),
    onInvalid: vi.fn(),
  } satisfies CallEventHandlers;
  const source = connectCallEvents("/sse/calls/c1", handlers, {
    EventSourceImpl: FakeEventSource,
    maxAttempts,
    random: () => 1, // no jitter: delay = ceiling
    schedule: (fn, ms) => timers.push({ fn, ms }),
    cancel: () => {},
  });
  const latest = () => FakeEventSource.instances.at(-1)!;
  return { handlers, source, timers, latest };
}

describe("backoffDelay", () => {
  it("doubles from 1 s and caps at 30 s", () => {
    const max = () => 1;
    expect([1, 2, 3, 4, 5, 6, 7].map((a) => backoffDelay(a, max))).toEqual([
      1000, 2000, 4000, 8000, 16000, 30000, 30000,
    ]);
  });

  it("applies 50-100% jitter", () => {
    expect(backoffDelay(3, () => 0)).toBe(2000);
    expect(backoffDelay(20, () => 0.5)).toBe(BACKOFF_MAX_MS * 0.75);
  });
});

describe("connectCallEvents", () => {
  it("encodes the call id in the URL", () => {
    expect(callEventsUrl("a/b c")).toMatch(/\/sse\/calls\/a%2Fb%20c$/);
  });

  it("adds the stream key as ?key= when given", () => {
    expect(callEventsUrl("CA00", "ab12")).toMatch(/\/sse\/calls\/CA00\?key=ab12$/);
    expect(callEventsUrl("CA00", "a&b")).toMatch(/\?key=a%26b$/);
  });

  it("sends no credentials and delivers valid events from named and unnamed messages", () => {
    const { handlers, latest } = harness();
    expect(latest().init).toEqual({ withCredentials: false });
    latest().onopen?.(new Event("open"));
    expect(handlers.onStatus).toHaveBeenLastCalledWith("open");

    latest().emit("message", sseStreamFixture[0]);
    latest().emit("state.changed", sseStreamFixture[1]);
    expect(handlers.onEvent).toHaveBeenCalledTimes(2);
    expect(handlers.onEvent.mock.calls[1][0]).toMatchObject({ type: "state.changed" });
  });

  it("drops payloads that fail the contract", () => {
    const { handlers, latest } = harness();
    latest().emit("message", '{"v":1,"type":"bogus"}');
    expect(handlers.onEvent).not.toHaveBeenCalled();
    expect(handlers.onInvalid).toHaveBeenCalledWith('{"v":1,"type":"bogus"}');
  });

  it("reconnects with backoff and resets the count after a successful open", () => {
    const { handlers, timers, latest } = harness();
    const first = latest();
    first.onerror?.(new Event("error"));
    expect(first.closed).toBe(true);
    expect(handlers.onStatus).toHaveBeenLastCalledWith("reconnecting");
    expect(timers.map((t) => t.ms)).toEqual([1000]);

    timers.shift()!.fn();
    latest().onerror?.(new Event("error"));
    expect(timers.map((t) => t.ms)).toEqual([2000]);

    timers.shift()!.fn();
    latest().onopen?.(new Event("open"));
    latest().onerror?.(new Event("error"));
    expect(timers.map((t) => t.ms)).toEqual([1000]);
    expect(FakeEventSource.instances).toHaveLength(3);
  });

  it("gives up after maxAttempts and reports closed", () => {
    const { handlers, timers, latest } = harness(2);
    latest().onerror?.(new Event("error"));
    timers.shift()!.fn();
    latest().onerror?.(new Event("error"));
    timers.shift()!.fn();
    latest().onerror?.(new Event("error"));
    expect(handlers.onStatus).toHaveBeenLastCalledWith("closed");
    expect(timers).toHaveLength(0);
  });

  it("stays silent after close()", () => {
    const { handlers, source, timers, latest } = harness();
    const es = latest();
    source.close();
    expect(es.closed).toBe(true);
    es.onerror?.(new Event("error"));
    es.emit("message", sseStreamFixture[0]);
    expect(handlers.onEvent).not.toHaveBeenCalled();
    expect(handlers.onStatus).not.toHaveBeenCalled();
    expect(timers).toHaveLength(0);
  });
});

describe("replayCallEvents (mock mode)", () => {
  function replay(speed = 1) {
    const timers: { fn: () => void; ms: number }[] = [];
    const handlers = { onEvent: vi.fn(), onStatus: vi.fn() };
    const source = replayCallEvents(handlers, {
      speed,
      schedule: (fn, ms) => timers.push({ fn, ms }),
      cancel: () => {},
    });
    const drain = (limit = 100) => {
      for (let i = 0; i < limit && timers.length; i++) timers.shift()!.fn();
    };
    return { handlers, source, timers, drain };
  }

  it("replays every fixture event in order after reporting open", () => {
    const { handlers, drain } = replay();
    drain();
    expect(handlers.onStatus).toHaveBeenCalledWith("open");
    expect(handlers.onEvent.mock.calls.map(([e]) => e.ts)).toEqual(
      sseStreamFixture.map((l) => JSON.parse(l).ts),
    );
  });

  it("spaces events by fixture timestamps divided by speed", () => {
    const { timers } = replay(2);
    timers.shift()!.fn(); // open + first event
    expect(timers[0].ms).toBe(500); // fixture events are 1 s apart
  });

  it("stops on close()", () => {
    const { handlers, source, timers } = replay();
    timers.shift()!.fn();
    source.close();
    timers.shift()?.fn();
    expect(handlers.onEvent).toHaveBeenCalledTimes(1);
  });
});
