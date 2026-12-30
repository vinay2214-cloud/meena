"use client";

import { CircleCheck, OctagonX, Power } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { AdminStatus } from "@/lib/admin";
import { cn } from "@/lib/utils";

function Card({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="rounded-xl border bg-card p-5 shadow-card">
      <h2 id={id} className="text-sm font-semibold tracking-wide text-muted-foreground uppercase">
        {title}
      </h2>
      <div className="mt-3">{children}</div>
    </section>
  );
}

export const KILL_ERROR = "I couldn't change the switch. Nothing was changed. Try again.";

// Destructive buttons use an outline in dark mode: the tinted fill is below 4.5:1 there (#29).

/** UI spec §4.7: big, red, with a confirm. A switch locked by the KILL_SWITCH env var can't be turned off here. */
export function KillSwitchCard({
  sw,
  onSet,
}: {
  sw: AdminStatus["kill_switch"];
  onSet: (on: boolean) => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const next = !sw.on;
  const confirm = async () => {
    setBusy(true);
    setError(null);
    try {
      await onSet(next);
      setOpen(false);
    } catch {
      setError(KILL_ERROR);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card id="admin-kill" title="Kill switch">
      <p className="text-base font-medium">
        {sw.on ? "On: new calls and chats are refused." : "Off: calls and chats are allowed."}
      </p>
      {sw.locked ? (
        <p className="mt-2 text-sm text-muted-foreground">
          Locked on by the server&apos;s KILL_SWITCH setting. Change it there to turn it off.
        </p>
      ) : (
        <Button
          size="lg"
          variant={sw.on ? "outline" : "destructive"}
          className={cn("mt-3", !sw.on && "dark:border-destructive/50 dark:bg-transparent")}
          onClick={() => setOpen(true)}
        >
          <Power aria-hidden="true" />
          {sw.on ? "Turn kill switch off" : "Turn kill switch on"}
        </Button>
      )}
      <Dialog open={open} onOpenChange={(o) => !busy && (setOpen(o), setError(null))}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>{next ? "Turn the kill switch on?" : "Turn the kill switch off?"}</DialogTitle>
            <DialogDescription>
              {next
                ? "New calls and text chats will get the resting message. Calls in progress continue."
                : "Calls and text chats will be allowed again, within the budget."}
            </DialogDescription>
          </DialogHeader>
          {error && (
            <p role="alert" className="text-sm text-danger">
              {error}
            </p>
          )}
          <DialogFooter>
            <DialogClose asChild>
              <Button variant="outline" size="lg" disabled={busy}>
                Cancel
              </Button>
            </DialogClose>
            <Button
              variant={next ? "destructive" : "default"}
              size="lg"
              className={cn(next && "dark:border-destructive/50 dark:bg-transparent")}
              disabled={busy}
              onClick={() => void confirm()}
            >
              {busy ? "Saving…" : next ? "Turn on" : "Turn off"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

/** Server response time per Meena turn, last 24 h; ms in admin (UI spec §7). */
export function LatencyCard({ latency }: { latency: AdminStatus["latency"] }) {
  return (
    <Card id="admin-latency" title="Server response time, last 24 hours">
      {latency.turns === 0 || latency.p50_ms === null || latency.p95_ms === null ? (
        <p className="text-sm text-muted-foreground">No Meena turns in the last 24 hours.</p>
      ) : (
        <dl className="grid grid-cols-3 gap-3">
          {[
            ["p50", `${latency.p50_ms} ms`],
            ["p95", `${latency.p95_ms} ms`],
            ["Turns", String(latency.turns)],
          ].map(([k, v]) => (
            <div key={k}>
              <dt className="text-sm text-muted-foreground">{k}</dt>
              <dd className="font-mono text-xl">{v}</dd>
            </div>
          ))}
        </dl>
      )}
      <p className="mt-2 text-sm text-muted-foreground">
        From the last word received to Meena&apos;s first word sent. Not mouth-to-ear.
      </p>
    </Card>
  );
}

const CHECKS: [keyof AdminStatus["health"], string][] = [
  ["db", "Database"],
  ["llm", "Language model key"],
  ["twilio", "Twilio credentials"],
];

/** db answers a query; llm and twilio have credentials set. No provider is called. */
export function HealthCard({ health }: { health: AdminStatus["health"] }) {
  return (
    <Card id="admin-health" title="Health">
      <ul className="flex flex-col gap-2">
        {CHECKS.map(([key, label]) => {
          const ok = health[key] === "ok";
          const Icon = ok ? CircleCheck : OctagonX;
          return (
            <li key={key} className="flex items-center gap-2">
              <Icon aria-hidden="true" className={cn("size-5", ok ? "text-success" : "text-danger")} />
              <span>{label}</span>
              <span className={cn("ml-auto text-sm font-medium", ok ? "text-success" : "text-danger")}>
                {ok ? "OK" : "Error"}
              </span>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
