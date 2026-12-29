// Mock GET and DELETE /api/memory for NEXT_PUBLIC_MOCK=1. Synthetic data only (AGENTS.md rule 4),
// shaped like the server's MemorySnapshot after the call in contracts/examples/sse-stream.ndjson.
// "Forget me" empties it until the page reloads.
import { EMPTY_MEMORY, type MemorySnapshot } from "@/lib/memory";

export const MOCK_MEMORY: MemorySnapshot = {
  calls_count: 2,
  last_outcome: "DEFERRED",
  last_stance: "listening",
  traits: ["prefers_husband_first"],
  promises: [
    {
      text: "I will come back on Tuesday when your husband is home",
      made_at: "2026-12-17T12:01:35Z",
      status: "open",
      due_hint: "Tuesday",
    },
    {
      text: "I will bring the visit card next time",
      made_at: "2026-12-16T10:04:10Z",
      status: "kept",
      due_hint: null,
    },
  ],
  last_concern: "The fever after the last injection",
  last_summary:
    "She talked about the fever last time and how little she slept. She wants to wait until her husband can join the next visit.",
};

let current: MemorySnapshot = MOCK_MEMORY;

/** Test hook: start each test from the full snapshot. */
export const resetMockMemory = () => {
  current = MOCK_MEMORY;
};

export const mockMemoryFetch: typeof fetch = async (input, init) => {
  if (init?.signal?.aborted) throw new DOMException("Aborted", "AbortError");
  const path = new URL(String(input), "http://mock").pathname;
  const json = (status: number, body?: unknown) =>
    new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  if (path !== "/api/memory") return json(404, { error: { code: "NOT_FOUND", message: "Not found." } });
  if (init?.method === "DELETE") {
    current = EMPTY_MEMORY;
    return json(204);
  }
  return json(200, current);
};
