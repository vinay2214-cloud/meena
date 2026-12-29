// Smoke test per route (docs/07 §"Web"): it renders its heading with no console errors.
import { checkA11y, expect, test, waitForTheme } from "./fixtures";

const ROUTES = [
  { path: "/", heading: "Rehearse the hard immunisation conversation" },
  { path: "/about", heading: /./ },
  { path: "/dev/orb", heading: "Orb states" },
  { path: "/no-such-page", heading: "I couldn't find that page" },
];

for (const { path, heading } of ROUTES) {
  test(`${path} renders without console errors`, async ({ page, pageErrors }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
    await expect(page.getByRole("navigation").first()).toBeVisible();
    expect(pageErrors.filter((e) => !(path === "/no-such-page" && /404/.test(e)))).toEqual([]);
  });
}

test("/about passes axe", async ({ page, pageErrors }, testInfo) => {
  await page.goto("/about");
  await waitForTheme(page, testInfo);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await checkA11y(page, testInfo, "about");
  expect(pageErrors).toEqual([]);
});
