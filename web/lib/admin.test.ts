import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api";
import { ADMIN_POLL_MS, getAdminStatus, startAdminPoller } from "@/lib/admin";
import { MOCK_ADMIN_TOKEN, MOCK_USAGE, mockAdminFetch } from "@/lib/mock-admin";

const usage = { spent_usd: 8.1, cap_usd: 10, period: "month", status: "warning" } as const;

const respond = (status: number, body: unknown) =>
  vi.fn<typeof fetch>(async () =>
    new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }),
  );

/** A manual clock: run() fires the one pending timer and lets the poll settle. */
function fakeTimers() {
  const pending: { fn: () => void; ms: number }[] = [];
  return {
    pending,
    schedule: (fn: () => void, ms: number) => {
      const t = { fn, ms };
      pending.push(t);
      return t;
    },
    cancel: (h: unknown) => {
      const i = pending.indexOf(h as (typeof pending)[number]);
      if (i >= 0) pending.splice(i, 1);
    },
    async run() {
      pending.shift()?.fn();
      await flush();
    },
  };
}
const flush = () => new Promise((r) => setTimeout(r, 0));

describe("getAdminStatus", () => {
  it("sends the token only as a Bearer header, never in the URL", async () => {
    const fetchImpl = respond(200, usage);
    expect(await getAdminStatus("s3cret", { fetchImpl })).toEqual(usage);
    const [url, init] = fetchImpl.mock.calls[0]!;
    expect(String(url)).toMatch(/\/api\/admin\/status$/);
    expect(String(url)).not.toContain("s3cret");
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer s3cret");
    expect(init?.method).toBe("GET");
  });

  it("treats a 404 as NOT_FOUND and a body off the usage.update schema as BAD_RESPONSE", async () => {
    await expect(getAdminStatus("x", { fetchImpl: respond(404, {}) })).rejects.toMatchObject({ code: "NOT_FOUND" });
    const bad = respond(200, { spent_usd: 1, daily_cap_usd: 10 });
    await expect(getAdminStatus("x", { fetchImpl: bad })).rejects.toMatchObject({ code: "BAD_RESPONSE" });
  });
});

describe("mockAdminFetch", () => {
  it("answers like the documented server: data for the right token, the plain 404 otherwise", async () => {
    expect(await getAdminStatus(MOCK_ADMIN_TOKEN, { fetchImpl: mockAdminFetch })).toEqual(MOCK_USAGE);
    await expect(getAdminStatus("wrong", { fetchImpl: mockAdminFetch })).rejects.toMatchObject({
      code: "NOT_FOUND",
    });
  });
});

describe("startAdminPoller", () => {
  it("fetches at once, then every 30 s after each response", async () => {
    const t = fakeTimers();
    const fetchStatus = vi.fn(async () => usage);
    const onData = vi.fn();
    startAdminPoller({ token: "t", onData, onNotFound: vi.fn(), onError: vi.fn(), fetchStatus, ...t });
    await flush();
    expect(fetchStatus).toHaveBeenCalledTimes(1);
    expect(onData).toHaveBeenCalledWith(usage, expect.any(Date));
    expect(t.pending.map((p) => p.ms)).toEqual([ADMIN_POLL_MS]);
    await t.run();
    expect(fetchStatus).toHaveBeenCalledTimes(2);
    expect(t.pending).toHaveLength(1);
  });

  it("stops for good on NOT_FOUND (wrong or revoked token)", async () => {
    const t = fakeTimers();
    const onNotFound = vi.fn();
    const fetchStatus = vi.fn(async () => {
      throw new ApiError("NOT_FOUND", 404);
    });
    startAdminPoller({ token: "t", onData: vi.fn(), onNotFound, onError: vi.fn(), fetchStatus, ...t });
    await flush();
    expect(onNotFound).toHaveBeenCalledTimes(1);
    expect(t.pending).toHaveLength(0);
  });

  it("keeps polling after other errors", async () => {
    const t = fakeTimers();
    const onError = vi.fn();
    const fetchStatus = vi.fn(async () => {
      throw new ApiError("NETWORK", null);
    });
    startAdminPoller({ token: "t", onData: vi.fn(), onNotFound: vi.fn(), onError, fetchStatus, ...t });
    await flush();
    expect(onError).toHaveBeenCalledTimes(1);
    expect(t.pending).toHaveLength(1);
  });

  it("stop() cancels the timer, aborts the request in flight and drops its result", async () => {
    const t = fakeTimers();
    let signal: AbortSignal | undefined;
    let resolve: (u: typeof usage) => void = () => {};
    const fetchStatus = vi.fn((_: string, opts?: { signal?: AbortSignal }) => {
      signal = opts?.signal;
      return new Promise<typeof usage>((r) => (resolve = r));
    });
    const onData = vi.fn();
    const poller = startAdminPoller({ token: "t", onData, onNotFound: vi.fn(), onError: vi.fn(), fetchStatus, ...t });
    poller.stop();
    expect(signal?.aborted).toBe(true);
    resolve(usage);
    await flush();
    expect(onData).not.toHaveBeenCalled();
    expect(t.pending).toHaveLength(0);
  });
});
