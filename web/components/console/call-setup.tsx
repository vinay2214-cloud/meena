"use client";

import { Phone } from "lucide-react";
import { useId } from "react";

import { Button } from "@/components/ui/button";
import { LANGUAGES, PHONE_NUMBER, SCENARIOS } from "@/lib/console-config";

const selectClass =
  "h-11 w-full rounded-lg border border-input bg-background px-3 text-base focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none sm:text-sm";

export interface CallSetupProps {
  scenario: string;
  onScenario: (id: string) => void;
  lang: string;
  onLang: (code: string) => void;
  consent: boolean;
  onConsent: (value: boolean) => void;
  onCall: () => void;
  calling: boolean;
}

export function CallSetup(props: CallSetupProps) {
  const { scenario, onScenario, lang, onLang, consent, onConsent, onCall, calling } = props;
  const id = useId();
  const current = SCENARIOS.find((s) => s.id === scenario);

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (consent && !calling) onCall();
      }}
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="flex flex-col gap-1.5 text-sm font-medium" htmlFor={`${id}-scenario`}>
          Scenario
          <select
            id={`${id}-scenario`}
            className={selectClass}
            value={scenario}
            onChange={(e) => onScenario(e.target.value)}
            aria-describedby={`${id}-summary`}
          >
            {SCENARIOS.map((s) => (
              <option key={s.id} value={s.id}>
                {s.id} · {s.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-sm font-medium" htmlFor={`${id}-lang`}>
          Language
          <select
            id={`${id}-lang`}
            className={selectClass}
            value={lang}
            onChange={(e) => onLang(e.target.value)}
          >
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <p id={`${id}-summary`} className="-mt-2 text-sm text-muted-foreground">
        {current?.summary}
      </p>

      <label className="flex items-start gap-3 text-sm">
        <input
          type="checkbox"
          checked={consent}
          onChange={(e) => onConsent(e.target.checked)}
          className="mt-0.5 size-5 shrink-0 accent-primary"
        />
        <span>
          I understand Meena is an AI character and this is practice only. I won&apos;t share real
          patient information.
        </span>
      </label>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <Button type="submit" size="lg" className="h-12 px-6 text-base" disabled={!consent || calling}>
          <Phone aria-hidden="true" />
          {calling ? "Connecting…" : "Call Meena"}
        </Button>
        <p className="text-sm text-muted-foreground">
          {PHONE_NUMBER ? (
            <>
              or dial{" "}
              <a href={`tel:${PHONE_NUMBER}`} className="font-mono text-primary underline underline-offset-4">
                {PHONE_NUMBER}
              </a>
            </>
          ) : (
            "Phone line coming soon."
          )}
        </p>
      </div>
    </form>
  );
}
