"use client";

import { useEffect, useState } from "react";

import { ORB_STATES, Orb } from "@/components/orb/orb";

export function OrbPlayground() {
  const [trust, setTrust] = useState(30);
  const [liveLevels, setLiveLevels] = useState(false);
  const [level, setLevel] = useState(0);

  // Fake audio level so the "live" mode shows the level-driven ring and waveform.
  useEffect(() => {
    if (!liveLevels) return;
    let t = 0;
    const id = setInterval(() => {
      t += 1;
      setLevel(Math.abs(Math.sin(t / 3)) * (0.4 + 0.6 * Math.abs(Math.sin(t / 11))));
    }, 80);
    return () => clearInterval(id);
  }, [liveLevels]);

  return (
    <>
      <div className="mt-6 flex flex-wrap items-end gap-6 rounded-xl border bg-card p-4 shadow-card">
        <label className="flex flex-col gap-1 text-sm">
          <span>
            Trust <span className="font-mono">{trust}</span>
          </span>
          <input
            type="range"
            min={0}
            max={100}
            value={trust}
            onChange={(e) => setTrust(Number(e.target.value))}
            className="w-56 accent-primary"
          />
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={liveLevels}
            onChange={(e) => setLiveLevels(e.target.checked)}
            className="size-4 accent-primary"
          />
          Feed a fake audio level (otherwise simulated)
        </label>
      </div>

      <ul className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
        {ORB_STATES.map((state) => (
          <li
            key={state}
            className="flex flex-col items-center gap-3 rounded-xl border bg-card p-4 shadow-card"
          >
            <Orb
              state={state}
              trust={trust}
              inputLevel={liveLevels ? level : undefined}
              outputLevel={liveLevels ? level : undefined}
              className="max-w-36"
            />
            <span className="font-mono text-sm">{state}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
