// Returning-browser ID (docs/05 §1 "Returning browser"). The server signs a random ID and returns
// it as `browser_id` in the voice token and text session. The browser keeps it in localStorage
// and sends it as the X-Browser-Id header, never in a URL, and removes it after "Forget me".
//
// The header is only sent once an ID is stored, and the server only issues one from S9, when it
// also allows the header in CORS. Until then no request changes.
import { voiceTokenSchema } from "@/lib/contracts/generated/voice-token";

export const BROWSER_ID_KEY = "meena.browser_id";
export const BROWSER_ID_HEADER = "X-Browser-Id";

const PATTERN = new RegExp(voiceTokenSchema.properties.browser_id.pattern);

export const isBrowserId = (v: unknown): v is string => typeof v === "string" && PATTERN.test(v);

type KeyValueStore = Pick<Storage, "getItem" | "setItem" | "removeItem">;

/** localStorage, or null on the server or where storage is blocked (private mode, policies). */
function defaultStore(): KeyValueStore | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

export function readBrowserId(store = defaultStore()): string | null {
  try {
    const v = store?.getItem(BROWSER_ID_KEY) ?? null;
    return isBrowserId(v) ? v : null;
  } catch {
    return null;
  }
}

/** Stores the ID the server returned whenever it differs (a replaced or first ID). */
export function rememberBrowserId(id: unknown, store = defaultStore()): void {
  if (!isBrowserId(id) || readBrowserId(store) === id) return;
  try {
    store?.setItem(BROWSER_ID_KEY, id);
  } catch {
    // Storage full or blocked: Meena just won't remember this browser.
  }
}

export function forgetBrowserId(store = defaultStore()): void {
  try {
    store?.removeItem(BROWSER_ID_KEY);
  } catch {
    // Nothing stored that we can reach.
  }
}

/** `{ "X-Browser-Id": id }` when one is stored, else `{}`. */
export function browserIdHeaders(store = defaultStore()): Record<string, string> {
  const id = readBrowserId(store);
  return id ? { [BROWSER_ID_HEADER]: id } : {};
}
