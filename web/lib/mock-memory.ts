// Mock GET and DELETE /api/memory for NEXT_PUBLIC_MOCK=1, serving
// contracts/examples/memory.example.json. "Forget me" empties it until the page reloads.
import { memoryExample } from "@/lib/contracts/generated/memory.example";
import { EMPTY_MEMORY, type MemorySnapshot } from "@/lib/memory";

export const MOCK_MEMORY: MemorySnapshot = memoryExample;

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
