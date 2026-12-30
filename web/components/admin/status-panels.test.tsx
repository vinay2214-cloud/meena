import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { MOCK_STATUS } from "@/lib/mock-admin";
import { HealthCard, KillSwitchCard, LatencyCard } from "./status-panels";

const noop = async () => {};

describe("admin panels", () => {
  it("kill switch: states the effect, and offers no toggle when locked", () => {
    expect(renderToStaticMarkup(<KillSwitchCard sw={{ on: false, locked: false }} onSet={noop} />)).toContain(
      "Turn kill switch on",
    );
    const locked = renderToStaticMarkup(<KillSwitchCard sw={{ on: true, locked: true }} onSet={noop} />);
    expect(locked).toContain("On: new calls and chats are refused.");
    expect(locked).toContain("Locked on by the server");
    expect(locked).not.toContain("Turn kill switch");
  });

  it("latency: p50/p95 in ms, or a plain line when there were no turns", () => {
    const out = renderToStaticMarkup(<LatencyCard latency={MOCK_STATUS.latency} />);
    expect(out).toContain("820 ms");
    expect(out).toContain("1460 ms");
    expect(renderToStaticMarkup(<LatencyCard latency={{ turns: 0, p50_ms: null, p95_ms: null }} />)).toContain(
      "No Meena turns in the last 24 hours.",
    );
  });

  it("health: a word for each check, not colour alone", () => {
    const out = renderToStaticMarkup(<HealthCard health={{ db: "ok", llm: "error", twilio: "ok" }} />);
    expect(out.match(/>OK</g)).toHaveLength(2);
    expect(out).toContain(">Error<");
  });
});
