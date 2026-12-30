import { CircleCheck, CircleDashed, CircleHelp, CircleX, Info, MessageSquareText } from "lucide-react";

import { EVENT_LABELS, formatDelta } from "@/components/live/event-chips";
import { FactBadges } from "@/components/live/fact-badges";
import type { EventCode } from "@/lib/contracts/events";
import {
  BANDS,
  DIMENSION_LABELS,
  type CallReport,
  type Citation,
  type PromiseStatus,
  type ReportTurn,
  trustPoints,
} from "@/lib/report";
import { cn } from "@/lib/utils";

export const NOT_PROVEN = "This practice tool has not been shown to improve outcomes.";

const turnId = (idx: number) => `turn-${idx}`;

function Section({
  id,
  title,
  children,
  className,
}: {
  id: string;
  title: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section aria-labelledby={id} className={cn("rounded-xl border bg-card p-5 shadow-card sm:p-6", className)}>
      <h2 id={id} className="text-sm font-semibold tracking-wide text-muted-foreground uppercase">
        {title}
      </h2>
      <div className="mt-3">{children}</div>
    </section>
  );
}

/** Turn citations as links that jump to the turn in the transcript below. */
function TurnLinks({ turns }: { turns: number[] }) {
  if (!turns.length) return null;
  return (
    <span className="mt-2 flex flex-wrap gap-2">
      {turns.map((t) => (
        <a
          key={t}
          href={`#${turnId(t)}`}
          className="rounded-full border px-2.5 py-0.5 font-mono text-xs text-primary hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
        >
          Turn {t}
        </a>
      ))}
    </span>
  );
}

function Moment({ c }: { c: Citation }) {
  return (
    <li className="flex flex-col">
      <span>{c.text}</span>
      <TurnLinks turns={c.turns} />
    </li>
  );
}

