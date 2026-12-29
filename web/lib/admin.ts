// Admin status (docs/02 §7 "Admin status", docs/05 §1): GET /api/admin/status with
// Authorization: Bearer <ADMIN_TOKEN>. A missing or wrong token gets the same 404 as an unknown
// route. The body is the usage.update data, validated against the generated SSE schema.
// The token only ever lives in the caller's memory and in that one request header.
import type { UsagePayload } from "@/components/admin/usage-widget";
import { ApiError, apiFetch } from "@/lib/api";
import { MOCK_MODE } from "@/lib/config";
import { sseEventSchema } from "@/lib/contracts/generated/sse-event";
import { matchesSchema } from "@/lib/contracts/validate";

export const ADMIN_POLL_MS = 30_000;

type Branch = (typeof sseEventSchema.oneOf)[number];
type UsageBranch = Extract<Branch, { properties: { type: { const: "usage.update" } } }>;
const usageSchema = sseEventSchema.oneOf.find(
  (b): b is UsageBranch => b.properties.type.const === "usage.update",
)!.properties.data;

export const parseUsage = (json: unknown): UsagePayload | null =>
  matchesSchema(usageSchema, json) ? (json as UsagePayload) : null;

export async function getAdminStatus(
  token: string,
  { signal, fetchImpl }: { signal?: AbortSignal; fetchImpl?: typeof fetch } = {},
): Promise<UsagePayload> {
  // The mock is imported only in mock builds, so production bundles never contain it.
  const impl = fetchImpl ?? (MOCK_MODE ? (await import("@/lib/mock-admin")).mockAdminFetch : undefined);
  return apiFetch("/api/admin/status", {
    signal,
    fetchImpl: impl,
    headers: { Authorization: `Bearer ${token}` },
    parse: parseUsage,
  });
}

/** True when the server says "no such route": a wrong token looks exactly like this. */
export const isNotFound = (err: unknown) => err instanceof ApiError && err.code === "NOT_FOUND";

export interface AdminPollerOptions {
  token: string;
  onData: (usage: UsagePayload, at: Date) => void;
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
