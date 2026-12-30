// Text twin transport (docs/05 §1 "Text twin", S8). POST /api/text/session returns
// contracts/text-session.schema.json; WS /ws/text/{session_id} then carries the browser's user.*
// frames (contracts/text-chat.schema.json) one way, and the console's SSE events plus error
// frames the other. The events go through the same parser and reducer as a voice call.
import { apiFetch } from "@/lib/api";
import { browserIdHeaders, rememberBrowserId } from "@/lib/browser-id";
import { API_BASE } from "@/lib/config";
import { parseCallEvent } from "@/lib/contracts/events";
import { textChatSchema, type TextError, type TextChatFrame } from "@/lib/contracts/generated/text-chat";
import { textSessionSchema, type TextSession } from "@/lib/contracts/generated/text-session";
import { matchesSchema } from "@/lib/contracts/validate";
import type { CallEventHandlers, CallEventSource } from "@/lib/sse";

export type { TextSession };
export type TextErrorData = TextError["data"];

export interface TextChatHandlers extends CallEventHandlers {
  /** An error frame. When `fatal`, the server closes the socket next. */
  onError: (error: TextErrorData) => void;
}

export interface TextChat extends CallEventSource {
  /** One trainee turn. Sent while Meena is replying, it interrupts her. */
  say: (text: string) => void;
  pause: () => void;
  end: () => void;
}

/** Contract limit for one user.message. */
export const MAX_MESSAGE = 500;

/** POST /api/text/session. Stores the browser ID it returns, like the voice token. */
export async function createTextSession(
  body: { scenario_id: string; lang: string },
  signal?: AbortSignal,
  fetchImpl?: typeof fetch,
): Promise<TextSession> {
  const session = await apiFetch("/api/text/session", {
    method: "POST",
    body,
    signal,
    headers: browserIdHeaders(),
    parse: (json) => (matchesSchema(textSessionSchema, json) ? (json as TextSession) : null),
    fetchImpl,
  });
  rememberBrowserId(session.browser_id);
  return session;
}

/** Routes one server frame: an SSE event, an error frame, or neither (dropped as invalid). */
export function routeServerFrame(raw: string, handlers: TextChatHandlers): void {
  let json: unknown;
  try {
    json = JSON.parse(raw);
  } catch {
    handlers.onInvalid?.(raw);
    return;
  }
  if ((json as { type?: unknown })?.type === "error") {
    if (matchesSchema(textChatSchema, json)) handlers.onError((json as TextError).data);
    else handlers.onInvalid?.(raw);
    return;
  }
  const event = parseCallEvent(raw);
  if (event) handlers.onEvent(event);
  else handlers.onInvalid?.(raw);
}

/** Builds the three browser frames; long text is cut to the contract's 500 characters. */
export const userFrame = {
  message: (text: string): TextChatFrame => ({ v: 1, type: "user.message", data: { text: [...text].slice(0, MAX_MESSAGE).join("") } }),
  pause: (): TextChatFrame => ({ v: 1, type: "user.pause", data: {} }),
  end: (): TextChatFrame => ({ v: 1, type: "user.end", data: {} }),
};

export const textSocketUrl = (sessionId: string, base = API_BASE) =>
  `${base.replace(/^http/, "ws")}/ws/text/${encodeURIComponent(sessionId)}`;

type SocketLike = Pick<WebSocket, "send" | "close" | "readyState"> & {
  onopen: ((ev: Event) => unknown) | null;
  onmessage: ((ev: MessageEvent) => unknown) | null;
  onclose: ((ev: CloseEvent) => unknown) | null;
};

/**
 * Opens the chat socket. A dropped socket ends the session (docs/05), so there is no reconnect:
 * "closed" is reported unless the call had already completed or close() was called.
 */
export function openTextChat(
  sessionId: string,
  handlers: TextChatHandlers,
  makeSocket: (url: string) => SocketLike = (url) => new WebSocket(url),
): TextChat {
  const ws = makeSocket(textSocketUrl(sessionId));
  let done = false; // close() called, or call.completed received
  const send = (frame: TextChatFrame) => {
    if (!done && ws.readyState === 1) ws.send(JSON.stringify(frame));
  };
  ws.onopen = () => !done && handlers.onStatus("open");
  ws.onmessage = (ev) => {
    if (done || typeof ev.data !== "string") return;
    routeServerFrame(ev.data, {
      ...handlers,
      onEvent: (event) => {
        if (event.type === "call.completed") done = true;
        handlers.onEvent(event);
      },
    });
  };
  ws.onclose = () => {
    if (!done) handlers.onStatus("closed");
    done = true;
  };
  return {
    say: (text) => send(userFrame.message(text)),
    pause: () => send(userFrame.pause()),
    end: () => send(userFrame.end()),
    close: () => {
      done = true;
      ws.close();
    },
  };
}
