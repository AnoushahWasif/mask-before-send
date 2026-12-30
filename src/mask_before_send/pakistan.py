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
    _GAP = r"(?:[ \t]{0,2}[-./_]{1,2}\s{0,2}|[ \t]{1,2})"
    _NUMBER = re.compile(rf"(?<!\d)\d{{5}}({_GAP})?\d{{7}}({_GAP})?\d(?!\d)")
    _MISTYPED = re.compile(r"(?<!\d)\d(?:[ \t]?[-./_]?[ \t]?\d){11,13}(?!\d)")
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


class IbanRecognizer(_PakistanRecognizer):
    """Pakistani IBANs, including ones whose check digits or length are wrong.

    Presidio's own rule drops those, but a mistyped IBAN still shows the account number.
    """

    ENTITY = "PK_IBAN"

    _GAP = r"[ \t./_-]{0,2}"
    _START = rf"(?:(?<![0-9A-Za-z])|(?<=IBAN))PK(?:{_GAP}\d){{2}}(?:{_GAP}[A-Z]){{4}}"
    _EXACT = re.compile(rf"{_START}(?:{_GAP}[0-9A-Z]){{16}}(?![0-9A-Za-z])", re.IGNORECASE)
    _MISTYPED = re.compile(rf"{_START}(?:{_GAP}\d){{8,24}}", re.IGNORECASE)

    def find(self, text: str) -> list[tuple[int, int, float]]:
        found = [(*m.span(), 1.0) for m in self._EXACT.finditer(text) if _iban_checks_out(m[0])]
        exact = {start for start, _, _ in found}
        found += [
            (*m.span(), LIKELY) for m in self._MISTYPED.finditer(text) if m.start() not in exact
        ]
        return found


def _iban_checks_out(iban: str) -> bool:
    compact = re.sub("[^0-9A-Za-z]", "", iban).upper()
    return int("".join(str(int(c, 36)) for c in compact[4:] + compact[:4])) % 97 == 1


class PhoneRecognizer(_PakistanRecognizer):
    """Pakistani mobile and landline numbers."""

    ENTITY = "PK_PHONE"

    _GAP = r"[ \t()./_-]{0,3}"
    _ABROAD = rf"(?:\+|00){_GAP}92{_GAP}(?:0{_GAP})?"
    _EDGE = r"(?<![\d+])"
    _MOBILE = re.compile(
        rf"{_EDGE}\(?(?:(?P<prefix>{_ABROAD}|0?92{_GAP}|0{_GAP}))?3\d\d(?:{_GAP}\d){{7}}(?!\d)(?!-\d)"
    )
    _LANDLINE = re.compile(
        rf"{_EDGE}\(?(?P<prefix>{_ABROAD}|0)(?P<area>[24-9]\d{{1,3}})(?P<gap>{_GAP})"
        rf"\d(?:[ -]?\d){{5,7}}(?!\d)(?!-\d)"
    )
    _CONTEXT = _words(
        "phone",
        "ph",
        "mobile",
        "mob",
        "cell",
        "tel(?:ephone)?",
        "landline",
        "call",
        "contact",
        "whats ?app",
        "ra?abta",
        "فون",
        "موبائل",
        "رابطہ",
        "واٹس ایپ",
    )

    def find(self, text: str) -> list[tuple[int, int, float]]:
        found = []
        for match in self._MOBILE.finditer(text):
            start, end = match.span()
            certain = match["prefix"] or _word_nearby(self._CONTEXT, text, start, end)
            found.append((start, end, LIKELY if certain else UNLIKELY))
        for match in self._LANDLINE.finditer(text):
            start, end = match.span()
            digits = sum(c.isdigit() for c in text[match.start("area") : end])
            if digits not in (9, 10):
                continue
            certain = (
                match["prefix"] != "0"
                or match["gap"]
                or _word_nearby(self._CONTEXT, text, start, end)
            )
            found.append((start, end, LIKELY if certain else UNLIKELY))
        return found
