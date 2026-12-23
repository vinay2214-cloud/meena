// Pure state machine for one call, driven by SSE events and local actions.
// idle → connecting → disclosure → listening ⇄ thinking ⇄ speaking → paused / ended / error / busy
// Rules (design.md "States and edge cases"):
//   - events are applied in (idx, ts) order per turn; stale state/trust updates are dropped
//   - duplicate deliveries (e.g. after a reconnect) are ignored
//   - an SSE drop never changes the call state, only `connection`
import type {
  CallEvent,
  EventCode,
  FactCheck,
  Outcome,
  PromiseTag,
  SafetyKind,
  Stance,
  TaggedEvent,
} from "@/lib/contracts/events";

export type CallStatus =
  | "idle"
  | "connecting"
  /** Voice connected; the server has not reported a call state yet. */
  | "in-call"
  | "disclosure"
  | "listening"
  | "thinking"
  | "speaking"
  | "interrupted"
  | "paused"
  | "ended"
  | "error"
  | "busy";

export type ConnectionStatus = "idle" | "open" | "reconnecting" | "closed";

export interface UserTurn {
  role: "user";
  idx: number;
  text: string;
  lang: string;
  tags: TaggedEvent[];
  factChecks: FactCheck[];
}

export interface MeenaTurn {
  role: "meena";
  idx: number;
  text: string;
  status: "streaming" | "complete" | "interrupted";
  latencyMs: number | null;
  fillerUsed: boolean;
}

export type Turn = UserTurn | MeenaTurn;

export interface CallSessionState {
  status: CallStatus;
  callId: string | null;
  scenarioId: string | null;
  lang: string | null;
  callNumber: number | null;
  memorySummary: string | null;
  /** Sorted by idx. */
  turns: Turn[];
  trust: { value: number; stance: Stance; delta: number; reasonCodes: EventCode[] } | null;
  promises: PromiseTag[];
  safetyFlags: { kind: SafetyKind; idx: number }[];
  result: { outcome: Outcome; durationS: number; reportUrl: string } | null;
  reportUrl: string | null;
  connection: ConnectionStatus;
  /** Plain-language message for `error` and `busy`. Never a raw error. */
  message: string | null;
  /** ts of the last applied state / trust change, for dropping stale updates. */
  stateTs: string | null;
  trustTs: string | null;
  seen: string[];
}

export type CallAction =
  | { type: "connect"; callId: string | null }
  | { type: "event"; event: CallEvent }
  | { type: "connection"; status: ConnectionStatus }
  | { type: "busy"; message: string }
  | { type: "fail"; message: string }
  /** The voice call was answered. */
  | { type: "accepted" }
  /** The live event stream for an answered voice call: only its events are applied. */
  | { type: "stream"; callId: string }
  /** The trainee ended the call locally (End button). */
  | { type: "hangup" }
  | { type: "reset" };

export const initialCallSession: CallSessionState = {
  status: "idle",
  callId: null,
  scenarioId: null,
  lang: null,
  callNumber: null,
  memorySummary: null,
  turns: [],
  trust: null,
  promises: [],
  safetyFlags: [],
  result: null,
  reportUrl: null,
  connection: "idle",
  message: null,
  stateTs: null,
  trustTs: null,
  seen: [],
};

const SEEN_LIMIT = 500;
const TERMINAL: ReadonlySet<CallStatus> = new Set(["ended", "error", "busy"]);

function dedupeKey(e: CallEvent): string {
  return `${e.type}|${e.ts}|${JSON.stringify(e.data)}`;
}

/** ISO-8601 strings from one server compare correctly as instants via Date.parse. */
function isOlder(ts: string, than: string | null): boolean {
  return than !== null && Date.parse(ts) < Date.parse(than);
}

function upsertTurn(turns: Turn[], turn: Turn): Turn[] {
  const rest = turns.filter((t) => t.idx !== turn.idx);
  return [...rest, turn].sort((a, b) => a.idx - b.idx);
}

function findTurn<R extends Turn["role"]>(turns: Turn[], idx: number, role: R) {
  return turns.find((t): t is Extract<Turn, { role: R }> => t.idx === idx && t.role === role);
}

function emptyMeenaTurn(idx: number): MeenaTurn {
  return { role: "meena", idx, text: "", status: "streaming", latencyMs: null, fillerUsed: false };
}

