import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(() => {
  vi.resetModules();
  vi.doUnmock("@/lib/launch");
});

async function load(live: boolean) {
  vi.doMock("@/lib/launch", () => ({ FEATURES_LIVE: live }));
  return (await import("./planned-badge")).Planned;
}

describe("Planned", () => {
  it("shows while features are not live", async () => {
    const Planned = await load(false);
    expect(renderToStaticMarkup(<Planned />)).toContain("Planned");
    expect(renderToStaticMarkup(<Planned when={false} />)).toBe("");
  });

  it("disappears once FEATURES_LIVE is flipped", async () => {
    const Planned = await load(true);
    expect(renderToStaticMarkup(<Planned />)).toBe("");
  });
});
