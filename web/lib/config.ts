// Public, build-time config only. Secrets never reach the client (design.md "Security").

export const DEFAULT_API_BASE = "http://localhost:8000";

/** NEXT_PUBLIC_API_BASE without a trailing slash; the local server when unset or blank. */
export function resolveApiBase(value: string | undefined): string {
  const trimmed = (value ?? "").trim().replace(/\/+$/, "");
  return trimmed || DEFAULT_API_BASE;
}

/** Server origin. Next.js inlines NEXT_PUBLIC_* at build time. */
export const API_BASE = resolveApiBase(process.env.NEXT_PUBLIC_API_BASE);

/** NEXT_PUBLIC_MOCK=1 replays contracts/examples/sse-stream.ndjson instead of calling the server. */
export const MOCK_MODE = process.env.NEXT_PUBLIC_MOCK === "1";
