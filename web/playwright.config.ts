// End-to-end suite (T14, issue #33). Runs a production build in mock mode (NEXT_PUBLIC_MOCK=1),
// which replays contracts/examples/sse-stream.ndjson, so no Meena server or Twilio call is needed.
// One project per QA viewport (docs/04 §9) in light and dark.
import { defineConfig, type Project } from "@playwright/test";

const PORT = Number(process.env.E2E_PORT ?? 3100);
const BASE_URL = `http://127.0.0.1:${PORT}`;

const VIEWPORTS = {
  desktop: { width: 1440, height: 900 },
  tablet: { width: 768, height: 1024 },
  mobile: { width: 390, height: 844 },
} as const;

const projects: Project[] = Object.entries(VIEWPORTS).flatMap(([name, viewport]) =>
  (["light", "dark"] as const).map((colorScheme) => ({
    name: `${name}-${colorScheme}`,
    use: {
      browserName: "chromium" as const,
      viewport,
      colorScheme,
      ...(name === "mobile" ? { isMobile: true, hasTouch: true, deviceScaleFactor: 3 } : {}),
    },
  })),
);

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.spec.ts",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: BASE_URL,
    trace: "retain-on-failure",
    reducedMotion: "reduce",
  },
  projects,
  webServer: {
    // Builds mock mode into .next; the next `pnpm build` replaces it with a normal build.
    command: `pnpm exec next build && pnpm exec next start -H 127.0.0.1 -p ${PORT}`,
    env: { NEXT_PUBLIC_MOCK: "1" },
    url: BASE_URL,
    reuseExistingServer: !process.env.CI,
    timeout: 240_000,
    stdout: "ignore",
  },
});
