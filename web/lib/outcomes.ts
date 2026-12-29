// Plain-language call outcomes (docs/02 §5). They describe what happened; none is a grade, and
// informed refusal is a valid outcome (AGENTS.md rule 8).
import type { Outcome } from "@/lib/contracts/events";

export const OUTCOME_LABELS: Record<Outcome, string> = {
  AGREED_NEXT_STEP: "Agreed a next step",
  DEFERRED: "Decided to wait for now",
  INFORMED_REFUSAL_RESPECTED: "Said no, and the choice was respected",
  ENDED_BY_MEENA: "Meena ended the call",
  PAUSED: "Stepped out of character",
  TIMEOUT: "The call ran out of time",
};
