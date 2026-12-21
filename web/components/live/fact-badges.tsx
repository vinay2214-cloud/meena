import { CircleAlert, CircleCheck, ExternalLink } from "lucide-react";

import type { FactCheck } from "@/lib/contracts/events";
import { FACTS } from "@/lib/contracts/generated/facts";

/** Fact checks from the latest turns (R3). Unrelated claims are not shown. */
export function FactBadges({ checks }: { checks: FactCheck[] }) {
  const shown = checks.filter((c) => c.stance !== "unrelated");
  if (!shown.length) {
    return <p className="text-sm text-muted-foreground">No facts checked yet.</p>;
  }
  return (
    <ul className="flex flex-col gap-2">
      {shown.map((c, i) => {
        const info = FACTS[c.fact_id];
        const consistent = c.stance === "consistent";
        const Icon = consistent ? CircleCheck : CircleAlert;
        return (
          <li key={`${c.fact_id}-${i}`} className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
            <span
              className={
                consistent
                  ? "inline-flex items-center gap-1.5 rounded-full border border-success/40 px-2.5 py-0.5"
                  : "inline-flex items-center gap-1.5 rounded-full border border-highlight/60 bg-highlight/10 px-2.5 py-0.5"
              }
            >
              <Icon aria-hidden="true" className={consistent ? "size-4 text-success" : "size-4"} />
              {consistent ? "Consistent with" : "Conflicts with"}{" "}
              <span className="font-mono">{c.fact_id}</span>
            </span>
            {info && (
              <a
                href={info.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-primary underline underline-offset-4"
              >
                {info.source}
                <ExternalLink aria-hidden="true" className="size-3" />
                <span className="sr-only">(opens in a new tab)</span>
              </a>
            )}
            {info?.status === "DRAFT_UNREVIEWED" && (
              <span className="text-xs text-muted-foreground">Draft, not yet reviewed by a clinician</span>
            )}
          </li>
        );
      })}
    </ul>
  );
}
