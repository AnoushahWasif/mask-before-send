"""Presidio recognizers for Pakistani formats."""

import re

from presidio_analyzer import EntityRecognizer, RecognizerResult

from .normalise import normalise

LIKELY = 0.85
# The right words around it, but a digit too many or too few. Most of the number still shows.
MISTYPED = 0.6
# Below any sensible threshold on its own: the shape alone fits plenty of harmless numbers.
UNLIKELY = 0.3

_WORDS_BEFORE = 60
_WORDS_AFTER = 30


def _words(*words: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w)(?:{'|'.join(words)})(?!\w)", re.IGNORECASE)


class _PakistanRecognizer(EntityRecognizer):
    ENTITY: str

    def __init__(self, supported_language: str = "en"):
        super().__init__(supported_entities=[self.ENTITY], supported_language=supported_language)

    def load(self) -> None:
        pass

    def analyze(self, text, entities, nlp_artifacts=None) -> list[RecognizerResult]:
        if self.ENTITY not in entities:
            return []
        clean = normalise(text)
        return [
            RecognizerResult(self.ENTITY, *clean.original_span(start, end), score)
            for start, end, score in self.find(clean.text)
        ]

    def find(self, text: str) -> list[tuple[int, int, float]]:
        raise NotImplementedError


def _word_nearby(words: re.Pattern[str], text: str, start: int, end: int) -> bool:
    before = text[max(0, start - _WORDS_BEFORE) : start]
    after = text[end : end + _WORDS_AFTER]
    return bool(words.search(before) or words.search(after))


class CnicRecognizer(_PakistanRecognizer):
    """National identity card numbers (CNIC, NICOP, SNIC): 13 digits, printed as 5-7-1."""

    ENTITY = "PK_CNIC"

    # A dash may be followed by a line break, because PDFs wrap there when copied.
    _GAP = r"(?:[ \t]{0,2}-\s{0,2}|[ \t]{1,2})"
    _NUMBER = re.compile(rf"(?<!\d)(?<!\d-)\d{{5}}({_GAP})?\d{{7}}({_GAP})?\d(?!\d)(?!-\d)")
    _MISTYPED = re.compile(r"(?<!\d)(?<!\d-)\d(?:[ \t]?-?[ \t]?\d){11,13}(?!\d)(?!-\d)")
    _CONTEXT = _words(
        r"[cs]?nic(?:op)?s?",
        r"(?:national )?id(?:entity)?(?: card)?(?: (?:no|number|num))?",
        r"sh[ai]na(?:kh|k|h)?ti(?: card)?",
        "شناختی(?: کارڈ)?",
    )

    def find(self, text: str) -> list[tuple[int, int, float]]:
        found = []
        for match in self._NUMBER.finditer(text):
            start, end = match.span()
            certain = (match[1] and match[2]) or _word_nearby(self._CONTEXT, text, start, end)
            found.append((start, end, LIKELY if certain else UNLIKELY))
        exact = {start for start, _, _ in found}
        for match in self._MISTYPED.finditer(text):
            start, end = match.span()
            if start not in exact and self._CONTEXT.search(text[max(0, start - 25) : start]):
                found.append((start, end, MISTYPED))
        return found
