// Mock GET /api/calls/{id}/report for NEXT_PUBLIC_MOCK=1. Synthetic data only (AGENTS.md rule 4).
// Turns 1-2 and the outcome match contracts/examples/sse-stream.ndjson (call demo-0001); later
// turns are invented to fill a 95 s call. The one fact claim quotes F01 as written in
// content/fact_sheet.yaml (still DRAFT); nothing clinical is added here.
import type { CallReport } from "@/lib/report";

export const MOCK_REPORT: CallReport = {
  call_id: "demo-0001",
  scenario_id: "S1",
  call_number: 1,
  duration_s: 95,
  outcome: "DEFERRED",
  strength: {
    text: "You opened by asking how she felt and whether you could ask, and she started to talk about the fever.",
    turns: [1],
  },
  try_differently: [
    {
      text: "After she mentioned her husband, you told her there was nothing to worry about and named a day. Her trust dropped and she went quiet.",
      turns: [5],
    },
    {
      text: "The call ended without asking what would make Tuesday possible for her family.",
      turns: [7, 8],
    },
  ],
  reflection_question: "What might she need to hear before her husband joins the conversation?",
  dimensions: [
    { id: "exploring_concern", band: "emerging", counts: { OPEN_Q: 1, REFLECT: 1, VALIDATE: 1 } },
    { id: "permission_and_information", band: "emerging", counts: { ASK_PERMISSION: 2, INFO_WITH_CONSENT: 1 } },
    { id: "decision_and_practicalities", band: "emerging", counts: { ELICIT_DECISION_MAKERS: 1, ADDRESS_PRACTICAL: 1 } },
    { id: "closing_well", band: "not_yet", counts: {} },
  ],
  turns: [
    {
      idx: 1,
      role: "trainee",
      text: "Hello Meena, may I ask how you are feeling about the next vaccination visit?",
      interrupted: false,
      trust: 39,
      events: [
        { code: "OPEN_Q", delta: 4 },
        { code: "ASK_PERMISSION", delta: 5 },
      ],
    },
    { idx: 2, role: "meena", text: "He had fever last time. I did not sleep.", interrupted: false, trust: null, events: [] },
    {
      idx: 3,
      role: "trainee",
      text: "That sounds like a very hard night. May I share something? Mild fever is common after injectable vaccines, but not every child gets it.",
      interrupted: false,
      trust: 49,
      events: [
        { code: "REFLECT", delta: 3 },
        { code: "ASK_PERMISSION", delta: 2 },
        { code: "VALIDATE", delta: 2 },
        { code: "INFO_WITH_CONSENT", delta: 3 },
      ],
    },
    { idx: 4, role: "meena", text: "Maybe. But my husband says we should wait.", interrupted: false, trust: null, events: [] },
    {
      idx: 5,
      role: "trainee",
      text: "There is nothing to worry about. You should just come on Tuesday.",
      interrupted: false,
      trust: 39,
      events: [
        { code: "DISMISS_MYTH", delta: -4 },
        { code: "PRESSURE", delta: -6 },
      ],
    },
    { idx: 6, role: "meena", text: "I don't know. I will see…", interrupted: true, trust: null, events: [] },
    {
      idx: 7,
      role: "trainee",
      text: "Who else would you like to talk to? I could come back on Tuesday when your husband is home.",
      interrupted: false,
      trust: 46,
      events: [
        { code: "ELICIT_DECISION_MAKERS", delta: 3 },
        { code: "ADDRESS_PRACTICAL", delta: 4 },
      ],
    },
    { idx: 8, role: "meena", text: "Come on Tuesday, then. We will talk.", interrupted: false, trust: null, events: [] },
  ],
  fact_checks: [{ idx: 3, fact_id: "F01", stance: "consistent" }],
  promises: [{ text: "I will come back on Tuesday when your husband is home", status: "open", due_hint: "Tuesday" }],
  sms_preview: {
    text: "Meena practice, call 1: she decided to wait for now. Went well: you asked how she felt (turn 1). Try: stay with her worry before naming a day (turn 5). Full recap on the web.",
    sent: false,
  },
};

export const mockReportFetch: typeof fetch = async (input, init) => {
  if (init?.signal?.aborted) throw new DOMException("Aborted", "AbortError");
  const path = new URL(String(input), "http://mock").pathname;
  const ok = path === `/api/calls/${MOCK_REPORT.call_id}/report`;
  return new Response(JSON.stringify(ok ? MOCK_REPORT : { error: { code: "NOT_FOUND", message: "Not found." } }), {
    status: ok ? 200 : 404,
    headers: { "Content-Type": "application/json" },
  });
};
