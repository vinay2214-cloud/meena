import { describe, expect, it, vi } from "vitest";

import { ApiError, getVoiceToken, type VoiceToken } from "@/lib/api";
import {
  callSidOf,
  startVoiceCall,
  voiceErrorMessage,
  type CallLike,
  type DeviceLike,
  type VoiceState,
} from "@/lib/voice";

const SID = "CA0123456789abcdef0123456789abcdef";
const KEY = "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90";

type Handler = (...args: unknown[]) => void;

function fakeCall() {
  const handlers: Record<string, Handler[]> = {};
  const call = {
    parameters: {} as Record<string, string>,
    on: vi.fn((e: string, fn: Handler) => (handlers[e] ??= []).push(fn)),
    disconnect: vi.fn(),
    mute: vi.fn(),
    emit: (e: string, ...args: unknown[]) => handlers[e]?.forEach((fn) => fn(...args)),
  };
  return call;
}

function setup({
  token = Promise.resolve<VoiceToken>({ token: "secret.jwt", identity: "i", expires_at: "x", stream_key: KEY }),
  getToken = () => token,
}: { token?: Promise<VoiceToken>; getToken?: (signal?: AbortSignal) => Promise<VoiceToken> } = {}) {
  const call = fakeCall();
  const device = {
    on: vi.fn(),
    connect: vi.fn(async () => call as unknown as CallLike),
    destroy: vi.fn(),
  };
  const createDevice = vi.fn(async () => device as unknown as DeviceLike);
  const states: [VoiceState, string | undefined][] = [];
  const onVolume = vi.fn();
  const onStream = vi.fn();
  const handle = startVoiceCall({
    onStream,
    params: { scenario: "S1", lang: "en-IN" },
    onState: (s, m) => states.push([s, m]),
    onVolume,
    getToken,
    createDevice,
  });
  return { call, device, createDevice, states, onVolume, onStream, handle };
}
const tick = () => new Promise((r) => setTimeout(r, 0));

describe("startVoiceCall", () => {
  it("fetches a token, creates a Device and calls the TwiML App with no destination", async () => {
    const { createDevice, device, call, states, onVolume } = setup();
    await tick();
    expect(createDevice).toHaveBeenCalledWith("secret.jwt");
    expect(device.connect).toHaveBeenCalledWith({ params: { scenario: "S1", lang: "en-IN" } });
    expect(JSON.stringify(device.connect.mock.calls)).not.toMatch(/"To"|\+\d{6,}/);
    call.emit("accept");
    call.emit("volume", 0.2, 0.7);
    call.emit("disconnect");
    expect(states.map(([s]) => s)).toEqual(["connecting", "in-call", "ended"]);
    expect(onVolume).toHaveBeenCalledWith(0.2, 0.7);
    expect(device.destroy).toHaveBeenCalled();
  });

  it("maps 429 and 503 to busy with plain messages", async () => {
    for (const [code, status] of [["RATE_LIMITED", 429], ["KILL_SWITCH", 503], ["BUDGET_EXHAUSTED", 503]] as const) {
      const { states, createDevice } = setup({ token: Promise.reject(new ApiError(code, status)) });
      await tick();
      expect(createDevice).not.toHaveBeenCalled();
      expect(states.at(-1)?.[0]).toBe("busy");
      expect(states.at(-1)?.[1]).toMatch(/text version/);
    }
  });

  it("reports SDK errors in plain words and cleans up", async () => {
    const { call, device, states } = setup();
    await tick();
    call.emit("error", { code: 31401, message: "Permission denied by system" });
    expect(states.at(-1)).toEqual(["error", expect.stringMatching(/microphone is blocked/)]);
    expect(device.destroy).toHaveBeenCalled();
  });

  it("hangup disconnects, mutes pass through, and nothing fires twice", async () => {
    const { call, handle, states } = setup();
    await tick();
    handle.mute(true);
    expect(call.mute).toHaveBeenCalledWith(true);
    handle.hangup();
    call.emit("disconnect");
    expect(call.disconnect).toHaveBeenCalled();
    expect(states.filter(([s]) => s === "ended")).toHaveLength(1);
  });

  it("hanging up before the token arrives never creates a Device", async () => {
    let resolve!: (v: VoiceToken) => void;
    const { handle, createDevice, states } = setup({ token: new Promise((r) => (resolve = r)) });
    handle.hangup();
    resolve({ token: "late", identity: "i", expires_at: "x", stream_key: KEY });
    await tick();
    expect(createDevice).not.toHaveBeenCalled();
    expect(states.map(([s]) => s)).toEqual(["connecting", "ended"]);
  });

  it("after accept, opens the stream with the CallSID (outgoing spelling) and the stream_key", async () => {
    const { call, onStream } = setup();
    await tick();
    call.parameters = { CallSID: SID };
    call.emit("accept");
    expect(onStream).toHaveBeenCalledWith(SID, KEY);
  });

  it("does not open a stream without a valid CallSid", async () => {
    const bad = setup();
    await tick();
    bad.call.parameters = { CallSID: "CA-not-a-sid" };
    bad.call.emit("accept");
    expect(bad.states.at(-1)?.[0]).toBe("in-call");
    expect(bad.onStream).not.toHaveBeenCalled();
  });

  it("rejects a token without stream_key: plain error, no Device, no stream", async () => {
    const body = { token: "t", identity: "trainee_0123456789abcdef", expires_at: "2026-12-23T10:10:00Z" };
    const fetchImpl = vi.fn(async () => new Response(JSON.stringify(body), { status: 200 }));
    const { states, createDevice, onStream } = setup({
      getToken: (signal) => getVoiceToken(signal, fetchImpl),
    });
    await tick();
    await tick();
    expect(createDevice).not.toHaveBeenCalled();
    expect(onStream).not.toHaveBeenCalled();
    expect(states.at(-1)).toEqual(["error", "I couldn't reach the line. Try again or use the text version."]);
  });

  it("never logs the token or the stream key", async () => {
    const spies = (["log", "info", "warn", "error", "debug"] as const).map((m) => vi.spyOn(console, m));
    const { call } = setup();
    await tick();
    call.parameters = { CallSID: SID };
    call.emit("accept");
    call.emit("error", new Error("boom"));
    for (const s of spies) {
      expect(JSON.stringify(s.mock.calls)).not.toContain("secret.jwt");
      expect(JSON.stringify(s.mock.calls)).not.toContain(KEY);
      s.mockRestore();
    }
  });
});

describe("callSidOf", () => {
  it("reads CallSID, falls back to CallSid, and rejects anything else", () => {
    expect(callSidOf({ parameters: { CallSID: SID } })).toBe(SID);
    expect(callSidOf({ parameters: { CallSid: SID } })).toBe(SID);
    expect(callSidOf({ parameters: {} })).toBeNull();
    expect(callSidOf({ parameters: { CallSID: SID.toUpperCase() } })).toBeNull();
  });
});

describe("voiceErrorMessage", () => {
  it("never shows raw text", () => {
    expect(voiceErrorMessage(new Error("ICE failed: 10.0.0.1"))).toBe(
      "I couldn't reach the line. Try again or use the text version.",
    );
    expect(voiceErrorMessage({ code: 20104 })).toMatch(/timed out/);
    expect(voiceErrorMessage(new ApiError("RATE_LIMITED", 429))).toMatch(/practice limit/);
  });
});
