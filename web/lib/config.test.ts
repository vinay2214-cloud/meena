import { describe, expect, it, vi } from "vitest";

import { apiFetch } from "@/lib/api";
import { DEFAULT_API_BASE, resolveApiBase } from "@/lib/config";
import { connectCallEvents } from "@/lib/sse";

describe("resolveApiBase", () => {
  it("defaults to the local server", () => {
    expect(DEFAULT_API_BASE).toBe("http://localhost:8000");
    expect(resolveApiBase(undefined)).toBe("http://localhost:8000");
    expect(resolveApiBase("  ")).toBe("http://localhost:8000");
  });

  it("uses NEXT_PUBLIC_API_BASE without a trailing slash", () => {
    expect(resolveApiBase("https://api.example.org/")).toBe("https://api.example.org");
    expect(resolveApiBase("https://api.example.org//")).toBe("https://api.example.org");
  });
});

describe("cross-origin requests (issue #17)", () => {
  it("a GET carries no credentials and no headers that would need a CORS preflight", async () => {
    const fetchImpl = vi.fn(async () => new Response("{}", { status: 200 }));
    await apiFetch("/api/voice/token", { fetchImpl, parse: () => ({}) });
    const [, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(init.credentials).not.toBe("include");
    expect(init.method).toBe("GET");
    // Accept is CORS-safelisted; Content-Type: application/json is not.
    expect(Object.keys(init.headers as Record<string, string>)).toEqual(["Accept"]);
  });

  it("the event stream does not ask for credentials", () => {
    const inits: (EventSourceInit | undefined)[] = [];
    class Fake {
      onopen = null;
      onerror = null;
      constructor(_url: string, init?: EventSourceInit) {
        inits.push(init);
      }
      addEventListener() {}
      close() {}
    }
    connectCallEvents("/sse/calls/c1", { onEvent: () => {}, onStatus: () => {} }, { EventSourceImpl: Fake }).close();
    expect(inits[0]?.withCredentials).toBe(false);
  });
});
