// Mock text twin for NEXT_PUBLIC_MOCK=1, replaying contracts/examples/text-chat.example.ndjson.
// The fixture interleaves browser frames (user.*) and server frames. The mock sends the server
// frames up to the first user frame on open, then the next stretch each time the browser sends
// a frame, so the replies follow what you do. Your typed text replaces the fixture's turn.user
// text, so the transcript shows what you wrote.
import { textChatFixture } from "@/lib/contracts/generated/text-chat.fixture";
import { textSessionExample } from "@/lib/contracts/generated/text-session.example";
import { routeServerFrame, type TextChat, type TextChatHandlers, type TextSession } from "@/lib/text-twin";

const isUserFrame = (raw: string) => /^user\./.test(String((JSON.parse(raw) as { type?: unknown }).type));

/** Server frames between browser frames: [before the first, after the 1st, after the 2nd, …]. */
export function fixtureSegments(lines: readonly string[] = textChatFixture): string[][] {
  const segments: string[][] = [[]];
  for (const line of lines) {
    if (isUserFrame(line)) segments.push([]);
    else segments.at(-1)!.push(line);
  }
  return segments;
}

export const mockCreateTextSession = async (): Promise<TextSession> => textSessionExample;

export interface MockChatOptions {
  lines?: readonly string[];
  gapMs?: number;
  schedule?: (fn: () => void, ms: number) => unknown;
  cancel?: (handle: unknown) => void;
}

export function openMockTextChat(
  _sessionId: string,
  handlers: TextChatHandlers,
  {
    lines = textChatFixture,
    gapMs = 400,
    schedule = (fn, ms) => setTimeout(fn, ms),
    cancel = (h) => clearTimeout(h as ReturnType<typeof setTimeout>),
  }: MockChatOptions = {},
): TextChat {
  const segments = fixtureSegments(lines);
  const ending = segments.length - 1; // the stretch after user.end
  let next = 0;
  let closed = false;
  const timers = new Set<unknown>();

  const play = (frames: string[], typed?: string) => {
    frames.forEach((raw, i) => {
      const t = schedule(() => {
        timers.delete(t);
        if (closed) return;
        const frame = JSON.parse(raw) as { type: string; data: { text?: string } };
        if (typed && frame.type === "turn.user") frame.data.text = typed;
        routeServerFrame(JSON.stringify(frame), handlers);
      }, gapMs * (i + 1));
      timers.add(t);
    });
  };

  const t = schedule(() => {
    timers.delete(t);
    if (closed) return;
    handlers.onStatus("open");
    play(segments[next++] ?? []);
  }, 0);
  timers.add(t);

  return {
    // After the fixture's scripted turns, Meena has no more demo replies until you end the chat.
    say: (text) => next < ending && play(segments[next++] ?? [], text),
    pause: () => {},
    end: () => {
      next = segments.length;
      play(segments[ending] ?? []);
    },
    close: () => {
      closed = true;
      for (const h of timers) cancel(h);
      timers.clear();
    },
  };
}
