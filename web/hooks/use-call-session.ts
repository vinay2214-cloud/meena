"use client";

import { useCallback, useEffect, useReducer, useRef } from "react";

import {
  callSessionReducer,
  initialCallSession,
  type CallSessionState,
} from "@/lib/call-session";
import { MOCK_MODE } from "@/lib/config";
import type { CallEventSource, CallEventSourceFactory } from "@/lib/sse";

const LINE_DROPPED = "The line dropped. Try again or use the text version.";
const STOP_STREAM: ReadonlySet<CallSessionState["status"]> = new Set(["ended", "error", "busy"]);

async function defaultFactory(): Promise<CallEventSourceFactory> {
  // Dynamic imports keep the fixture out of the bundle unless mock mode is on.
  if (MOCK_MODE) return (await import("@/lib/mock-sse")).mockCallEventSource;
  return (await import("@/lib/sse")).liveCallEventSource;
}

export interface UseCallSessionOptions {
  /** Override the event source (tests, demo mode). Defaults to live SSE, or the mock when NEXT_PUBLIC_MOCK=1. */
  sourceFactory?: CallEventSourceFactory;
}

export function useCallSession({ sourceFactory }: UseCallSessionOptions = {}) {
  const [state, dispatch] = useReducer(callSessionReducer, initialCallSession);
  const source = useRef<CallEventSource | null>(null);
  const generation = useRef(0);

  const stop = useCallback(() => {
    generation.current += 1;
    source.current?.close();
    source.current = null;
  }, []);

  /** Starts listening to a call's events. In mock mode the fixture's call is replayed. */
  const start = useCallback(
    async (callId: string) => {
      stop();
      const mine = generation.current;
      dispatch({ type: "connect", callId: MOCK_MODE && !sourceFactory ? null : callId });
      const factory = sourceFactory ?? (await defaultFactory());
      if (mine !== generation.current) return; // stopped or restarted meanwhile
      source.current = factory(callId, {
        onEvent: (event) => dispatch({ type: "event", event }),
        onStatus: (status) => {
          dispatch({ type: "connection", status });
          if (status === "closed") dispatch({ type: "fail", message: LINE_DROPPED });
        },
      });
    },
    [sourceFactory, stop],
  );

  const reset = useCallback(() => {
    stop();
    dispatch({ type: "reset" });
  }, [stop]);

  const markBusy = useCallback(
    (message: string) => {
      stop();
      dispatch({ type: "busy", message });
    },
    [stop],
  );

  const fail = useCallback((message: string) => dispatch({ type: "fail", message }), []);

  /** A voice call is being set up (no event stream yet). */
  const voiceConnecting = useCallback(() => {
    stop();
    dispatch({ type: "connect", callId: null });
  }, [stop]);

  /** The voice call was answered. */
  const voiceAccepted = useCallback(() => dispatch({ type: "accepted" }), []);

  /**
   * Follows an answered voice call's events. A stream that gives up leaves the call running:
   * the line is still open, only the live view is missing.
   */
  const follow = useCallback(
    async (callId: string, key: string) => {
      source.current?.close();
      source.current = null;
      const mine = generation.current;
      dispatch({ type: "stream", callId });
      const factory = sourceFactory ?? (await defaultFactory());
      if (mine !== generation.current) return;
      source.current = factory(
        callId,
        {
          onEvent: (event) => dispatch({ type: "event", event }),
          onStatus: (status) => dispatch({ type: "connection", status }),
        },
        key,
      );
    },
    [sourceFactory],
  );

  /** Ends the call from this side and stops listening for events. */
  const hangup = useCallback(() => {
    stop();
    dispatch({ type: "hangup" });
  }, [stop]);

  // Close the stream once the call is over; close it on unmount too.
  useEffect(() => {
    if (STOP_STREAM.has(state.status)) stop();
  }, [state.status, stop]);
  useEffect(() => stop, [stop]);

  return { state, start, stop, reset, markBusy, fail, hangup, voiceConnecting, voiceAccepted, follow };
}
