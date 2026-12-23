import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { voiceTokenSchema } from "@/lib/contracts/generated/voice-token";
import { matchesSchema } from "@/lib/contracts/validate";

const read = (path: string) =>
  JSON.parse(readFileSync(fileURLToPath(new URL(`../../../contracts/${path}`, import.meta.url)), "utf8"));

describe("generated voice-token contract", () => {
  it("matches the schema file", () => {
    expect(voiceTokenSchema).toEqual(read("voice-token.schema.json"));
  });

  it("accepts contracts/examples/voice-token.example.json", () => {
    expect(matchesSchema(voiceTokenSchema, read("examples/voice-token.example.json"))).toBe(true);
  });
});
