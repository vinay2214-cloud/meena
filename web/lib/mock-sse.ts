// Mock mode (NEXT_PUBLIC_MOCK=1): replays contracts/examples/sse-stream.ndjson through the same
// parser and handlers as the live stream, spaced by the gaps between the fixture timestamps.
import { parseCallEvent } from "@/lib/contracts/events";
import { sseStreamFixture } from "@/lib/contracts/generated/sse-stream.fixture";
import type { CallEventHandlers, CallEventSource, CallEventSourceFactory } from "@/lib/sse";

/** call_id used by the fixture; the mock ignores the id it is asked for. */
export const MOCK_CALL_ID: string = JSON.parse(sseStreamFixture[0] ?? "{}").call_id ?? "mock";

export interface MockOptions {
  lines?: readonly string[];
  /** 2 = twice as fast. */
  speed?: number;
  /** Upper bound per gap so a large jump in the fixture does not stall the UI. */
  maxGapMs?: number;
  schedule?: (fn: () => void, ms: number) => unknown;
  cancel?: (handle: unknown) => void;
}

export function replayCallEvents(
  handlers: CallEventHandlers,
  {
    lines = sseStreamFixture,
    speed = 1,
    maxGapMs = 3_000,
    schedule = (fn, ms) => setTimeout(fn, ms),
    cancel = (h) => clearTimeout(h as ReturnType<typeof setTimeout>),
  }: MockOptions = {},
): CallEventSource {
  let closed = false;
  let timer: unknown = null;
  let prevTs: number | null = null;
  let i = 0;

  const next = () => {
    if (closed) return;
    if (i >= lines.length) return; // stream stays open and idle, like a finished live call
    const raw = lines[i++];
    const event = parseCallEvent(raw);
    if (event) handlers.onEvent(event);
    else handlers.onInvalid?.(raw);

    const upcoming = lines[i] ? parseCallEvent(lines[i]) : null;
    const now = event ? Date.parse(event.ts) : prevTs;
    prevTs = now;
    const gap =
      upcoming && now !== null ? Math.max(0, Date.parse(upcoming.ts) - now) : 0;
    timer = schedule(next, Math.min(maxGapMs, gap) / speed);
  };

  timer = schedule(() => {
    if (closed) return;
    handlers.onStatus("open");
    next();
  }, 0);

  return {
    close() {
      closed = true;
      if (timer !== null) cancel(timer);
    },
  };
}

export const mockCallEventSource: CallEventSourceFactory = (_callId, handlers) =>
  replayCallEvents(handlers);
