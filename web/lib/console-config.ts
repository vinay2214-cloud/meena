// Console options until the server's GET /api/config (docs/05 §1) is wired in T7.
// Scenario names follow content/scenarios/*.yaml.

export interface ScenarioOption {
  id: string;
  name: string;
  summary: string;
}

export const SCENARIOS: readonly ScenarioOption[] = [
  { id: "S1", name: "Fever fear", summary: "Her son had a fever after the last shot." },
  { id: "S2", name: "Husband says wait", summary: "She can't decide without her husband." },
  { id: "S3", name: "Informed refusal", summary: "She has decided to say no this time." },
];

export interface LanguageOption {
  code: string;
  label: string;
}

// Hindi and Telugu stay off until the G1 benchmark passes (FEATURE_LANG_HI / FEATURE_LANG_TE).
export const LANGUAGES: readonly LanguageOption[] = [{ code: "en-IN", label: "English" }];

/** E.164 number for "dial instead". Null while the number awaits identity verification. */
export const PHONE_NUMBER: string | null = null;

/** Matches MAX_CALL_SECONDS in .env.example. */
export const MAX_CALL_SECONDS = 240;
