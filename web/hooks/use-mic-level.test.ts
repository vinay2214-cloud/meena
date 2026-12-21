import { describe, expect, it } from "vitest";

import { micErrorStatus, rmsLevel } from "@/hooks/use-mic-level";

describe("rmsLevel", () => {
  it("is 0 for silence and for no samples", () => {
    expect(rmsLevel(new Uint8Array(512).fill(128))).toBe(0);
    expect(rmsLevel(new Uint8Array(0))).toBe(0);
  });

  it("rises with amplitude and is capped at 1", () => {
    const quiet = new Uint8Array(512).map((_, i) => (i % 2 ? 134 : 122));
    const loud = new Uint8Array(512).map((_, i) => (i % 2 ? 200 : 56));
    expect(rmsLevel(quiet)).toBeGreaterThan(0);
    expect(rmsLevel(quiet)).toBeLessThan(rmsLevel(loud));
    expect(rmsLevel(new Uint8Array(512).map((_, i) => (i % 2 ? 255 : 0)))).toBe(1);
  });
});

describe("micErrorStatus", () => {
  const err = (name: string) => Object.assign(new Error("x"), { name });

  it("separates a blocked permission from a missing device", () => {
    expect(micErrorStatus(err("NotAllowedError"))).toBe("denied");
    expect(micErrorStatus(err("SecurityError"))).toBe("denied");
    expect(micErrorStatus(err("NotFoundError"))).toBe("unavailable");
    expect(micErrorStatus(err("AbortError"))).toBe("error");
    expect(micErrorStatus("weird")).toBe("error");
  });
});
