"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { ReportBody } from "@/components/report/report-body";
import { NotFoundView } from "@/components/shell/not-found-view";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { MOCK_MODE } from "@/lib/config";
import { SCENARIOS } from "@/lib/console-config";
import { OUTCOME_LABELS } from "@/lib/outcomes";
import { formatDuration, getReport, summaryText, type CallReport } from "@/lib/report";

type Load =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "not-found" }
  | { kind: "ready"; report: CallReport };

export const LOAD_ERROR = "I couldn't load the report. It may still be writing. Try again in a moment.";

/** /report/[id] (T8, R5). */
export function ReportView({ id }: { id: string }) {
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [copied, setCopied] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);

  const fetchReport = useCallback(() => {
    abort.current?.abort();
    const ctrl = (abort.current = new AbortController());
    setLoad({ kind: "loading" });
    getReport(id, ctrl.signal).then(
      (report) => setLoad({ kind: "ready", report }),
      (err: unknown) => {
        if (ctrl.signal.aborted) return;
        setLoad(err instanceof ApiError && err.code === "NOT_FOUND" ? { kind: "not-found" } : { kind: "error", message: LOAD_ERROR });
      },
    );
  }, [id]);

  useEffect(() => {
    // Fetch on mount; setState happens in the promise callbacks.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchReport();
    return () => abort.current?.abort();
  }, [fetchReport]);

  if (load.kind === "not-found") return <NotFoundView />;

  const report = load.kind === "ready" ? load.report : null;
  const scenario = report && SCENARIOS.find((s) => s.id === report.scenario_id);
  const outcome = report && OUTCOME_LABELS[report.outcome];

  const copy = async () => {
    if (!report || !outcome) return;
    try {
      await navigator.clipboard.writeText(summaryText(report, outcome));
      setCopied("Summary copied.");
    } catch {
      setCopied("I couldn't copy. Select the text on the page instead.");
    }
  };

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-6 px-4 py-10 sm:px-6 lg:py-14">
      <header className="flex flex-col gap-2">
        <p className="text-sm text-muted-foreground">
          {report ? `Call ${report.call_number} with Meena` : "Practice report"}
          {MOCK_MODE && " · Demo data"}
        </p>
        <h1 className="text-title font-semibold tracking-tight">
          {outcome ?? "Your practice report"}
        </h1>
        {report && (
          <p className="text-base text-muted-foreground">
            {scenario ? `${scenario.name} · ` : ""}
            {formatDuration(report.duration_s)}
          </p>
        )}
      </header>

      {load.kind === "loading" && (
        <p role="status" className="text-muted-foreground">
          Loading the report…
        </p>
      )}

      {load.kind === "error" && (
        <div className="flex flex-col items-start gap-3">
          <p role="alert">{load.message}</p>
          <Button variant="outline" size="lg" onClick={fetchReport}>
            Try again
          </Button>
        </div>
      )}

      {report && (
        <>
          <ReportBody report={report} />
          <div className="flex flex-wrap items-center gap-3">
            <Button asChild size="lg">
              <Link href="/">Call again</Link>
            </Button>
            <Button variant="outline" size="lg" onClick={() => void copy()}>
              Copy summary
            </Button>
            <Button asChild variant="ghost" size="lg">
              <Link href="/memory">Forget my data</Link>
            </Button>
            <p role="status" className="text-sm text-muted-foreground">
              {copied ?? ""}
            </p>
          </div>
        </>
      )}
    </div>
  );
}
