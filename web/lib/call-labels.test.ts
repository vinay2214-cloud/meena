import { describe, expect, it } from "vitest";

import { shortcutAction } from "@/components/console/call-controls";
import { controlsFor, formatClock, isActive, stateLabel } from "@/lib/call-labels";

describe("stateLabel", () => {
  it("uses the spec labels", () => {
    expect(stateLabel("idle")).toBe("Ready");
    expect(stateLabel("disclosure")).toBe("Practice line. Meena is an AI character.");
    expect(stateLabel("interrupted")).toBe("You cut in");
  });

  it("prefers the session message for error and busy only", () => {
    expect(stateLabel("error", "The line dropped.")).toBe("The line dropped.");
    expect(stateLabel("busy", "Resting.")).toBe("Resting.");
    expect(stateLabel("listening", "ignored")).toBe("Listening…");
    expect(stateLabel("error")).toMatch(/text version/);
  });
});

describe("controlsFor", () => {
  it("matches the spec table", () => {
    expect(controlsFor("idle")).toEqual({ mute: false, pause: false, end: false });
    expect(controlsFor("connecting")).toEqual({ mute: false, pause: false, end: true });
    expect(controlsFor("disclosure")).toEqual({ mute: false, pause: true, end: true });
    expect(controlsFor("speaking")).toEqual({ mute: true, pause: true, end: true });
    expect(controlsFor("paused")).toEqual({ mute: false, pause: false, end: true });
    for (const s of ["ended", "error", "busy"] as const) expect(isActive(s)).toBe(false);
  });
});

describe("formatClock", () => {
  it("formats mm:ss and never goes negative", () => {
    expect(formatClock(135)).toBe("02:15");
    expect(formatClock(240)).toBe("04:00");
    expect(formatClock(-3)).toBe("00:00");
  });
});

describe("shortcutAction", () => {
  const key = (k: string, extra: Partial<Parameters<typeof shortcutAction>[0]> = {}) =>
    shortcutAction({
      key: k,
      altKey: false,
      ctrlKey: false,
      metaKey: false,
      defaultPrevented: false,
      target: null,
      ...extra,
    });

  it("maps M, P and Esc", () => {
    expect(key("m")).toBe("mute");
    expect(key("M")).toBe("mute");
    expect(key("p")).toBe("pause");
    expect(key("Escape")).toBe("end");
    expect(key("x")).toBeNull();
  });

  it("ignores modifiers, handled events and typing in form fields", () => {
    expect(key("m", { metaKey: true })).toBeNull();
    expect(key("m", { defaultPrevented: true })).toBeNull();
    const field = { tagName: "SELECT", isContentEditable: false } as unknown as EventTarget;
    expect(key("m", { target: field })).toBeNull();
  });
});
