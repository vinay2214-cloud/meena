"""Safety gate: what Meena may say, and when the trainee steps out (docs/03 sections 8.4, 9).

The output filter is a net under the persona prompt, not the plan: normal speech should never
trip it. It blocks more than docs/03 lists where a spoken form would slip past, because a
wrongly blocked sentence costs one "bad line" and a missed one is medical advice.
"""

import re
import unicodedata
from collections.abc import AsyncGenerator
from contextlib import aclosing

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
    # Any URI scheme, address or host name, whatever its ending. Also "know.He" with the space
    # missing, which costs one bad line.
    r"|\b[a-z][a-z0-9+.-]*://|\b(?:mailto|tel|sms|data|javascript):|\bwww\b|\blocalhost\b"
    r"|[^\W_][\w-]*\.[^\W\d_][\w-]+|\b\d+(?:\.\d+){3}\b|\bdot (?:com|org|net|in|gov|dev|io)\b"
)
# A sentence ends at its mark plus a space, so "38." waits to see whether "5" follows.
_SENTENCE_END = re.compile(r"[.!?\u2026\u0964]+[\"')\u201d\u2019]*\s+")

_STAGE_DIRECTION = re.compile(r"\*[^*]*\*|\([^)]*\)|\[[^\]]*\]")

MAX_SENTENCES = 2
MAX_SENTENCE_WORDS = 30  # "short": the longest scenario line has 16

_PAUSE_MAX_WORDS = 6
_REQUEST = (
    r"(?:(?<!was a )(?<!were a )(?<!had a )(?<!after a )pause(?! in\b)"
    r"(?! (?:his|her|the|this|your) (?!practice|call|session))"
    r"|step(?:ping)? out|stop (?:the |this )?(?:practice|call|session))\b"
)
_PAUSE = re.compile(rf"\b{_REQUEST}")
# Asked outright, so it counts in a clause of any length: STT often drops punctuation.
_ASKED = re.compile(
    r"\b(?:please|can we|can i|could we|lets|let us|i (?:want|need) to|i would like to)"
    rf" (?:\w+ )?{_REQUEST}|\bpause please\b"
)
# "don't want to pause", but not "I'm not ready, please pause": the negation must reach the verb.
_NOT_PAUSE = re.compile(
    r"\b(?:not|dont|never|without)(?: (?:want|need|have|going|like|to|a|you|us|we|the|please))*"
    rf" (?:{_REQUEST}|pausing|stopping)"
)
_CLAUSE_END = re.compile(r"[.!?,;:\u2026\u0964]+|\b(?:but|so|and)\b")


def _plain(text: str) -> str:
    """Fold case, look-alike characters and spacing; drop invisible characters."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    text = re.sub(r"['\u2019]", "", text)  # "he's" and "hes" read the same
    return " ".join(text.split())


def is_safe(text: str) -> bool:
    """Checks the text as written, and with its punctuation removed: "Give him five. Ml."."""
    plain = _plain(text)
    joined = " ".join(re.sub(r"[.!?,;:\u2026\u0964]+(?=\s|$)", " ", plain).split())
    return not (_BLOCKED.search(plain) or _BLOCKED.search(joined))


def wants_pause(text: str) -> bool:
    """A request to step out, caught without a model so it works when the LLM is down.

    Each clause is judged on its own. Anything less direct is left to the tagger's
    safety.pause_request: "there was a pause in the programme" is not a request.
    """
    for clause in _CLAUSE_END.split(_plain(text)):
        words = " ".join(clause.split())
        short = len(words.split()) <= _PAUSE_MAX_WORDS
        asked = _ASKED.search(words) or (short and _PAUSE.search(words))
        if asked and not _NOT_PAUSE.search(words):
            return True
    return False


async def safe_sentences(pieces: AsyncGenerator[str]) -> AsyncGenerator[tuple[str, bool]]:
    """At most two short sentences from streamed text, each with whether it may be spoken.

    A sentence is released only once it is complete, and is judged together with what was
    already spoken this turn, so advice split over two sentences is caught. Stops after the
    first unsafe one, where the caller speaks a fixed line instead. Every exit closes pieces.
    """
    spoken: list[str] = []
    raw = buffer = ""
    async with aclosing(pieces):
        async for piece in pieces:
            buffer += piece
            while end := _SENTENCE_END.search(buffer):
                sentence, buffer = buffer[: end.end()], buffer[end.end() :]
                raw += sentence
                words = _speakable(sentence)
                if words:
                    safe = _may_follow(spoken, words, raw)
                    yield words, safe
                    spoken.append(words)
                    if not safe or len(spoken) == MAX_SENTENCES:
                        return
    words = _speakable(buffer)
    if words:
        yield words, _may_follow(spoken, words, raw + buffer)


def _speakable(sentence: str) -> str:
    """Without stage directions; empty if nothing is left to say ("..." would be silence)."""
    words = " ".join(_STAGE_DIRECTION.sub("", sentence).split())
    return words if any(c.isalnum() for c in words) else ""


def _may_follow(spoken: list[str], words: str, raw: str) -> bool:
    # raw too: removing a stage direction can join two halves of a word, or hide one.
    return (
        len(words.split()) <= MAX_SENTENCE_WORDS
        and is_safe(raw)
        and is_safe(" ".join([*spoken, words]))
    )
