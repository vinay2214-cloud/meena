import { describe, expect, it, vi } from "vitest";

import { ApiError, apiFetch, getVoiceToken } from "@/lib/api";

const respond = (status: number, body?: unknown) =>
  vi.fn(async () =>
    new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );

async function caught(p: Promise<unknown>): Promise<ApiError> {
  try {
    await p;
  } catch (err) {
    if (err instanceof ApiError) return err;
    throw err;
  }
  throw new Error("expected an ApiError");
}

describe("getVoiceToken", () => {
  const token = (body: unknown) => getVoiceToken(undefined, respond(200, body));
  const base = {
    token: "t",
    identity: "browser-1",
    expires_at: "2026-12-23T10:10:00Z",
    stream_key: "ab".repeat(32),
  };

  it("keeps the stream_key and rejects a body without it", async () => {
    expect((await token(base)).stream_key).toBe("ab".repeat(32));
    const withoutKey: Partial<typeof base> = { ...base };
    delete withoutKey.stream_key;
    expect((await caught(token(withoutKey))).code).toBe("BAD_RESPONSE");
  });

  it("accepts what the server returns today (Z suffix and a stream_key)", async () => {
    const today = {
      token: "a.b.c",
      identity: "trainee_0123456789abcdef",
      expires_at: "2026-12-23T10:10:00Z",
      stream_key: "0123456789abcdef".repeat(4),
    };
    expect(await token(today)).toEqual(today);
  });

  it("rejects a body that breaks the contract", async () => {
    for (const bad of [{ ...base, token: "" }, { ...base, expires_at: "soon" }, { ...base, extra: 1 }, { token: "t" }]) {
      expect((await caught(token(bad))).code).toBe("BAD_RESPONSE");
    }
  });

  it("rejects a malformed stream_key", async () => {
    expect((await caught(token({ ...base, stream_key: "../x?y" }))).code).toBe("BAD_RESPONSE");
  });

  it("maps BUDGET_EXHAUSTED to the resting state", async () => {
    const err = await caught(getVoiceToken(undefined, respond(503, { error: { code: "BUDGET_EXHAUSTED", message: "x" } })));
    expect([err.code, err.isBusy]).toEqual(["BUDGET_EXHAUSTED", true]);
  });
  it("treats the retired BUDGET_EXCEEDED like any unknown 503: resting, never a dropped line", async () => {
    const err = await caught(getVoiceToken(undefined, respond(503, { error: { code: "BUDGET_EXCEEDED", message: "x" } })));
    expect([err.code, err.isBusy]).toEqual(["KILL_SWITCH", true]);
  });
});

describe("apiFetch", () => {
  it("sends no cross-origin credentials and returns parsed JSON", async () => {
    const fetchImpl = respond(200, { ok: true });
    const value = await apiFetch("/api/x", {
      fetchImpl,
      parse: (j) => (j as { ok: boolean }).ok,
    });
    expect(value).toBe(true);
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8000/api/x",
      expect.objectContaining({ credentials: "same-origin", method: "GET" }),
    );
  });

  it("maps a server error code to a plain message and never exposes server text", async () => {
    const err = await caught(
      apiFetch("/api/voice/token", {
        fetchImpl: respond(503, { error: { code: "KILL_SWITCH", message: "flag kill_switch=1 in db" } }),
      }),
    );
    expect(err.code).toBe("KILL_SWITCH");
    expect(err.isBusy).toBe(true);
    expect(err.message).toBe("The demo is resting. Use the text version for now.");
  });

  it("falls back on HTTP status for unknown bodies", async () => {
    expect((await caught(apiFetch("/a", { fetchImpl: respond(429) }))).code).toBe("RATE_LIMITED");
    expect((await caught(apiFetch("/a", { fetchImpl: respond(404, "nope") }))).code).toBe("NOT_FOUND");
    expect((await caught(apiFetch("/a", { fetchImpl: respond(500, { error: { code: "WHAT" } }) }))).code).toBe("INTERNAL");
  });

  it("reports network failures as NETWORK", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    expect((await caught(apiFetch("/a", { fetchImpl }))).code).toBe("NETWORK");
  });

  it("rejects a 200 body that fails validation", async () => {
    const err = await caught(apiFetch("/a", { fetchImpl: respond(200, { token: 1 }), parse: () => null }));
    expect(err.code).toBe("BAD_RESPONSE");
  });
});
