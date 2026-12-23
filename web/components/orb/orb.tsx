import type { CSSProperties } from "react";

import { cn } from "@/lib/utils";

import styles from "./orb.module.css";

/** Every state the orb draws (UI spec §4.1). Matches the call-session status names. */
export const ORB_STATES = [
  "idle",
  "connecting",
  "in-call",
  "disclosure",
  "listening",
  "thinking",
  "speaking",
  "interrupted",
  "paused",
  "ended",
  "error",
  "busy",
] as const;
export type OrbState = (typeof ORB_STATES)[number];

export interface OrbProps {
  state: OrbState;
  /** Microphone level 0-1. Omit to use a simulated pulse while listening. */
  inputLevel?: number;
  /** Meena's audio level 0-1. Omit to use a simulated waveform while speaking. */
  outputLevel?: number;
  /** Trust 0-100: tint moves from cool (guarded) to warm (open). Null before the call. */
  trust?: number | null;
  className?: string;
}

const clamp01 = (n: number) => Math.min(1, Math.max(0, Number.isFinite(n) ? n : 0));

/**
 * CSS-only voice orb. Decorative: the visible state label next to it is the accessible name
 * (UI spec §8), so the orb itself is aria-hidden. A WebGL variant (T13) can replace it behind
 * NEXT_PUBLIC_ORB_WEBGL=1; this one stays as the fallback.
 */
export function Orb({ state, inputLevel, outputLevel, trust = null, className }: OrbProps) {
  const level =
    state === "listening" || state === "in-call"
      ? inputLevel
      : state === "speaking"
        ? outputLevel
        : undefined;
  const style = {
    "--orb-warmth": `${trust === null ? 0 : clamp01(trust / 100) * 100}%`,
    ...(level !== undefined ? { "--orb-level": clamp01(level) } : {}),
  } as CSSProperties;

  return (
    <div
      aria-hidden="true"
      data-state={state}
      data-level={level !== undefined ? "live" : "simulated"}
      className={cn(styles.orb, className)}
      style={style}
    >
      <span className={styles.ripple} />
      <span className={styles.ring} />
      <span className={styles.core} />
      <span className={styles.shimmer} />
      <span className={styles.wave}>
        {[0, 1, 2, 3, 4].map((i) => (
          <span key={i} className={styles.bar} style={{ "--bar": i } as CSSProperties} />
        ))}
      </span>
    </div>
  );
}
