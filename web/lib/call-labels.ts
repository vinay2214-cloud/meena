// State label and available controls per call state (UI spec §4.1 "States" table).
import type { CallStatus } from "@/lib/call-session";

const LABELS: Record<CallStatus, string> = {
  idle: "Ready",
  connecting: "Connecting…",
  "in-call": "In call with Meena",
  disclosure: "Practice line. Meena is an AI character.",
  listening: "Listening…",
  thinking: "Meena is thinking…",
  speaking: "Meena is speaking",
  interrupted: "You cut in",
  paused: "Stepped out of character",
  ended: "Call ended",
  error: "I couldn't reach the line. Try again or use the text version.",
  busy: "Demo is resting · use the text version",
};

/** Plain-language label; error and busy use the session message when there is one. */
export function stateLabel(status: CallStatus, message: string | null = null): string {
  if ((status === "error" || status === "busy") && message) return message;
  return LABELS[status];
}

export interface Controls {
  mute: boolean;
  pause: boolean;
  end: boolean;
}

const IN_CALL: ReadonlySet<CallStatus> = new Set(["in-call", "listening", "thinking", "speaking", "interrupted"]);

export function controlsFor(status: CallStatus): Controls {
  return {
    mute: IN_CALL.has(status),
    pause: IN_CALL.has(status) || status === "disclosure",
    end: IN_CALL.has(status) || ["connecting", "disclosure", "paused"].includes(status),
  };
}

/** States where a call is under way (timer running, mobile controls pinned). */
export function isActive(status: CallStatus): boolean {
  return controlsFor(status).end;
}

/** 135 → "02:15". */
export function formatClock(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}
