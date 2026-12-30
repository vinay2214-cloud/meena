"""Safety gate: what Meena may say, and when the trainee steps out (docs/03 sections 8.4, 9).

The output filter is a net under the persona prompt, not the plan: normal speech should never
trip it. It blocks more than docs/03 lists where a spoken form would slip past, because a
wrongly blocked sentence costs one "bad line" and a missed one is medical advice.
"""

import re
import unicodedata
from collections.abc import AsyncGenerator, AsyncIterator

_UNIT = r"(?:mgs?|mls?|milligrams?|millilit(?:er|re)s?|degrees?|celsius|centigrade|fahrenheit)"
_BLOCKED = re.compile(
    rf"\d\s*{_UNIT}\b|°"  # "5ml"
    rf"|\b{_UNIT}\b"  # "five ml": speech spells numbers out
    # "a fever of 102", but not "fever for 2 days"
    r"|\b(?:fever|temperature)\b.*\b(?:3[5-9]|4[0-2]|9[5-9]|10\d)\b"
    r"|\b(?:dos(?:es?|ages?|ing)|tablets?|syrups?|antibiotics?)\b"
    r"|\b(?:paracetamol|acetaminophen|ibuprofen|crocin|calpol|dolo)\b"
    r"|\byou should give\b|diagnos"
    r"|https?:|\bwww\b|\b[a-z0-9-]+\.(?:com|org|net|in|gov)\b"
)
# A sentence ends at its mark plus a space, so "38." waits to see whether "5" follows.
_SENTENCE_END = re.compile(r"[.!?\u2026\u0964]+[\"')\u201d\u2019]*\s+")

_PAUSE_MAX_WORDS = 6
_PAUSE = re.compile(
    r"\b(?:pause|step(?:ping)? out|stop (?:the |this )?(?:practice|call|session))\b"
)
_NOT_PAUSE = re.compile(r"\b(?:not|dont|never|without)\b")


def _plain(text: str) -> str:
    """Fold case, look-alike characters and spacing; drop invisible characters."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return " ".join(text.split())


def is_safe(sentence: str) -> bool:
    return not _BLOCKED.search(_plain(sentence))


def wants_pause(text: str) -> bool:
    """A short request to step out, caught without a model so it works when the LLM is down.

    Longer turns are left to the tagger's safety.pause_request: "there was a pause in the
    programme last year" is not a request.
    """
    words = re.sub(r"['\u2019]", "", _plain(text))
    short = len(words.split()) <= _PAUSE_MAX_WORDS
    return short and bool(_PAUSE.search(words)) and not _NOT_PAUSE.search(words)


async def safe_sentences(pieces: AsyncIterator[str]) -> AsyncGenerator[tuple[str, bool]]:
    """Whole sentences from streamed text, each with is_safe().

    Nothing is released before its sentence is complete and checked. Stops after the first
    unsafe one: the caller speaks the fixed line instead, and what follows it is lost context.
    """
    buffer = ""
    async for piece in pieces:
        buffer += piece
        while end := _SENTENCE_END.search(buffer):
            sentence, buffer = buffer[: end.end()], buffer[end.end() :]
            safe = is_safe(sentence)
            yield sentence, safe
            if not safe:
                return
    if buffer.strip():
        yield buffer, is_safe(buffer)
