"""A cleaned copy of a text for matching, with a way back to positions in the original."""

import unicodedata
from dataclasses import dataclass

# Arabic keyboards type these two letters differently from Urdu ones; they look the same.
_LETTERS = {"\u064a": "\u06cc", "\u0643": "\u06a9"}


@dataclass(frozen=True)
class Normalised:
    text: str
    _positions: tuple[int, ...] | None

    def original_span(self, start: int, end: int) -> tuple[int, int]:
        if self._positions is None:
            return start, end
        return self._positions[start], self._positions[end - 1] + 1


def normalise(text: str) -> Normalised:
    """Turn every script's digits, dashes and spaces into plain ones and drop invisible marks."""
    if text.isascii():
        return Normalised(text, None)
    chars, positions = [], []
    for position, char in enumerate(text):
        category = unicodedata.category(char)
        if category == "Cf":
            continue
        if category == "Nd":
            char = str(unicodedata.decimal(char))
        elif category == "Pd" or char == "\u2212":
            char = "-"
        elif category == "Zs":
            char = " "
        chars.append(_LETTERS.get(char, char))
        positions.append(position)
    return Normalised("".join(chars), tuple(positions))
