// Mock GET /api/admin/status for NEXT_PUBLIC_MOCK=1, until the server route lands in S11.
// It answers like the documented server: 200 with the usage.update data for the right bearer
// token, and the same 404 as an unknown route for a missing or wrong one (docs/05 §1).
import type { UsagePayload } from "@/components/admin/usage-widget";

/** Accepted by the mock only. The real server compares against ADMIN_TOKEN. */
export const MOCK_ADMIN_TOKEN = "mock-admin";

/** Below 80% of the $10 monthly cap, so the server would send "ok" (docs/02 §7). */
export const MOCK_USAGE: UsagePayload = { spent_usd: 3.42, cap_usd: 10, period: "month", status: "ok" };

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

export const mockAdminFetch: typeof fetch = async (input, init) => {
  if (init?.signal?.aborted) throw new DOMException("Aborted", "AbortError");
  const path = new URL(String(input instanceof Request ? input.url : input), "http://mock").pathname;
  const auth = new Headers(init?.headers).get("Authorization");
  if (path !== "/api/admin/status" || auth !== `Bearer ${MOCK_ADMIN_TOKEN}`) {
    return json(404, { error: { code: "NOT_FOUND", message: "Not found." } });
  }
  return json(200, MOCK_USAGE);
};
