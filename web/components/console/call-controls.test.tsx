import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

const allOn = { mute: true, pause: true, end: true };

afterEach(() => {
  vi.resetModules();
  vi.doUnmock("@/lib/launch");
});

async function render(live: boolean, onPause?: () => void) {
  vi.doMock("@/lib/launch", () => ({ FEATURES_LIVE: live }));
  const { CallControls } = await import("./call-controls");
  return renderToStaticMarkup(
    <CallControls controls={allOn} muted={false} onMute={() => {}} onPause={onPause} onEnd={() => {}} />,
  );
}

describe("CallControls Pause (#32)", () => {
  it("is hidden while features are not live, even with a handler", async () => {
    const html = await render(false, () => {});
    expect(html).not.toContain("Pause");
    expect(html).toContain("Mute");
    expect(html).toContain("End");
  });

  it("is hidden without a pause handler, even when live", async () => {
    expect(await render(true)).not.toContain("Pause");
  });

  it("shows when live with a handler, and no control relies on a tooltip", async () => {
    const html = await render(true, () => {});
    expect(html).toContain("Pause");
    expect(html).not.toContain("title=");
  });
});