/** Band as two segments (Not yet: none, Emerging: one, Consistent: both) plus the band word. No number. */
function BandRow({ dim }: { dim: CallReport["dimensions"][number] }) {
  const band = BANDS[dim.band];
  const counts = Object.entries(dim.counts) as [EventCode, number][];
  return (
    <li className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="font-medium">{DIMENSION_LABELS[dim.id]}</span>
        <span className="text-sm">
          {band.label}
          <span className="text-muted-foreground"> · {band.meaning}</span>
        </span>
      </div>
      <div aria-hidden="true" className="grid grid-cols-2 gap-1">
        {[0, 1].map((i) => (
          <span key={i} className={cn("h-2 rounded-full", i < band.step ? "bg-primary" : "bg-muted")} />
        ))}
      </div>
      <details className="text-sm text-muted-foreground">
        <summary className="w-fit cursor-pointer rounded-sm underline decoration-dotted underline-offset-4 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none">
          How this is described
        </summary>
        <p className="mt-2">
          The band comes from the moments the tagger noticed in this dimension. It describes this call
          only.
        </p>
        {counts.length ? (
          <ul className="mt-1 list-disc pl-5">
            {counts.map(([code, n]) => (
              <li key={code}>
                {EVENT_LABELS[code]}: {n}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-1">No moments noticed in this dimension.</p>
        )}
      </details>
    </li>
  );
}

/** Trust after each turn where it changed, scaled to its own range. Decorative: the text says the same. */
export function sparklinePoints(values: readonly number[], w = 100, h = 32): string {
  const lo = Math.min(...values) - 5;
  const hi = Math.max(...values) + 5;
  const step = w / (values.length - 1);
  return values.map((v, i) => `${(i * step).toFixed(1)},${(h - ((v - lo) / (hi - lo)) * h).toFixed(1)}`).join(" ");
}

export function Sparkline({ points }: { points: readonly number[] }) {
  if (points.length < 2) return null;
  return (
    <svg viewBox="0 0 100 32" preserveAspectRatio="none" aria-hidden="true" className="h-10 w-full">
      <polyline
        points={sparklinePoints(points)}
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

function Timeline({ report }: { report: CallReport }) {
  const { turns } = report;
  // Starts at trust_start, so the line shows the first turn's change too.
  const points = trustPoints(report);
  const first = points[0];
  const last = points.at(-1);
  return (
    <div className="flex flex-col gap-3">
      <ol className="flex gap-1 overflow-x-auto pb-1" aria-label="Turns">
        {turns.map((t) => {
          const up = t.events.filter((e) => e.delta > 0).length;
          const down = t.events.filter((e) => e.delta < 0).length;
          const label = [
            `Turn ${t.idx}, ${t.role === "trainee" ? "you" : "Meena"}`,
            up ? `${up} helped` : "",
            down ? `${down} set back` : "",
          ]
            .filter(Boolean)
            .join(", ");
          return (
            <li key={t.idx} className="shrink-0">
              <a
                href={`#${turnId(t.idx)}`}
                aria-label={label}
                className="flex h-14 w-11 flex-col items-center justify-between rounded-lg border px-1 py-1 text-xs hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
              >
                <span className="font-mono">{t.idx}</span>
                <span aria-hidden="true" className="flex gap-0.5 leading-none">
                  {Array.from({ length: up }, (_, i) => (
                    <span key={`u${i}`} className="text-success">▲</span>
                  ))}
                  {Array.from({ length: down }, (_, i) => (
                    <span key={`d${i}`} className="text-danger">▼</span>
                  ))}
                </span>
                <span aria-hidden="true" className="text-muted-foreground">
                  {t.role === "trainee" ? "You" : "M"}
                </span>
              </a>
            </li>
          );
        })}
      </ol>
      {first !== undefined && last !== undefined && points.length > 1 && (
        <div className="text-primary">
          <Sparkline points={points} />
          <p className="text-sm text-muted-foreground">
            Trust went from <span className="font-mono">{Math.round(first)}</span> to{" "}
            <span className="font-mono">{Math.round(last)}</span>. A simulation variable, not your
            score. ▲ helped her trust, ▼ set it back.
          </p>
        </div>
      )}
    </div>
  );
}

const PROMISE: Record<PromiseStatus, { label: string; Icon: typeof CircleCheck; tone: string }> = {
  open: { label: "Open", Icon: CircleDashed, tone: "text-foreground" },
  kept: { label: "Kept", Icon: CircleCheck, tone: "text-success" },
  broken: { label: "Broken", Icon: CircleX, tone: "text-danger" },
  unknown: { label: "Not sure", Icon: CircleHelp, tone: "text-muted-foreground" },
};

function Transcript({ turns }: { turns: ReportTurn[] }) {
  return (
    <ol className="flex flex-col gap-3">
      {turns.map((t) => (
        <li
          key={t.idx}
          id={turnId(t.idx)}
          tabIndex={-1}
          className="scroll-mt-24 rounded-lg p-2 outline-none target:bg-highlight/15 focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <p className="text-sm text-muted-foreground">
            <span className="font-mono">Turn {t.idx}</span> · {t.role === "trainee" ? "You" : "Meena"}
          </p>
          <p className="mt-0.5">
            {t.text}
            {t.interrupted && <span className="ml-1 text-muted-foreground">✂ you cut in</span>}
          </p>
          {t.events.length > 0 && (
            <ul className="mt-1 flex flex-wrap gap-1.5">
              {t.events.map((e, i) => (
                <li key={`${e.code}-${i}`} className="rounded-full border px-2 py-0.5 text-xs">
                  {EVENT_LABELS[e.code]} <span className="font-mono">{formatDelta(e.delta)}</span>
                </li>
              ))}
            </ul>
          )}
        </li>
      ))}
    </ol>
  );
}

/** Everything on /report/[id] below the actions; renders from props only (testable on the server). */
export function ReportBody({ report }: { report: CallReport }) {
  return (
    <div className="flex flex-col gap-4">
      <p role="note" className="flex items-start gap-2 rounded-lg border bg-muted px-4 py-3 text-sm">
        <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        {NOT_PROVEN}
      </p>

      <div className="grid gap-4 md:grid-cols-2">
        <Section id="report-strength" title="What went well">
          {report.strength ? (
            <ul>
              <Moment c={report.strength} />
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">No helpful moment was tagged in this call.</p>
          )}
        </Section>
        <Section id="report-try" title="Try differently">
          {report.try_differently.length ? (
            <ul className="flex flex-col gap-3">
              {report.try_differently.map((c, i) => (
                <Moment key={i} c={c} />
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">Nothing to suggest from this call.</p>
          )}
        </Section>
      </div>

      <Section id="report-question" title="To think about">
        <p className="text-base">{report.reflection_question}</p>
      </Section>

      <Section id="report-process" title="How the conversation went">
        <ul className="flex flex-col gap-5">
          {report.dimensions.map((d) => (
            <BandRow key={d.id} dim={d} />
          ))}
        </ul>
      </Section>

      <Section id="report-moments" title="Moments">
        <Timeline report={report} />
      </Section>

      <div className="grid gap-4 md:grid-cols-2">
        <Section id="report-facts" title="Fact checks">
          <FactBadges checks={report.fact_checks} />
        </Section>
        <Section id="report-promises" title="Promises">
          {report.promises.length ? (
            <ul className="flex flex-col gap-3">
              {report.promises.map((p, i) => {
                const s = PROMISE[p.status];
                return (
                  <li key={i} className="flex items-start gap-3">
                    <s.Icon aria-hidden="true" className={cn("mt-0.5 size-5 shrink-0", s.tone)} />
                    <span className="flex flex-col">
                      <span>{p.text}</span>
                      <span className="text-sm text-muted-foreground">
                        <span className={cn("font-medium", s.tone)}>{s.label}</span>
                        {p.due_hint && <> · due {p.due_hint}</>}
                      </span>
                    </span>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">No promises in this call.</p>
          )}
        </Section>
      </div>

      {report.sms_preview && (
        <Section id="report-sms" title={report.sms_preview.sent ? "Text recap sent" : "Text recap preview"}>
          <div className="flex items-start gap-3">
            <MessageSquareText aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-muted-foreground" />
            <div className="flex flex-col gap-1">
              <p className="rounded-lg bg-muted px-3 py-2">{report.sms_preview.text}</p>
              {!report.sms_preview.sent && (
                <p className="text-sm text-muted-foreground">Text recaps are off. This is what it would say.</p>
              )}
            </div>
          </div>
        </Section>
      )}

      <Section id="report-transcript" title="Transcript">
        <Transcript turns={report.turns} />
      </Section>

    </div>
  );
}
