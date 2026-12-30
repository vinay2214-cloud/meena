// Admin status (docs/02 §7 "Admin status", docs/05 §1): GET /api/admin/status with
// Authorization: Bearer <ADMIN_TOKEN>. A missing or wrong token gets the same 404 as an unknown
// route. The body is contracts/admin-status.schema.json: the usage.update data plus kill switch,
// latency and health. POST /api/admin/kill {on} returns the same shape.
// The token only ever lives in the caller's memory and in the request header.
import { ApiError, apiFetch } from "@/lib/api";
import { MOCK_MODE } from "@/lib/config";
import { adminStatusSchema, type AdminStatus } from "@/lib/contracts/generated/admin-status";
import { matchesSchema } from "@/lib/contracts/validate";

export type { AdminStatus };

export const ADMIN_POLL_MS = 30_000;

export const parseAdminStatus = (json: unknown): AdminStatus | null =>
  matchesSchema(adminStatusSchema, json) ? (json as AdminStatus) : null;

// The mock is imported only in mock builds, so production bundles never contain it.
const mockFetch = async () => (MOCK_MODE ? (await import("@/lib/mock-admin")).mockAdminFetch : undefined);

export async function getAdminStatus(
  token: string,
  { signal, fetchImpl }: { signal?: AbortSignal; fetchImpl?: typeof fetch } = {},
): Promise<AdminStatus> {
  return apiFetch("/api/admin/status", {
    signal,
    fetchImpl: fetchImpl ?? (await mockFetch()),
    headers: { Authorization: `Bearer ${token}` },
    parse: parseAdminStatus,
  });
}

/** POST /api/admin/kill. Returns the new status; a locked switch stays on whatever is asked. */
export async function setKillSwitch(token: string, on: boolean, fetchImpl?: typeof fetch): Promise<AdminStatus> {
  return apiFetch("/api/admin/kill", {
    method: "POST",
    body: { on },
    fetchImpl: fetchImpl ?? (await mockFetch()),
    headers: { Authorization: `Bearer ${token}` },
    parse: parseAdminStatus,
  });
}

/** True when the server says "no such route": a wrong token looks exactly like this. */
export const isNotFound = (err: unknown) => err instanceof ApiError && err.code === "NOT_FOUND";

export interface AdminPollerOptions {
  token: string;
  onData: (usage: AdminStatus, at: Date) => void;
  /** Wrong or revoked token. Polling has stopped. */
  onNotFound: () => void;
  /** Anything else (network, 5xx, bad body). Polling continues unless the caller stops it. */
  onError: (err: unknown) => void;
  fetchStatus?: typeof getAdminStatus;
  intervalMs?: number;
  schedule?: (fn: () => void, ms: number) => unknown;
  cancel?: (handle: unknown) => void;
  now?: () => Date;
}

/** Fetches now, then 30 s after each response settles, so two requests never overlap. */
export function startAdminPoller({
  token,
  onData,
  onNotFound,
  onError,
  fetchStatus = getAdminStatus,
  intervalMs = ADMIN_POLL_MS,
  schedule = (fn, ms) => setTimeout(fn, ms),
  cancel = (h) => clearTimeout(h as ReturnType<typeof setTimeout>),
  now = () => new Date(),
}: AdminPollerOptions): { stop: () => void } {
  const abort = new AbortController();
  let timer: unknown = null;
  let stopped = false;

  const tick = async () => {
    timer = null;
    try {
      const usage = await fetchStatus(token, { signal: abort.signal });
      if (stopped) return;
      onData(usage, now());
    } catch (err) {
      if (stopped || (err instanceof DOMException && err.name === "AbortError")) return;
      if (isNotFound(err)) {
        stopped = true;
        onNotFound();
        return;
      }
      onError(err);
    }
    if (!stopped) timer = schedule(() => void tick(), intervalMs);
  };

  void tick();
  return {
    stop() {
      stopped = true;
      abort.abort();
      if (timer !== null) cancel(timer);
      timer = null;
    },
  };
}
