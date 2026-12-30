"""Safety gate: what Meena may say, and when the trainee steps out (docs/03 sections 8.4, 9).

The output filter is a net under the persona prompt, not the plan: normal speech should never
trip it. It blocks more than docs/03 lists where a spoken form would slip past, because a
wrongly blocked sentence costs one "bad line" and a missed one is medical advice.
"""

import re
import unicodedata
from collections.abc import AsyncGenerator, AsyncIterator

_UNIT = (
    r"(?:mgs?|mcg|mls?|gms?|grams?|milligrams?|micrograms?|millilit(?:er|re)s?|cc|iu"
    r"|degrees?|celsius|centigrade|fahrenheit)"
)
_NUMBER = (
    r"(?:\d+(?:\.\d+)?|half|one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty)"
)
_MEDICINE = (
    r"(?:paracetamol|acetaminophen|ibuprofen|aspirin|nimesulide|cetirizine|crocin|calpol|dolo"
    r"|metacin|combiflam|meftal|brufen|\w+cillin|\w+mycin)"
)
_CONDITION = (
    r"(?:measles|rubella|mumps|chicken ?pox|polio|diphtheria|tetanus|pertussis|whooping cough"
    r"|pneumonia|malaria|dengue|typhoid|jaundice|asthma|tuberculosis|meningitis|encephalitis"
    r"|sepsis|(?:an? |the )?(?:\w+ )?infections?|seizures?|convulsions?|allerg(?:y|ies|ic)"
    r"|anaphyla\w+|autis\w+|diarrh\w+|dehydrat\w+)"
)
_BLOCKED = re.compile(
    # Amounts. Speech spells numbers out, so a unit alone is enough: "five ml".
    rf"\d\s*(?:{_UNIT}|g|kgs?)\b|\b{_UNIT}\b|°"
    rf"|\b{_NUMBER} (?:drops?|(?:tea|table)?spoon(?:ful)?s?|puffs?)\b"
    r"|\b(?:dos(?:es?|ages?|ing)|tablets?|syrups?|antibiotics?)\b"
    # Medicines, also run together with a strength: "Dolo650".
    rf"|\b{_MEDICINE}(?:\b|\d)|\b(?:give|take|apply)\b.{{0,30}}\bmedicines?\b"
    # Temperatures: any number that can only be one, or a Celsius one near a clinical word.
    # "100 rupees" and "fever for 2 days" pass.
    r"|\b(?:9[5-9]|10\d)(?:\.\d+)?\b(?! ?(?:%|percent|rupees?|rs\b|people|houses|homes|times|km))"
    r"|\bhundred(?: and)? (?:one|two|three|four|five|six)\b(?! rupees?)|\bone oh \w+\b"
    r"|\b(?:fever|temperature|hospital|clinic|doctor)\b.*\b(?:3[5-9]|4[0-2])\b"
    r"|\b(?:3[5-9]|4[0-2])\b.*\b(?:fever|temperature|hospital|clinic|doctor)\b"
    # Naming what is wrong with someone, but not "the measles injection".
    r"|\b(?:has|have|had|got|is|are|was|be|its|hes|shes|having|like|with|from|means?)"
    rf" (?:\w+ ){{0,2}}?{_CONDITION}\b(?! (?:vaccines?|injections?|shots?|drops|boosters?|card))"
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
    text = re.sub(r"['\u2019]", "", text)  # "he's" and "hes" read the same
    return " ".join(text.split())


def is_safe(sentence: str) -> bool:
    return not _BLOCKED.search(_plain(sentence))


def wants_pause(text: str) -> bool:
    """A short request to step out, caught without a model so it works when the LLM is down.

    Longer turns are left to the tagger's safety.pause_request: "there was a pause in the
    programme last year" is not a request.
    """
    words = _plain(text)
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
