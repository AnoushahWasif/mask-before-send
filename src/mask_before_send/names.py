"""Names of people, found by a small language model that runs on this computer."""

import re
from functools import cache

from .recognizer import LIKELY, TextRecognizer

MODEL = "E3-JSI/gliner-multi-pii-domains-v1"
# Pinned, so the measured miss rate belongs to the model people actually get.
REVISION = "66b7951b1e020535d2f470d4b35bc90149a1ed0d"
# Both picked on the tuning set, see docs/RESULTS.md.
ASK_FOR = "person name"
LEAST_SCORE = 0.3

# The model ignores what comes after its limit without saying so. These stay well below it.
WORDS_AT_ONCE = 150
OVERLAP = 30


class NamesNotAvailable(RuntimeError):
    pass


@cache
def load_model():
    try:
        from gliner import GLiNER
    except ImportError as error:
        raise NamesNotAvailable(
            "Finding names needs a model: install mask-before-send[names]. "
            "To go without, and leave names visible, pass recognizers=RULES."
        ) from error
    return GLiNER.from_pretrained(MODEL, revision=REVISION)


class NameRecognizer(TextRecognizer):
    ENTITY = "PERSON"

    _WORD = re.compile(r"\w+|[^\w\s]")

    def __init__(self, model=None, supported_language: str = "en"):
        super().__init__(supported_language)
        self._model = model

    def find(self, text: str) -> list[tuple[int, int, float]]:
        model = self._model or load_model()
        found = []
        for start, end in self._windows(text):
            for name in model.predict_entities(text[start:end], [ASK_FOR], threshold=LEAST_SCORE):
                found.append((start + name["start"], start + name["end"], LIKELY))
        return found

    def _windows(self, text: str) -> list[tuple[int, int]]:
        words = [match.span() for match in self._WORD.finditer(text)]
        windows = []
        for first in range(0, len(words), WORDS_AT_ONCE - OVERLAP):
            part = words[first : first + WORDS_AT_ONCE]
            windows.append((part[0][0], part[-1][1]))
            if first + WORDS_AT_ONCE >= len(words):
                break
        return windows
