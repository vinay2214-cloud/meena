// The text twin in mock mode: contracts/examples/text-chat.example.ndjson answers each frame.
import { checkA11y, expect, test, waitForTheme } from "./fixtures";

test("text practice: consent, a reply, a non-fatal error, then the report link", async ({ page, pageErrors }, testInfo) => {
  await page.goto("/text");
  await waitForTheme(page, testInfo);
  const start = page.getByRole("button", { name: "Start text practice" });
  await expect(start).toBeDisabled();
  await checkA11y(page, testInfo, "text-idle");

  await page.getByRole("checkbox", { name: /I understand Meena is an AI character/ }).check();
  await start.click();
  await expect(page.getByText("This is a practice line. Meena is an AI character")).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "Listening…" })).toBeVisible();

  const reply = page.getByRole("textbox", { name: "Your reply" });
  await reply.fill("Can you tell me what worried you?");
  await reply.press("Enter");
  await expect(page.getByText("Can you tell me what worried you?")).toBeVisible();
  await expect(page.getByText("He had fever last time.")).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "That message could not be read." })).toBeVisible();
  await checkA11y(page, testInfo, "text-in-chat");

  await page.getByRole("button", { name: "End", exact: true }).click();
  await expect(page.getByRole("link", { name: "View report" })).toHaveAttribute(
    "href",
    "/report/txt_00000000000000000000000000000000",
  );
  // View report appears under the cursor; scan the resting state like the other checkpoints.
  // (Hovered, the shared primary button's bg-primary/80 is below AA in light mode: see the PR.)
  await page.mouse.move(0, 0);
  await checkA11y(page, testInfo, "text-ended");
  expect(pageErrors).toEqual([]);
});
