// Live call events over Server-Sent Events, with our own reconnect and backoff.
// The browser's built-in EventSource retry gives up for good on a non-200 response and has
// no backoff, so on every error we close it and reconnect on a jittered exponential delay.
import type { ConnectionStatus } from "@/lib/call-session";
import { API_BASE } from "@/lib/config";
import { parseCallEvent, SSE_EVENT_TYPES, type CallEvent } from "@/lib/contracts/events";

export interface CallEventHandlers {
  onEvent: (event: CallEvent) => void;
  /** "open" on (re)connect, "reconnecting" while retrying, "closed" after giving up. */
  onStatus: (status: ConnectionStatus) => void;
  /** Payloads that fail contract validation. They are dropped, never applied. */
  onInvalid?: (raw: string) => void;
}

export interface CallEventSource {
  /** Stops the stream. Emits no further callbacks. */
  close: () => void;
}

export type CallEventSourceFactory = (
  callId: string,
  handlers: CallEventHandlers,
  /** stream_key from the voice token; required by the server for browser calls. */
  key?: string,
) => CallEventSource;

// The server may send the type as the SSE `event:` field or as unnamed messages; accept both.
const EVENT_NAMES: readonly string[] = ["message", ...SSE_EVENT_TYPES];

export const BACKOFF_BASE_MS = 1_000;
export const BACKOFF_MAX_MS = 30_000;
export const MAX_RECONNECT_ATTEMPTS = 8;

/** Delay before reconnect attempt `attempt` (1-based): 1 s, 2 s, 4 s … capped at 30 s, 50-100% jitter. */
export function backoffDelay(attempt: number, random: () => number = Math.random): number {
  const ceiling = Math.min(BACKOFF_MAX_MS, BACKOFF_BASE_MS * 2 ** (attempt - 1));
  return Math.round(ceiling * (0.5 + random() / 2));
}

/** /sse/calls/{CallSid}?key={stream_key}. EventSource can't send headers, so the key is a query param. */
export function callEventsUrl(callId: string, key?: string): string {
  const base = `${API_BASE}/sse/calls/${encodeURIComponent(callId)}`;
  return key ? `${base}?key=${encodeURIComponent(key)}` : base;
}

/** The parts of EventSource we use; the browser's EventSource satisfies it. */
interface EventSourceLike {
  addEventListener(name: string, listener: (ev: Event) => void): void;
  close(): void;
  onopen: ((ev: Event) => unknown) | null;
  onerror: ((ev: Event) => unknown) | null;
}

export interface ConnectOptions {
  EventSourceImpl?: new (url: string, init?: EventSourceInit) => EventSourceLike;
  maxAttempts?: number;
  random?: () => number;
  schedule?: (fn: () => void, ms: number) => unknown;
  cancel?: (handle: unknown) => void;
}

export function connectCallEvents(
  url: string,
  handlers: CallEventHandlers,
  {
    EventSourceImpl = globalThis.EventSource,
    maxAttempts = MAX_RECONNECT_ATTEMPTS,
    random = Math.random,
    schedule = (fn, ms) => setTimeout(fn, ms),
    cancel = (h) => clearTimeout(h as ReturnType<typeof setTimeout>),
  }: ConnectOptions = {},
): CallEventSource {
  let es: EventSourceLike | null = null;
  let timer: unknown = null;
  let attempts = 0;
  let closed = false;

  const onMessage = (ev: Event) => {
    if (closed) return;
    const raw = (ev as MessageEvent<string>).data;
    const event = parseCallEvent(raw);
    if (event) handlers.onEvent(event);
    else handlers.onInvalid?.(raw);
  };

  const open = () => {
    if (closed) return;
    // No cross-origin credentials (issue #17); same-origin cookies are still sent.
    es = new EventSourceImpl(url, { withCredentials: false });
    for (const name of EVENT_NAMES) es.addEventListener(name, onMessage);
    es.onopen = () => {
      if (closed) return;
      attempts = 0;
      handlers.onStatus("open");
    };
    es.onerror = () => {
      if (closed) return;
      es?.close();
      es = null;
      attempts += 1;
      if (attempts > maxAttempts) {
        closed = true;
        handlers.onStatus("closed");
        return;
      }
      handlers.onStatus("reconnecting");
      timer = schedule(open, backoffDelay(attempts, random));
    };
  };

  open();

  return {
    close() {
      closed = true;
      if (timer !== null) cancel(timer);
      es?.close();
      es = null;
    },
  };
}

export const liveCallEventSource: CallEventSourceFactory = (callId, handlers, key) =>
  connectCallEvents(callEventsUrl(callId, key), handlers);
