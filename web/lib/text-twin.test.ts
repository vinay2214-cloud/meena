import { beforeEach, describe, expect, it, vi } from "vitest";

import { readBrowserId } from "@/lib/browser-id";
import { textSessionExample } from "@/lib/contracts/generated/text-session.example";
import { textChatFixture } from "@/lib/contracts/generated/text-chat.fixture";
import { createTextSession, openTextChat, textSocketUrl, userFrame, type TextChatHandlers } from "@/lib/text-twin";
import { textChatSchema } from "@/lib/contracts/generated/text-chat";
import { matchesSchema } from "@/lib/contracts/validate";

const handlers = () => ({ onEvent: vi.fn(), onStatus: vi.fn(), onError: vi.fn(), onInvalid: vi.fn() }) satisfies TextChatHandlers;

function fakeSocket() {
  const sock = {
    readyState: 0,
    sent: [] as string[],
    send: (s: string) => void sock.sent.push(s),
    close: vi.fn(),
    onopen: null as ((ev: Event) => unknown) | null,
    onmessage: null as ((ev: MessageEvent) => unknown) | null,
    onclose: null as ((ev: CloseEvent) => unknown) | null,
    open() {
      sock.readyState = 1;
      sock.onopen?.(new Event("open"));
    },
    receive: (data: string) => sock.onmessage?.({ data } as MessageEvent),
    drop: () => sock.onclose?.({} as CloseEvent),
  };
  return sock;
}

// Server frames of contracts/examples/text-chat.example.ndjson; the last one is call.completed.
const serverLines = textChatFixture.filter((l) => !String(JSON.parse(l).type).startsWith("user."));
const completed = serverLines.at(-1)!;

describe("frames", () => {
  it("builds user.* frames that match the contract, cutting text at 500 characters", () => {
    for (const f of [userFrame.message("hi"), userFrame.pause(), userFrame.end()]) {
      expect(matchesSchema(textChatSchema, f)).toBe(true);
    }
    const long = userFrame.message("x".repeat(600));
    expect(long.type === "user.message" && long.data.text.length).toBe(500);
  });

  it("puts the session id in the ws path only", () => {
    expect(textSocketUrl("txt_ab", "https://api.example")).toBe("wss://api.example/ws/text/txt_ab");
  });
});

describe("createTextSession", () => {
  beforeEach(() => {
    const m = new Map<string, string>();
    vi.stubGlobal("window", {
      localStorage: { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => m.set(k, v), removeItem: (k: string) => m.delete(k) },
    });
  });

  it("POSTs scenario and language, validates the session and stores its browser ID", async () => {
    const fetchImpl = vi.fn<typeof fetch>(async () => new Response(JSON.stringify(textSessionExample), { status: 200 }));
    expect(await createTextSession({ scenario_id: "S1", lang: "en-IN" }, undefined, fetchImpl)).toEqual(textSessionExample);
    const init = fetchImpl.mock.calls[0]![1]!;
    expect([init.method, init.body]).toEqual(["POST", JSON.stringify({ scenario_id: "S1", lang: "en-IN" })]);
    expect(readBrowserId()).toBe(textSessionExample.browser_id);
  });
});

describe("openTextChat", () => {
  it("routes events and error frames, sends user frames, and stays quiet after call.completed", () => {
    const sock = fakeSocket();
    const h = handlers();
    const chat = openTextChat("txt_x", h, () => sock);
    chat.say("too early"); // socket not open yet: dropped, not queued
    sock.open();
    expect(h.onStatus).toHaveBeenCalledWith("open");
    for (const raw of serverLines.slice(0, -1)) sock.receive(raw);
    expect(h.onEvent.mock.calls.map(([e]) => e.type)).toContain("turn.meena.completed");
    expect(h.onError).toHaveBeenCalledWith(expect.objectContaining({ code: "INVALID_REQUEST", fatal: false }));
    chat.say("Hello");
    chat.end();
    expect(sock.sent.map((s) => JSON.parse(s).type)).toEqual(["user.message", "user.end"]);
    sock.receive(completed);
    sock.drop();
    expect(h.onStatus).not.toHaveBeenCalledWith("closed");
    expect(h.onInvalid).not.toHaveBeenCalled();
  });

  it("reports a dropped socket as closed, and drops frames off the contract", () => {
    const sock = fakeSocket();
    const h = handlers();
    openTextChat("txt_x", h, () => sock);
    sock.open();
    sock.receive('{"v":1,"type":"error","data":{"code":"NOPE"}}');
    sock.receive("not json");
    expect(h.onInvalid).toHaveBeenCalledTimes(2);
    sock.drop();
    expect(h.onStatus).toHaveBeenLastCalledWith("closed");
  });
});
