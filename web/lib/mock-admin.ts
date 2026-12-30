// Mock admin routes for NEXT_PUBLIC_MOCK=1, until S11. GET /api/admin/status serves
// contracts/examples/admin-status.example.json; POST /api/admin/kill {on} flips the switch unless
// it is locked. A missing or wrong token is the same 404 as an unknown route (docs/05 §1).
import { adminStatusExample } from "@/lib/contracts/generated/admin-status.example";
import type { AdminStatus } from "@/lib/admin";

/** Accepted by the mock only. The real server compares against ADMIN_TOKEN. */
export const MOCK_ADMIN_TOKEN = "mock-admin";

export const MOCK_STATUS: AdminStatus = adminStatusExample;

let current: AdminStatus = MOCK_STATUS;
/** Test hook. */
export const resetMockAdmin = (status: AdminStatus = MOCK_STATUS) => {
  current = status;
};

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const notFound = () => json(404, { error: { code: "NOT_FOUND", message: "Not found." } });

export const mockAdminFetch: typeof fetch = async (input, init) => {
  if (init?.signal?.aborted) throw new DOMException("Aborted", "AbortError");
  const path = new URL(String(input instanceof Request ? input.url : input), "http://mock").pathname;
  if (new Headers(init?.headers).get("Authorization") !== `Bearer ${MOCK_ADMIN_TOKEN}`) return notFound();
  const method = init?.method ?? "GET";
  if (path === "/api/admin/status" && method === "GET") return json(200, current);
  if (path === "/api/admin/kill" && method === "POST") {
    const { on } = JSON.parse(String(init?.body ?? "{}")) as { on?: unknown };
    if (typeof on !== "boolean") return json(400, { error: { code: "INVALID_REQUEST", message: "Bad request." } });
    const sw = current.kill_switch;
    current = { ...current, kill_switch: { ...sw, on: sw.locked || on } };
    return json(200, current);
  }
  return notFound();
};
