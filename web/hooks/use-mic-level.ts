"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type MicStatus = "idle" | "requesting" | "live" | "denied" | "unavailable" | "error";

/** RMS of time-domain samples (0-255, centred on 128), scaled so normal speech fills the bar. */
export function rmsLevel(samples: Uint8Array): number {
  if (!samples.length) return 0;
  let sum = 0;
  for (const v of samples) {
    const x = (v - 128) / 128;
    sum += x * x;
  }
  return Math.min(1, Math.sqrt(sum / samples.length) * 4);
}

/** Maps getUserMedia failures to what we tell the user. */
export function micErrorStatus(err: unknown): MicStatus {
  const name = err instanceof DOMException || err instanceof Error ? err.name : "";
  if (name === "NotAllowedError" || name === "SecurityError") return "denied";
  if (name === "NotFoundError" || name === "OverconstrainedError") return "unavailable";
  return "error";
}

/**
 * Mic test for the consent dialog. Asks for permission on start(); the level is local only
 * and nothing is recorded or sent. stop() releases the microphone.
 */
export function useMicLevel() {
  const [status, setStatus] = useState<MicStatus>("idle");
  const [level, setLevel] = useState(0);
  const cleanup = useRef<(() => void) | null>(null);

  const stop = useCallback(() => {
    cleanup.current?.();
    cleanup.current = null;
    setLevel(0);
    setStatus((s) => (s === "live" || s === "requesting" ? "idle" : s));
  }, []);

  const start = useCallback(async () => {
    cleanup.current?.();
    if (!navigator.mediaDevices?.getUserMedia) {
      setStatus("unavailable");
      return;
    }
    setStatus("requesting");
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      setStatus(micErrorStatus(err));
      return;
    }
    const ctx = new AudioContext();
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const buf = new Uint8Array(analyser.fftSize);
    let frame = 0;
    const tick = () => {
      analyser.getByteTimeDomainData(buf);
      setLevel(rmsLevel(buf));
      frame = requestAnimationFrame(tick);
    };
    tick();
    cleanup.current = () => {
      cancelAnimationFrame(frame);
      stream.getTracks().forEach((t) => t.stop());
      void ctx.close();
    };
    setStatus("live");
  }, []);

  useEffect(() => () => cleanup.current?.(), []);

  return { status, level, start, stop };
}
