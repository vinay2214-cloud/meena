"use client";

import { Mic } from "lucide-react";
import Link from "next/link";
import { useRef } from "react";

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
import { useMicLevel, type MicStatus } from "@/hooks/use-mic-level";
import { cn } from "@/lib/utils";

export interface LanguageChip {
  code: string;
  label: string;
}

export interface ConsentDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Only the languages the server has switched on (FEATURE_LANG_*). */
  languages: readonly LanguageChip[];
  lang: string;
  onLang: (code: string) => void;
  onStart: () => void;
}

const MIC_HELP: Partial<Record<MicStatus, string>> = {
  requesting: "Your browser is asking to use the microphone.",
  live: "Say something. The bar moves when Meena can hear you.",
  denied:
    "The microphone is blocked. Open your browser's site settings, allow the microphone for this page, then test again.",
  unavailable: "I couldn't find a microphone. Plug one in, or use the text version.",
  error: "The microphone didn't start. Try again, or use the text version.",
};

export function ConsentDialog({ open, onOpenChange, languages, lang, onLang, onStart }: ConsentDialogProps) {
  const mic = useMicLevel();
  // Opened from a plain button, not a DialogTrigger, so return focus to it ourselves on close.
  const opener = useRef<HTMLElement | null>(null);
  const blocked = mic.status === "denied" || mic.status === "unavailable";

  const change = (next: boolean) => {
    if (!next) mic.stop();
    onOpenChange(next);
  };

  return (
    <Dialog open={open} onOpenChange={change}>
      <DialogContent
        className="sm:max-w-md"
        onOpenAutoFocus={() => {
          opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
        }}
        onCloseAutoFocus={(e) => {
          // After Start call the opener is gone; the console moves focus to the call state.
          if (opener.current?.isConnected) {
            e.preventDefault();
            opener.current.focus();
          }
        }}
      >
        <DialogHeader>
          <DialogTitle>Before you call Meena</DialogTitle>
          <DialogDescription>
            Meena is an AI character for practice. Don&apos;t share real patient information. Calls
            may be limited for cost.
          </DialogDescription>
        </DialogHeader>

        {languages.length > 1 && (
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 text-sm font-medium">Language</legend>
            <div className="flex flex-wrap gap-2">
              {languages.map((l) => (
                <label
                  key={l.code}
                  className={cn(
                    "cursor-pointer rounded-full border px-3 py-1.5 text-sm has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
                    l.code === lang && "border-primary bg-primary/10 font-medium",
                  )}
                >
                  <input
                    type="radio"
                    name="consent-lang"
                    value={l.code}
                    checked={l.code === lang}
                    onChange={() => onLang(l.code)}
                    className="sr-only"
                  />
                  <span lang={l.code}>{l.label}</span>
                </label>
              ))}
            </div>
          </fieldset>
        )}

        <div className="flex flex-col gap-3 rounded-lg bg-muted p-4">
          <p className="text-sm">
            Your browser will ask to use your microphone. Meena only hears you during the call, and
            no audio is stored.
          </p>
          <div className="flex items-center gap-3">
            <Button
              variant="outline"
              size="lg"
              onClick={mic.status === "live" ? mic.stop : mic.start}
              disabled={mic.status === "requesting"}
            >
              <Mic aria-hidden="true" />
              {mic.status === "live" ? "Stop test" : "Test microphone"}
            </Button>
            <div
              role="meter"
              aria-label="Microphone level"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(mic.level * 100)}
              className="h-2 flex-1 overflow-hidden rounded-full bg-background"
            >
              <div
                className="h-full rounded-full bg-primary transition-[width] duration-75"
                style={{ width: `${Math.round(mic.level * 100)}%` }}
              />
            </div>
          </div>
          <p role="status" className="min-h-5 text-sm text-muted-foreground">
            {MIC_HELP[mic.status] ?? ""}{" "}
            {blocked && (
              <Link href="/text" className="font-medium text-primary underline underline-offset-4">
                Use the text version
              </Link>
            )}
          </p>
        </div>

        <DialogFooter>
          <DialogClose asChild>
            <Button variant="outline" size="lg">
              Cancel
            </Button>
          </DialogClose>
          <Button
            size="lg"
            onClick={() => {
              mic.stop();
              onStart();
            }}
          >
            Start call
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
