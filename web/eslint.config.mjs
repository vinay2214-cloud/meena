import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    // Playwright output.
    "test-results/**",
    "playwright-report/**",
    "blob-report/**",
    // Generated from contracts/ by scripts/gen-contracts.mjs; checked by `pnpm check:contracts`.
    "lib/contracts/generated/**",
    // macOS AppleDouble files created on exFAT/FAT volumes (binary, not source).
    "**/._*",
  ]),
]);

export default eslintConfig;
