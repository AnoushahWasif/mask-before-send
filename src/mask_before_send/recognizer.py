"""What the recognizers share."""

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


def words(*words: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w)(?:{'|'.join(words)})(?!\w)", re.IGNORECASE)


class TextRecognizer(EntityRecognizer):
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


def word_nearby(words: re.Pattern[str], text: str, start: int, end: int) -> bool:
    before = text[max(0, start - _WORDS_BEFORE) : start]
    after = text[end : end + _WORDS_AFTER]
    return bool(words.search(before) or words.search(after))


class NamedNumberRecognizer(TextRecognizer):
    """For shapes too ordinary to count alone: a word such as "account" has to come first."""

    SHAPE: re.Pattern[str]
    NAME: re.Pattern[str]
    # How much text, without other digits, may stand between the word and the number.
    DISTANCE = 30

    def find(self, text: str) -> list[tuple[int, int, float]]:
        found = []
        for match in self.SHAPE.finditer(text):
            before = re.search(
                rf"\D{{0,{self.DISTANCE}}}$", text[max(0, match.start() - 40) : match.start()]
            )
            if self.NAME.search(before[0]):
                found.append((*match.span(), LIKELY))
        return found
