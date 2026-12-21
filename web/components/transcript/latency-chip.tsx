import { Timer } from "lucide-react";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

/** 820 → "0.8 s". Primary UI shows seconds, not milliseconds (UI spec §7). */
export function formatSeconds(ms: number): string {
  return `${(Math.max(0, ms) / 1000).toFixed(1)} s`;
}

/** Per-Meena-turn server response time (R2). Not mouth-to-ear latency. */
export function LatencyChip({ ms }: { ms: number }) {
  const value = formatSeconds(ms);
  return (
    <Tooltip>
      <TooltipTrigger
        type="button"
        className="inline-flex items-center gap-1 rounded-full border bg-background px-2 py-0.5 font-mono text-xs text-muted-foreground focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        <Timer aria-hidden="true" className="size-3" />
        {value}
        <span className="sr-only">server response time</span>
      </TooltipTrigger>
      <TooltipContent>
        Server response time: from your last word reaching the server to Meena&apos;s first word
        leaving it.
      </TooltipContent>
    </Tooltip>
  );
}
