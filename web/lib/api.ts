// Typed fetch for the Meena server (docs/05-API-AND-DATA-CONTRACTS.md §1, §6).
// Every failure becomes an ApiError with a plain-language message; raw server text is never shown.
import { browserIdHeaders, rememberBrowserId } from "@/lib/browser-id";
import { API_BASE } from "@/lib/config";
import { voiceTokenSchema, type VoiceToken } from "@/lib/contracts/generated/voice-token";
import { matchesSchema } from "@/lib/contracts/validate";

export type ApiErrorCode =
  | "KILL_SWITCH"
  | "RATE_LIMITED"
  | "BUDGET_EXHAUSTED"
  | "INVALID_SIGNATURE"
  | "TOKEN_EXPIRED"
  | "NOT_FOUND"
  | "LLM_UNAVAILABLE"
  | "INTERNAL"
  | "NETWORK"
  | "BAD_RESPONSE";

const MESSAGES: Record<ApiErrorCode, string> = {
  KILL_SWITCH: "The demo is resting. Use the text version for now.",
  BUDGET_EXHAUSTED: "The demo is resting. Use the text version for now.",
  RATE_LIMITED: "You've reached the practice limit for now. Try the text version.",
  TOKEN_EXPIRED: "The session timed out. Start the call again.",
  NOT_FOUND: "I couldn't find that call.",
  LLM_UNAVAILABLE: "Meena can't answer right now. Try again in a minute or use the text version.",
  INVALID_SIGNATURE: "I couldn't reach the line. Try again or use the text version.",
  INTERNAL: "I couldn't reach the line. Try again or use the text version.",
  NETWORK: "I couldn't reach the line. Check your connection and try again.",
  BAD_RESPONSE: "I couldn't reach the line. Try again or use the text version.",
};

/** Codes that mean "the demo is unavailable", shown as the `busy` state with a text-twin link. */
export const BUSY_CODES: ReadonlySet<ApiErrorCode> = new Set([
  "KILL_SWITCH",
  "BUDGET_EXHAUSTED",
  "RATE_LIMITED",
]);

export class ApiError extends Error {
  readonly code: ApiErrorCode;
  readonly status: number | null;
  constructor(code: ApiErrorCode, status: number | null) {
    super(MESSAGES[code]);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
  get isBusy(): boolean {
    return BUSY_CODES.has(this.code);
  }
}

function codeFrom(status: number, body: unknown): ApiErrorCode {
  const code =
    typeof body === "object" && body !== null && "error" in body
      ? (body as { error?: { code?: unknown } }).error?.code
      : undefined;
  if (typeof code === "string" && code in MESSAGES) return code as ApiErrorCode;
  if (status === 404) return "NOT_FOUND";
  if (status === 429) return "RATE_LIMITED";
  // 503 without a known code: the demo is switched off (kill switch or budget).
  if (status === 503) return "KILL_SWITCH";
  return "INTERNAL";
}

export interface ApiRequest<T> {
  method?: "GET" | "POST" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  /** Validates the JSON body. Return null when it does not match. */
  parse?: (json: unknown) => T | null;
  fetchImpl?: typeof fetch;
}

export async function apiFetch<T = void>(path: string, req: ApiRequest<T> = {}): Promise<T> {
  const { method = "GET", body, headers = {}, signal, parse, fetchImpl = fetch } = req;
  let res: Response;
  try {
    res = await fetchImpl(`${API_BASE}${path}`, {
      method,
      signal,
      // No cross-origin credentials: the server's CORS allowlist is GET-only without
      // credentials (issue #17). Cookies still flow if web and API share one origin.
      credentials: "same-origin",
      headers: {
        Accept: "application/json",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new ApiError("NETWORK", null);
  }

  const json: unknown = await res.json().catch(() => undefined);
  if (!res.ok) throw new ApiError(codeFrom(res.status, json), res.status);
  if (!parse) return undefined as T;
  const value = parse(json);
  if (value === null) throw new ApiError("BAD_RESPONSE", res.status);
  return value;
}

// ---- endpoints with documented response shapes --------------------------------------------

export type { VoiceToken };

/** Validates the token body against contracts/voice-token.schema.json. */
function parseVoiceToken(json: unknown): VoiceToken | null {
  return matchesSchema(voiceTokenSchema, json) ? (json as VoiceToken) : null;
}

/**
 * GET /api/voice/token. Callers must not retry in a loop (rate-limited). Sends the stored
 * browser ID and stores the one returned, so Meena remembers this browser (docs/05 §1).
 */
export async function getVoiceToken(signal?: AbortSignal, fetchImpl?: typeof fetch): Promise<VoiceToken> {
  const token = await apiFetch("/api/voice/token", {
    signal,
    headers: browserIdHeaders(),
    parse: parseVoiceToken,
    fetchImpl,
  });
  rememberBrowserId(token.browser_id);
  return token;
}
