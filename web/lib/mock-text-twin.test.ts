import { describe, expect, it, vi } from "vitest";

import type { TextChatHandlers } from "@/lib/text-twin";
import { openMockTextChat } from "./mock-text-twin";

const handlers = () => ({ onEvent: vi.fn(), onStatus: vi.fn(), onError: vi.fn(), onInvalid: vi.fn() }) satisfies TextChatHandlers;

describe("mock text chat", () => {
  it("replies per user frame, shows the typed text, and ends with call.completed", () => {
    const pending: (() => void)[] = [];
    const run = () => pending.splice(0).forEach((f) => f());
    const h = handlers();
    const chat = openMockTextChat("txt_x", h, { schedule: (fn) => pending.push(fn), cancel: () => {} });
    run(); // open
    run(); // first stretch
    expect(h.onEvent.mock.calls.map(([e]) => e.type)).toEqual(["call.started", "state.changed"]);
    chat.say("What worries you?");
    run();
    const user = h.onEvent.mock.calls.map(([e]) => e).find((e) => e.type === "turn.user");
    expect(user?.data.text).toBe("What worries you?");
    chat.say("No more scripted replies");
    expect(pending).toHaveLength(0);
    chat.end();
    run();
    expect(h.onEvent.mock.calls.at(-1)![0].type).toBe("call.completed");
  });
});
