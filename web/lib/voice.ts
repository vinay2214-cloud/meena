// Browser calling with the Twilio Voice JS SDK (T7). The token's VoiceGrant points at our TwiML App,
// so connect() takes no destination: the browser can only call Meena (golden rule 3).
// The token is held in a local variable only. It is never logged, stored or put in state.
import { ApiError, getVoiceToken, type VoiceToken } from "@/lib/api";

export type VoiceState = "idle" | "connecting" | "in-call" | "ended" | "error" | "busy";

/** The parts of the SDK we use, so tests can pass a fake. */
export interface CallLike {
  /** Empty until "accept". For outgoing calls the SDK spells the key CallSID. */
  readonly parameters: Record<string, string>;
  on(event: "accept" | "disconnect" | "cancel" | "reject", fn: () => void): unknown;
  on(event: "error", fn: (err: unknown) => void): unknown;
  on(event: "volume", fn: (input: number, output: number) => void): unknown;
  disconnect(): void;
  mute(shouldMute?: boolean): void;
}
export interface DeviceLike {
  on(event: "error", fn: (err: unknown) => void): unknown;
  connect(options: { params: Record<string, string> }): Promise<CallLike>;
  destroy(): void;
}
export type DeviceFactory = (token: string) => Promise<DeviceLike>;

const LINE = "I couldn't reach the line. Try again or use the text version.";
const TWILIO_MESSAGES: Record<number, string> = {
  31401: "The microphone is blocked. Allow it in your browser's site settings, then try again.",
  31402: "I couldn't find a microphone. Plug one in, or use the text version.",
  20104: "The session timed out. Start the call again.",
};

/** Plain-language message for any failure; never the raw error text. */
export function voiceErrorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  const code = typeof err === "object" && err !== null && "code" in err ? Number((err as { code: unknown }).code) : NaN;
  if (TWILIO_MESSAGES[code]) return TWILIO_MESSAGES[code];
  if (err instanceof DOMException && err.name === "NotAllowedError") return TWILIO_MESSAGES[31401];
  return LINE;
}

/** Loads the SDK only when a real call starts, so mock mode and page load never fetch it. */
export const twilioDevice: DeviceFactory = async (token) => {
  const { Device } = await import("@twilio/voice-sdk");
  // Pin the SDK's own logging to errors: debug levels print signalling payloads.
  return new Device(token, { logLevel: "error", closeProtection: true }) as unknown as DeviceLike;
};

const CALL_SID = /^CA[0-9a-f]{32}$/;

/** The answered call's CallSid, or null if missing or malformed. */
export function callSidOf(call: Pick<CallLike, "parameters">): string | null {
  const sid = call.parameters?.CallSID ?? call.parameters?.CallSid ?? null;
  return sid && CALL_SID.test(sid) ? sid : null;
}

export interface VoiceCallOptions {
  /** Custom parameters for the TwiML App (scenario, lang). Never a phone number. */
  params: Record<string, string>;
  onState: (state: VoiceState, message?: string) => void;
  onVolume?: (input: number, output: number) => void;
  /** After "accept": the CallSid and stream_key that open /sse/calls/{CallSid}?key=…. */
  onStream?: (callSid: string, streamKey: string) => void;
  getToken?: (signal?: AbortSignal) => Promise<VoiceToken>;
  createDevice?: DeviceFactory;
}

export interface VoiceCallHandle {
  hangup(): void;
  mute(muted: boolean): void;
}

/**
 * Fetches a token, creates a Device and places the call to the TwiML App. Called only after the
 * consent dialog is accepted; the SDK asks for the microphone inside connect().
 */
export function startVoiceCall({
  params,
  onState,
  onVolume,
  onStream,
  getToken = getVoiceToken,
  createDevice = twilioDevice,
}: VoiceCallOptions): VoiceCallHandle {
  const abort = new AbortController();
  let device: DeviceLike | null = null;
  let call: CallLike | null = null;
  let done = false;

  const finish = (state: VoiceState, message?: string) => {
    if (done) return;
    done = true;
    abort.abort();
    device?.destroy();
    device = null;
    call = null;
    onState(state, message);
  };
  const fail = (err: unknown) =>
    finish(err instanceof ApiError && err.isBusy ? "busy" : "error", voiceErrorMessage(err));

  onState("connecting");
  void (async () => {
    try {
      // stream_key is optional until the server sends it (S2b).
      const { token, stream_key: streamKey } = await getToken(abort.signal);
      if (done) return;
      device = await createDevice(token);
      if (done) return device.destroy();
      device.on("error", fail);
      const c = await device.connect({ params });
      if (done) return c.disconnect();
      call = c;
      c.on("accept", () => {
        if (done) return;
        onState("in-call");
        const sid = callSidOf(c);
        if (sid && streamKey && onStream) onStream(sid, streamKey);
      });
      c.on("disconnect", () => finish("ended"));
      c.on("cancel", () => finish("ended"));
      c.on("reject", () => finish("ended"));
      c.on("error", fail);
      if (onVolume) c.on("volume", onVolume);
    } catch (err) {
      if (!done && !(err instanceof DOMException && err.name === "AbortError")) fail(err);
    }
  })();

  return {
    hangup() {
      call?.disconnect();
      finish("ended");
    },
    mute(muted) {
      call?.mute(muted);
    },
  };
}
