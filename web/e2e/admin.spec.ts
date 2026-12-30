// /admin in mock mode: lib/mock-admin.ts serves contracts/examples/admin-status.example.json.
import { checkA11y, expect, test, waitForTheme } from "./fixtures";

test("admin: token gate, status panels, kill switch with confirm", async ({ page, pageErrors }, testInfo) => {
  await page.goto("/admin");
  await waitForTheme(page, testInfo);
  await checkA11y(page, testInfo, "admin-token");
  await page.getByLabel("Admin token").fill("mock-admin");
  await page.getByRole("button", { name: "Open" }).click();

  await expect(page.getByText("$3.42 of $10.00 this month")).toBeVisible();
  await expect(page.getByText("820 ms")).toBeVisible();
  await expect(page.getByText("Off: calls and chats are allowed.")).toBeVisible();
  await checkA11y(page, testInfo, "admin-ready");

  await page.getByRole("button", { name: "Turn kill switch on" }).click();
  const dialog = page.getByRole("dialog", { name: "Turn the kill switch on?" });
  await expect(dialog).toBeVisible();
  await checkA11y(page, testInfo, "admin-kill-confirm");
  await dialog.getByRole("button", { name: "Turn on" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText("On: new calls and chats are refused.")).toBeVisible();
  expect(pageErrors).toEqual([]);
});

test("admin: a wrong token shows the normal 404 page", async ({ page }) => {
  await page.goto("/admin");
  await page.getByLabel("Admin token").fill("wrong");
  await page.getByRole("button", { name: "Open" }).click();
  await expect(page.getByRole("heading", { name: "I couldn't find that page" })).toBeVisible();
});
