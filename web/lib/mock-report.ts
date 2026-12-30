// Mock GET /api/calls/{id}/report for NEXT_PUBLIC_MOCK=1, serving contracts/examples/report.example.json.
// Its call_id matches the replay in contracts/examples/sse-stream.ndjson, so "View report" lands here.
import { reportExample } from "@/lib/contracts/generated/report.example";
import type { CallReport } from "@/lib/report";

export const MOCK_REPORT: CallReport = reportExample;

export const mockReportFetch: typeof fetch = async (input, init) => {
  if (init?.signal?.aborted) throw new DOMException("Aborted", "AbortError");
  const path = new URL(String(input), "http://mock").pathname;
  const ok = path === `/api/calls/${MOCK_REPORT.call_id}/report`;
  return new Response(JSON.stringify(ok ? MOCK_REPORT : { error: { code: "NOT_FOUND", message: "Not found." } }), {
    status: ok ? 200 : 404,
    headers: { "Content-Type": "application/json" },
  });
};
