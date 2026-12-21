import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { CallStatus } from "@/lib/call-session";

import { ORB_STATES, Orb, type OrbState } from "./orb";

// Compile-time: the orb draws exactly the call-session statuses (tsc fails otherwise).
type Same<A, B> = [A] extends [B] ? ([B] extends [A] ? true : false) : false;
const statesMatch: Same<OrbState, CallStatus> = true;

const render = (el: React.ReactElement) => renderToStaticMarkup(el);

describe("Orb", () => {
  it("lists each state once", () => {
    expect(statesMatch).toBe(true);
    expect(new Set(ORB_STATES).size).toBe(ORB_STATES.length);
  });

  it("is decorative and exposes its state", () => {
    const html = render(<Orb state="thinking" />);
    expect(html).toContain('aria-hidden="true"');
    expect(html).toContain('data-state="thinking"');
  });

  it("maps trust to warmth and clamps it", () => {
    expect(render(<Orb state="idle" trust={39} />)).toContain("--orb-warmth:39%");
    expect(render(<Orb state="idle" trust={140} />)).toContain("--orb-warmth:100%");
    expect(render(<Orb state="idle" trust={-5} />)).toContain("--orb-warmth:0%");
    expect(render(<Orb state="idle" trust={null} />)).toContain("--orb-warmth:0%");
  });

  it("uses the input level only while listening and the output level only while speaking", () => {
    const listening = render(<Orb state="listening" inputLevel={0.5} outputLevel={0.9} />);
    expect(listening).toContain("--orb-level:0.5");
    expect(listening).toContain('data-level="live"');

    expect(render(<Orb state="speaking" inputLevel={0.5} outputLevel={2} />)).toContain(
      "--orb-level:1",
    );

    const thinking = render(<Orb state="thinking" inputLevel={0.5} />);
    expect(thinking).not.toContain("--orb-level");
    expect(thinking).toContain('data-level="simulated"');
  });

  it("simulates the level when none is given", () => {
    expect(render(<Orb state="speaking" />)).toContain('data-level="simulated"');
    expect(render(<Orb state="listening" inputLevel={Number.NaN} />)).toContain("--orb-level:0");
  });
});
