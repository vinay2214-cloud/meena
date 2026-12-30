import { beforeEach, describe, expect, it, vi } from "vitest";

import { getVoiceToken } from "@/lib/api";
import {
  BROWSER_ID_KEY,
  browserIdHeaders,
  forgetBrowserId,
  isBrowserId,
  readBrowserId,
  rememberBrowserId,
} from "@/lib/browser-id";
import { voiceTokenExample } from "@/lib/contracts/generated/voice-token.example";
import { EMPTY_MEMORY, deleteMemory, getMemory } from "@/lib/memory";

const ID = voiceTokenExample.browser_id!;
const OTHER = `${"a".repeat(32)}.${"b".repeat(64)}`;

function memoryStorage() {
  const m = new Map<string, string>();
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: vi.fn((k: string, v: string) => void m.set(k, v)),
    removeItem: (k: string) => void m.delete(k),
    clear: () => m.clear(),
    key: () => null,
    length: 0,
  } as unknown as Storage & { setItem: ReturnType<typeof vi.fn> };
}

const respond = (status: number, body?: unknown) =>
  vi.fn<typeof fetch>(async () =>
    new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
const sentId = (f: ReturnType<typeof respond>) => new Headers(f.mock.calls[0]![1]?.headers).get("X-Browser-Id");

let store: ReturnType<typeof memoryStorage>;
beforeEach(() => {
  store = memoryStorage();
  vi.stubGlobal("window", { localStorage: store });
});

describe("browser ID storage", () => {
  it("accepts only the signed format from the contract", () => {
    expect(isBrowserId(ID)).toBe(true);
    expect(isBrowserId("0".repeat(32))).toBe(false);
    expect(isBrowserId(`${ID}x`)).toBe(false);
  });

  it("stores a new or replaced ID, ignores junk, and writes only when it differs", () => {
    rememberBrowserId("not-an-id");
    expect(readBrowserId()).toBeNull();
    rememberBrowserId(ID);
    rememberBrowserId(ID);
    expect(store.setItem).toHaveBeenCalledTimes(1);
    rememberBrowserId(OTHER);
    expect(readBrowserId()).toBe(OTHER);
  });

  it("ignores a tampered stored value instead of sending it", () => {
    store.setItem(BROWSER_ID_KEY, "x.y");
    expect(browserIdHeaders()).toEqual({});
  });

  it("survives blocked storage", () => {
    const blocked = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); }, removeItem: () => { throw new Error("blocked"); } };
    expect(readBrowserId(blocked)).toBeNull();
    expect(() => rememberBrowserId(ID, blocked)).not.toThrow();
    expect(() => forgetBrowserId(blocked)).not.toThrow();
  });
});

describe("voice token request", () => {
  it("sends no header before the server has issued an ID, then stores the one returned", async () => {
    const f = respond(200, voiceTokenExample);
    await getVoiceToken(undefined, f);
    expect(sentId(f)).toBeNull();
    expect(readBrowserId()).toBe(ID);
  });

  it("sends the stored ID as X-Browser-Id, never in the URL, and keeps a replacement", async () => {
    rememberBrowserId(OTHER);
    const f = respond(200, voiceTokenExample);
    await getVoiceToken(undefined, f);
    expect(sentId(f)).toBe(OTHER);
    expect(String(f.mock.calls[0]![0])).not.toContain(OTHER);
    expect(readBrowserId()).toBe(ID);
  });

  it("keeps the stored ID when the server sends none (before S9)", async () => {
    rememberBrowserId(ID);
    const { browser_id: _unused, ...withoutId } = voiceTokenExample;
    void _unused;
    await getVoiceToken(undefined, respond(200, withoutId));
    expect(readBrowserId()).toBe(ID);
  });
});

describe("Forget me", () => {
  it("sends the ID with GET and DELETE /api/memory and removes it only after the 204", async () => {
    rememberBrowserId(ID);
    const get = respond(200, EMPTY_MEMORY);
    await getMemory(undefined, get);
    expect(sentId(get)).toBe(ID);

    await expect(deleteMemory(undefined, respond(500, {}))).rejects.toMatchObject({ code: "INTERNAL" });
    expect(readBrowserId()).toBe(ID);

    const del = respond(204);
    await deleteMemory(undefined, del);
    expect(sentId(del)).toBe(ID);
    expect(readBrowserId()).toBeNull();
  });
});
