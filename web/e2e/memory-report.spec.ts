// /memory and /report in mock mode, serving contracts/examples/memory.example.json and
// report.example.json, at every project (3 widths × light/dark).
import { checkA11y, expect, test, waitForTheme } from "./fixtures";

test("memory: full view, Forget me dialog, then the empty state", async ({ page, pageErrors }, testInfo) => {
  await page.goto("/memory");
  await waitForTheme(page, testInfo);
  await expect(page.getByText("Trust across calls")).toBeVisible();
  await checkA11y(page, testInfo, "memory-full");

  await page.getByRole("button", { name: "Forget me" }).click();
  const dialog = page.getByRole("dialog", { name: "Forget everything about you?" });
  await expect(dialog).toBeVisible();
  await checkA11y(page, testInfo, "memory-forget-dialog");
  await dialog.getByRole("button", { name: "Forget me" }).click();
  await expect(page.getByText("Meena doesn't remember anything about you yet.")).toBeFocused();
  await checkA11y(page, testInfo, "memory-empty");
  expect(pageErrors).toEqual([]);
});

test("report: every section, and a citation jumps to its turn", async ({ page, pageErrors }, testInfo) => {
  await page.goto("/report/demo-0001");
  await waitForTheme(page, testInfo);
  await expect(page.getByRole("heading", { level: 1, name: "Decided to wait for now" })).toBeVisible();
  await checkA11y(page, testInfo, "report");

  await page.getByRole("link", { name: "Turn 5", exact: true }).click();
  await expect(page).toHaveURL(/#turn-5$/);
  await expect(page.locator("#turn-5")).toBeInViewport();
  expect(pageErrors).toEqual([]);
});

test("report: an unknown id is the normal 404 page", async ({ page }) => {
  await page.goto("/report/nope");
  await expect(page.getByRole("heading", { name: "I couldn't find that page" })).toBeVisible();
});
