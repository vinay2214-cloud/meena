// Public, build-time config only. Secrets never reach the client (design.md "Security").

/** Server origin, e.g. http://localhost:8000. Empty means same origin. */
export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE ?? "").replace(/\/+$/, "");

/** NEXT_PUBLIC_MOCK=1 replays contracts/examples/sse-stream.ndjson instead of calling the server. */
export const MOCK_MODE = process.env.NEXT_PUBLIC_MOCK === "1";
