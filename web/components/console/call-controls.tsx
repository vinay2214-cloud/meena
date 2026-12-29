"use client";

import { Mic, MicOff, Pause, PhoneOff } from "lucide-react";
import { useEffect } from "react";

import { Button } from "@/components/ui/button";
import type { Controls } from "@/lib/call-labels";
import { FEATURES_LIVE } from "@/lib/launch";
import { cn } from "@/lib/utils";

export type ShortcutAction = "mute" | "pause" | "end";

type KeyLike = Pick<KeyboardEvent, "key" | "altKey" | "ctrlKey" | "metaKey" | "defaultPrevented"> & {
  target: EventTarget | null;
};

/** M = mute, P = pause, Esc = end. Ignored while typing, with modifiers, or when already handled. */
export function shortcutAction(e: KeyLike): ShortcutAction | null {
  if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return null;
  const el = e.target as HTMLElement | null;
  if (el && (el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName))) {
    return null;
  }
  const key = e.key.toLowerCase();
  if (key === "m") return "mute";
  if (key === "p") return "pause";
  if (key === "escape") return "end";
  return null;
}

export interface CallControlsProps {
  controls: Controls;
  muted: boolean;
  onMute: () => void;
  /** Omit while pausing is unavailable; the button is then not shown at all. */
  onPause?: () => void;
  onEnd: () => void;
  className?: string;
}

function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="hidden rounded border bg-muted px-1 font-mono text-xs text-muted-foreground sm:inline">
      {children}
    </kbd>
  );
}

export function CallControls({ controls, muted, onMute, onPause, onEnd, className }: CallControlsProps) {
  // Pause stays hidden until the pause mechanism exists (S10) and FEATURES_LIVE is on (#32).
  const canPause = FEATURES_LIVE && onPause !== undefined;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const action = shortcutAction(e);
      if (!action || !controls[action]) return;
      if (action === "pause" && !canPause) return;
      e.preventDefault();
      if (action === "mute") onMute();
      else if (action === "pause") onPause?.();
      else onEnd();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [controls, canPause, onMute, onPause, onEnd]);

  return (
    <div role="group" aria-label="Call controls" className={cn("flex flex-wrap gap-2", className)}>
      <Button
        variant="outline"
        size="lg"
        className="h-11 flex-1 sm:flex-none"
        aria-pressed={muted}
        aria-keyshortcuts="M"
        disabled={!controls.mute}
        onClick={onMute}
      >
        {muted ? <MicOff aria-hidden="true" /> : <Mic aria-hidden="true" />}
        {muted ? "Unmute" : "Mute"} <Kbd>M</Kbd>
      </Button>
      {canPause && (
        <Button
          variant="outline"
          size="lg"
          className="h-11 flex-1 sm:flex-none"
          aria-keyshortcuts="P"
          disabled={!controls.pause}
          onClick={onPause}
        >
          <Pause aria-hidden="true" /> Pause <Kbd>P</Kbd>
        </Button>
      )}
      <Button
        variant="destructive"
        size="lg"
        // Dark: the tinted fill drops red text to 4.4:1; an outline keeps it at 5.9:1 or more.
        className="h-11 flex-1 sm:flex-none dark:border-destructive/50 dark:bg-transparent"
        aria-keyshortcuts="Escape"
        disabled={!controls.end}
        onClick={onEnd}
      >
        <PhoneOff aria-hidden="true" /> End <Kbd>Esc</Kbd>
      </Button>
    </div>
  );
}
