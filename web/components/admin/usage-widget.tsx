import { CircleAlert, CircleCheck, OctagonX } from "lucide-react";

import type { CallEventOf, UsageStatus } from "@/lib/contracts/events";
import { cn } from "@/lib/utils";

/** The usage.update shape, as GET /api/admin/status returns it (generated from the schema). */
export type UsagePayload = CallEventOf<"usage.update">["data"];

const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });

/** "$4.20 of $20.00 this month". */
export function usageSummary({ spent_usd, cap_usd }: UsagePayload): string {
  return `${usd.format(spent_usd)} of ${usd.format(cap_usd)} this month`;
}

// One label per server status. The UI never decides the status itself (docs/02: the server sets it).
const STATUS: Record<UsageStatus, { label: string; Icon: typeof CircleCheck; tone: string; bar: string }> = {
  ok: { label: "OK", Icon: CircleCheck, tone: "border-success/40 text-success", bar: "bg-primary" },
  warning: {
    label: "Warning",
    Icon: CircleAlert,
    tone: "border-highlight/60 bg-highlight/10 text-foreground",
    bar: "bg-highlight",
  },
  exhausted: {
    label: "Exhausted",
    Icon: OctagonX,
    tone: "border-danger/50 bg-danger/10 text-danger",
    bar: "bg-danger",
  },
};

/**
 * Admin-only monthly budget (UI spec §4.7). Takes the payload as props; fetching and the
 * ADMIN_TOKEN gate belong to the /admin page, which renders this only after a valid token.
 */
export function UsageWidget({ usage, className }: { usage: UsagePayload; className?: string }) {
  const status = STATUS[usage.status];
  const summary = usageSummary(usage);
  // Bar fill only; it shows spend against the cap and never decides the status or its colour.
  const fill = usage.cap_usd > 0 ? Math.min(100, (usage.spent_usd / usage.cap_usd) * 100) : 0;

  return (
    <section aria-labelledby="usage-heading" className={cn("rounded-xl border bg-card p-5 shadow-card", className)}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="usage-heading" className="text-sm font-semibold tracking-wide text-muted-foreground uppercase">
          Budget
        </h2>
        <span
          className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-sm font-medium", status.tone)}
        >
          <status.Icon aria-hidden="true" className="size-4" />
          <span className="sr-only">Status: </span>
          {status.label}
        </span>
      </div>
      <p className="mt-3 font-mono text-xl">{summary}</p>
      <div
        role="meter"
        aria-label="Spend this month"
        aria-valuemin={0}
        aria-valuemax={usage.cap_usd}
        aria-valuenow={Math.min(usage.spent_usd, usage.cap_usd)}
        aria-valuetext={`${summary}. Status: ${status.label}`}
        className="mt-3 h-2.5 overflow-hidden rounded-full bg-muted"
      >
        <div className={cn("h-full rounded-full", status.bar)} style={{ width: `${fill}%` }} />
      </div>
    </section>
  );
}
