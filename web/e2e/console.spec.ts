// The judge console in mock mode: idle, consent dialog, in call and ended (issue #33 states).
// The mock replays contracts/examples/sse-stream.ndjson; the Playwright clock skips its 1 s gaps.
import { checkA11y, expect, test, waitForTheme } from "./fixtures";

test("console states pass axe and follow the mock call to its end", async ({ page, pageErrors }, testInfo) => {
  await page.clock.install();
  await page.goto("/");
  await waitForTheme(page, testInfo);

  const state = page.locator("#call-state");
  await expect(state).toHaveText("Ready");
  const call = page.getByRole("button", { name: "Call Meena" });
  await expect(call).toBeDisabled();
  await checkA11y(page, testInfo, "idle");

  await page.getByRole("checkbox", { name: /I understand Meena is an AI character/ }).check();
  await call.click();
  const dialog = page.getByRole("dialog", { name: "Before you call Meena" });
  await expect(dialog).toBeVisible();
  await checkA11y(page, testInfo, "consent-dialog");

  await dialog.getByRole("button", { name: "Start call" }).click();
  await expect(dialog).toBeHidden();
  await expect(state).toBeFocused();

  // Fixture t+8 s: Meena's first words are streaming in.
  await page.clock.runFor(8_500);
  await expect(state).toHaveText(/Meena is speaking/);
  await expect(page.getByText("He had fever last time.")).toBeVisible();
  await expect(page.getByRole("button", { name: /End/ }).first()).toBeVisible();
  await checkA11y(page, testInfo, "in-call");

  // Fixture t+12 s: call.completed with a report_url.
  await page.clock.runFor(5_000);
  await expect(state).toHaveText(/Call ended/);
  await expect(page.getByRole("link", { name: "View report" })).toHaveAttribute("href", "/report/demo-0001");
  await checkA11y(page, testInfo, "ended");

  await page.getByRole("button", { name: "Call again" }).click();
  await expect(state).toHaveText("Ready");
  await expect(state).toBeFocused();

  expect(pageErrors).toEqual([]);
});

test("the consent dialog closes with Escape and returns focus to the call button", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("checkbox", { name: /I understand Meena is an AI character/ }).check();
  const call = page.getByRole("button", { name: "Call Meena" });
  await call.click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(call).toBeFocused();
});
