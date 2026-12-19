#!/usr/bin/env node
// Checks WCAG 2.2 contrast for the colour pairs the UI actually uses.
// Reads hex values from styles/tokens.css so the check always matches the shipped tokens.
// Text pairs need 4.5:1 (SC 1.4.3). Control outlines and focus rings need 3:1 (SC 1.4.11).
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(
  fileURLToPath(new URL("../styles/tokens.css", import.meta.url)),
  "utf8",
);

function readBlock(selector) {
  const tokens = {};
  const re = new RegExp(`(?:^|\\n)${selector.replace(".", "\\.")}\\s*\\{([^}]*)\\}`, "g");
  for (const [, body] of css.matchAll(re)) {
    for (const [, name, hex] of body.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)) {
      tokens[name] = hex;
    }
  }
  return tokens;
}

const light = readBlock(":root");
const themes = { light, dark: { ...light, ...readBlock(".dark") } };

function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function ratio(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const TEXT = 4.5;
const UI = 3;
const pairs = [
  ...["text", "muted", "primary", "danger"].flatMap((fg) =>
    ["bg", "surface", "surface-2"].map((bg) => [fg, bg, TEXT]),
  ),
  ["success", "bg", TEXT],
  ["success", "surface", TEXT],
  ["on-primary", "primary", TEXT],
  ["on-accent", "accent", TEXT],
  ["on-danger", "danger", TEXT],
  ["control-border", "bg", UI],
  ["control-border", "surface", UI],
  ["primary", "bg", UI], // focus ring
];

let failures = 0;
for (const [theme, tokens] of Object.entries(themes)) {
  console.log(`\n${theme}`);
  for (const [fg, bg, min] of pairs) {
    if (!tokens[fg] || !tokens[bg]) {
      console.log(`  MISSING  --${fg} on --${bg}`);
      failures++;
      continue;
    }
    const r = ratio(tokens[fg], tokens[bg]);
    const ok = r >= min;
    if (!ok) failures++;
    console.log(
      `  ${ok ? "ok  " : "FAIL"}  ${r.toFixed(2).padStart(5)}:1 (min ${min})  --${fg} on --${bg}`,
    );
  }
}

if (failures) {
  console.error(`\n${failures} contrast check(s) failed.`);
  process.exit(1);
}
console.log("\nAll contrast checks passed.");
