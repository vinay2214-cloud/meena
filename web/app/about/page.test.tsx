import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import AboutPage from "./page";

/** The Planned badge (or not) right after each Twilio product name. */
function plannedByProduct(html: string): Record<string, boolean> {
  const out: Record<string, boolean> = {};
  for (const [, dt] of html.matchAll(/<dt[^>]*>(.*?)<\/dt>/g)) {
    out[dt!.replace(/<[^>]+>.*$/, "").trim()] = dt!.includes("Planned");
  }
  return out;
}

describe("About: Twilio products", () => {
  it("marks the browser call as built and the phone line as planned (live test, 30 Dec)", () => {
    expect(plannedByProduct(renderToStaticMarkup(<AboutPage />))).toEqual({
      "Programmable Voice": true,
      "Voice JavaScript SDK": false,
      ConversationRelay: true,
      Messaging: true,
    });
  });
});
