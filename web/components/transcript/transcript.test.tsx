import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { MeenaTurn, Turn, UserTurn } from "@/lib/call-session";

import { formatSeconds } from "./latency-chip";
import { cutPoint, Transcript } from "./transcript";

const user = (idx: number, text: string, lang = "en-IN"): UserTurn => ({
  role: "user",
  idx,
  text,
  lang,
  tags: [],
  factChecks: [],
});
const meena = (idx: number, text: string, extra: Partial<MeenaTurn> = {}): MeenaTurn => ({
  role: "meena",
  idx,
  text,
  status: "complete",
  latencyMs: null,
  fillerUsed: false,
  ...extra,
});
const render = (turns: Turn[], lang: string | null = "en-IN") =>
  renderToStaticMarkup(<Transcript turns={turns} lang={lang} />);

describe("formatSeconds", () => {
  it("shows one decimal in seconds", () => {
    expect(formatSeconds(820)).toBe("0.8 s");
    expect(formatSeconds(912)).toBe("0.9 s");
    expect(formatSeconds(-5)).toBe("0.0 s");
  });
});

describe("cutPoint", () => {
  it("keeps the last words with a leading ellipsis", () => {
    expect(cutPoint("He had fever last time he")).toBe("…fever last time he");
    expect(cutPoint("He had")).toBe("He had");
    expect(cutPoint("  ")).toBe("");
  });
});

describe("Transcript", () => {
  it("is a polite live region that does not take focus", () => {
    const html = render([user(1, "Hello")]);
    expect(html).toContain('aria-live="polite"');
    expect(html).not.toContain("autofocus");
    expect(html).not.toMatch(/tabindex="0"/i);
  });

  it("labels speakers in text and sets lang per line", () => {
    const html = render([user(1, "నమస్తే", "te-IN"), meena(2, "Hmm.")], "en-IN");
    expect(html).toContain(">You<");
    expect(html).toContain(">Meena<");
    expect(html).toContain('lang="te-IN"');
    expect(html).toContain('lang="en-IN"');
  });

  it("shows the latency chip as server response time", () => {
    const html = render([meena(2, "He had fever last time.", { latencyMs: 820 })]);
    expect(html).toContain("0.8 s");
    expect(html).toContain("server response time");
  });

  it("truncates an interrupted bubble and adds the ✂ marker", () => {
    const html = render([meena(2, "He had fever last time he", { status: "interrupted" })]);
    expect(html).toContain("He had fever last time he<span aria-hidden=\"true\">…</span>");
    expect(html).toContain("✂");
    expect(html).toContain("You cut in at “…fever last time he”");
  });

  it("marks a streaming bubble busy and skips user turns without text yet", () => {
    const html = render([user(1, ""), meena(2, "He had", { status: "streaming" })]);
    expect(html).toContain('aria-busy="true"');
    expect(html).not.toContain(">You<");
  });

  it("shows an empty state", () => {
    expect(render([])).toContain("The conversation shows here as you talk.");
  });
});
