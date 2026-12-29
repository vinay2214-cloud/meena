"use client";

import { useEffect, useId, useRef, useState } from "react";

import { UsageWidget, type UsagePayload } from "@/components/admin/usage-widget";
import { NotFoundView } from "@/components/shell/not-found-view";
import { Button } from "@/components/ui/button";
import { startAdminPoller } from "@/lib/admin";
import { MOCK_MODE } from "@/lib/config";

type Phase =
  | { kind: "enter"; message: string | null }
  | { kind: "checking" }
  | { kind: "ready"; usage: UsagePayload; at: Date; stale: boolean }
  | { kind: "not-found" };

const time = (d: Date) => d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });

export const COULD_NOT_REACH = "I couldn't reach the server. Check the connection and try again.";

/**
 * /admin (T11, S11 status). The ADMIN_TOKEN is typed in and kept in the poller's memory only:
 * no storage, cookie or URL. A wrong token shows the site's normal 404, like any unknown page.
 */
export function AdminConsole() {
  const [phase, setPhase] = useState<Phase>({ kind: "enter", message: null });
  const poller = useRef<{ stop: () => void } | null>(null);
  const id = useId();

  const stop = () => {
    poller.current?.stop();
    poller.current = null;
  };

  useEffect(() => stop, []);

  const start = (token: string) => {
    stop();
    setPhase({ kind: "checking" });
    let seen = false;
    poller.current = startAdminPoller({
      token,
      onData: (usage, at) => {
        seen = true;
        setPhase({ kind: "ready", usage, at, stale: false });
      },
      onNotFound: () => {
        poller.current = null;
        setPhase({ kind: "not-found" });
      },
      onError: () => {
        // Before the first valid response, an error ends the attempt; after it, keep polling.
        if (!seen) {
          stop();
          setPhase({ kind: "enter", message: COULD_NOT_REACH });
        } else {
          setPhase((p) => (p.kind === "ready" ? { ...p, stale: true } : p));
        }
      },
    });
  };

  if (phase.kind === "not-found") return <NotFoundView />;

  if (phase.kind === "ready") {
    return (
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-10 sm:px-6">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h1 className="text-title font-semibold tracking-tight">Admin</h1>
          <Button
            variant="outline"
            onClick={() => {
              stop();
              setPhase({ kind: "enter", message: null });
            }}
          >
            Forget token
          </Button>
        </div>
        <UsageWidget usage={phase.usage} />
        <p role="status" className="text-sm text-muted-foreground">
          {phase.stale
            ? `I couldn't refresh. Showing figures from ${time(phase.at)}; trying again every 30 seconds.`
            : `Updated ${time(phase.at)}. Refreshes every 30 seconds.`}
        </p>
      </div>
    );
  }

  const message = phase.kind === "enter" ? phase.message : null;
  return (
    <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center gap-4 px-4 py-16 sm:px-6">
      <h1 className="text-title font-semibold tracking-tight">Admin</h1>
      {/* method=post: without JavaScript the browser must never put the token in the URL. */}
      <form
        method="post"
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          const input = e.currentTarget.elements.namedItem("admin-token") as HTMLInputElement;
          const token = input.value.trim();
          input.value = "";
          if (token) start(token);
        }}
      >
        <label htmlFor={`${id}-token`} className="text-sm font-medium">
          Admin token
        </label>
        <input
          id={`${id}-token`}
          name="admin-token"
          type="password"
          required
          autoComplete="off"
          spellCheck={false}
          aria-describedby={message ? `${id}-msg` : undefined}
          className="h-11 rounded-lg border border-input bg-background px-3 font-mono focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
        />
        <Button type="submit" size="lg" disabled={phase.kind === "checking"}>
          {phase.kind === "checking" ? "Checking…" : "Open"}
        </Button>
        {message && (
          <p id={`${id}-msg`} role="alert" className="text-sm text-danger">
            {message}
          </p>
        )}
        {MOCK_MODE && (
          <p className="text-sm text-muted-foreground">
            Demo data: the mock accepts the token <code className="font-mono">mock-admin</code>.
          </p>
        )}
      </form>
    </div>
  );
}
