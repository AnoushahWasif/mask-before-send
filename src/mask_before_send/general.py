"""Recognizers for details that look the same everywhere."""

import re

from .recognizer import LIKELY, MISTYPED, UNLIKELY, TextRecognizer, word_nearby, words


class EmailRecognizer(TextRecognizer):
    """Email addresses. Presidio's own rule downloads a list of domains; this one stays offline."""

    ENTITY = "EMAIL"

    _ADDRESS = re.compile(r"[\w.+%'-]{1,64}@(?:[\w-]{1,63}\.){1,8}[^\W\d_][\w-]{1,23}")

    def find(self, text: str) -> list[tuple[int, int, float]]:
        return [(*match.span(), LIKELY) for match in self._ADDRESS.finditer(text)]


class CardRecognizer(TextRecognizer):
    """Bank card numbers: 14 to 19 digits, the last one a check digit."""

    ENTITY = "CARD"

    _NUMBER = re.compile(r"(?<!\d)[2-6](?:[ \t]?[-./_]?[ \t]?\d){13,18}(?!\d)")
    _CONTEXT = words(
        "(?:credit|debit|atm|bank) ?cards?", "cards?", "visa", "master ?card", "pay ?pak", "کارڈ"
    )

    def find(self, text: str) -> list[tuple[int, int, float]]:
        found = []
        for match in self._NUMBER.finditer(text):
            start, end = match.span()
            digits = re.sub(r"\D", "", match[0])
            named = word_nearby(self._CONTEXT, text, start, end)
            if _check_digit_fits(digits):
                score = LIKELY if named or len(digits) == 16 else UNLIKELY
            elif named:
                score = MISTYPED
            else:
                continue
            found.append((start, end, score))
        return found


def _check_digit_fits(digits: str) -> bool:
    doubled = (sum(divmod(2 * int(digit), 10)) for digit in digits[-2::-2])
    return (sum(map(int, digits[-1::-2])) + sum(doubled)) % 10 == 0