function applyEvent(s: CallSessionState, e: CallEvent): CallSessionState {
  switch (e.type) {
    case "call.started":
      return {
        ...s,
        scenarioId: e.data.scenario_id,
        lang: e.data.lang,
        callNumber: e.data.call_number,
        memorySummary: e.data.memory_snapshot_summary,
      };

    case "state.changed": {
      if (TERMINAL.has(s.status) || isOlder(e.ts, s.stateTs)) return s;
      return { ...s, status: e.data.state, stateTs: e.ts };
    }

    case "turn.user": {
      const prev = findTurn(s.turns, e.data.idx, "user");
      const turn: UserTurn = {
        role: "user",
        idx: e.data.idx,
        text: e.data.text,
        lang: e.data.lang,
        tags: prev?.tags ?? [],
        factChecks: prev?.factChecks ?? [],
      };
      return { ...s, turns: upsertTurn(s.turns, turn) };
    }

    case "turn.tags": {
      // Tags can arrive before the transcript line; keep them on a placeholder turn.
      const prev = findTurn(s.turns, e.data.idx, "user");
      const turn: UserTurn = {
        role: "user",
        idx: e.data.idx,
        text: prev?.text ?? "",
        lang: prev?.lang ?? s.lang ?? "",
        tags: e.data.events,
        factChecks: e.data.fact_checks,
      };
      return {
        ...s,
        turns: upsertTurn(s.turns, turn),
        promises: [...s.promises, ...e.data.promises],
      };
    }

    case "trust.changed": {
      if (isOlder(e.ts, s.trustTs)) return s;
      return {
        ...s,
        trust: {
          value: Math.min(100, Math.max(0, e.data.trust)),
          stance: e.data.stance,
          delta: e.data.delta,
          reasonCodes: e.data.reason_codes,
        },
        trustTs: e.ts,
      };
    }

    case "turn.meena.delta": {
      const prev = findTurn(s.turns, e.data.idx, "meena") ?? emptyMeenaTurn(e.data.idx);
      if (prev.status !== "streaming") return s; // late delta after completed/interrupted
      return {
        ...s,
        turns: upsertTurn(s.turns, { ...prev, text: prev.text + e.data.text_delta }),
      };
    }

    case "turn.meena.completed": {
      const prev = findTurn(s.turns, e.data.idx, "meena") ?? emptyMeenaTurn(e.data.idx);
      const interrupted = prev.status === "interrupted" || e.data.interrupted;
      const turn: MeenaTurn = {
        ...prev,
        // The truncated text from turn.interrupted wins over the full planned text.
        text: prev.status === "interrupted" ? prev.text : e.data.text,
        status: interrupted ? "interrupted" : "complete",
        latencyMs: e.data.latency_ms,
        fillerUsed: e.data.filler_used,
      };
      return { ...s, turns: upsertTurn(s.turns, turn) };
    }

    case "turn.interrupted": {
      const prev = findTurn(s.turns, e.data.idx, "meena") ?? emptyMeenaTurn(e.data.idx);
      const turn: MeenaTurn = { ...prev, text: e.data.truncated_text, status: "interrupted" };
      const showCut = !TERMINAL.has(s.status) && !isOlder(e.ts, s.stateTs);
      return {
        ...s,
        turns: upsertTurn(s.turns, turn),
        ...(showCut ? { status: "interrupted" as const, stateTs: e.ts } : {}),
      };
    }

    case "safety.flag":
      return { ...s, safetyFlags: [...s.safetyFlags, { kind: e.data.kind, idx: e.data.idx }] };

    case "call.completed":
      return {
        ...s,
        status: s.status === "error" || s.status === "busy" ? s.status : "ended",
        stateTs: e.ts,
        result: {
          outcome: e.data.outcome,
          durationS: e.data.duration_s,
          reportUrl: e.data.report_url,
        },
        reportUrl: s.reportUrl ?? e.data.report_url,
      };

    case "feedback.ready":
      return { ...s, reportUrl: e.data.report_url };

    case "usage.update":
      return s; // admin only; not part of the call view
  }
}

export function callSessionReducer(s: CallSessionState, action: CallAction): CallSessionState {
  switch (action.type) {
    case "connect":
      return { ...initialCallSession, status: "connecting", callId: action.callId };

    case "event": {
      const e = action.event;
      if (s.status === "idle") return s; // no call in progress
      if (s.callId !== null && e.call_id !== s.callId) return s;
      const key = dedupeKey(e);
      if (s.seen.includes(key)) return s;
      const next = applyEvent(s, e);
      return {
        ...next,
        callId: s.callId ?? e.call_id,
        seen: [...s.seen.slice(-(SEEN_LIMIT - 1)), key],
      };
    }

    case "connection":
      return s.status === "idle" ? s : { ...s, connection: action.status };

    case "busy":
      return { ...s, status: "busy", message: action.message };

    case "fail":
      return TERMINAL.has(s.status) ? s : { ...s, status: "error", message: action.message };

    case "accepted":
      return s.status === "connecting" ? { ...s, status: "in-call" } : s;

    case "stream":
      return s.status === "idle" || TERMINAL.has(s.status) ? s : { ...s, callId: action.callId };

    case "hangup":
      return s.status === "idle" || TERMINAL.has(s.status) ? s : { ...s, status: "ended" };

    case "reset":
      return initialCallSession;
  }
}
