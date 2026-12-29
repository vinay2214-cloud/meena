import AxeBuilder from "@axe-core/playwright";
import { expect, test as base, type Page, type TestInfo } from "@playwright/test";

/** Issue #33: WCAG 2.0 A/AA, 2.1 AA and 2.2 AA. */
export const AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"];

/**
 * Fails the test on any axe violation and attaches a full-page screenshot, so the HTML report
 * holds the 3 viewports × light/dark set for visual review (docs/04 §9).
 */
export async function checkA11y(page: Page, testInfo: TestInfo, state: string) {
  await testInfo.attach(`${state}.png`, {
    body: await page.screenshot({ fullPage: true, animations: "disabled" }),
    contentType: "image/png",
  });
  const { violations } = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze();
  const summary = violations.map((v) => ({
    id: v.id,
    impact: v.impact,
    help: v.help,
    targets: v.nodes.map((n) => n.target.join(" ")),
  }));
  expect(summary, `axe violations in state "${state}"`).toEqual([]);
}

/**
 * Routes the nav or console already links to but that are not built yet. Next.js prefetches
 * them and logs a 404. Remove each entry in the PR that adds the page.
 */
const NOT_BUILT_YET = [
  "/memory", // T9
  "/text", // T12
  "/report/", // T8
];

const isNotBuiltYet = (url: string) => {
  const { pathname } = new URL(url);
  return NOT_BUILT_YET.some((p) => (p.endsWith("/") ? pathname.startsWith(p) : pathname === p));
};

/** Collects console errors and uncaught exceptions; each test asserts there are none. */
export const test = base.extend<{ pageErrors: string[] }>({
  pageErrors: async ({ page }, provide) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));
    page.on("console", (msg) => {
      if (msg.type() !== "error") return;
      const url = msg.location().url;
      if (url && msg.text().includes("404") && isNotBuiltYet(url)) return;
      errors.push(`${msg.text()}${url ? ` (${url})` : ""}`);
    });
    await provide(errors);
  },
});

export { expect };

/** next-themes applies the class after hydration; wait for it so dark scans are really dark. */
export async function waitForTheme(page: Page, testInfo: TestInfo) {
  const dark = testInfo.project.use.colorScheme === "dark";
  await expect(page.locator("html")).toHaveClass(dark ? /\bdark\b/ : /\blight\b/);
}
