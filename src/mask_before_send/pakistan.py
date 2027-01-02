"""Recognizers for Pakistani formats."""

import re

from .recognizer import (
    LIKELY,
    MISTYPED,
    UNLIKELY,
    NamedNumberRecognizer,
    TextRecognizer,
    word_nearby,
    words,
)


class CnicRecognizer(TextRecognizer):
    """National identity card numbers (CNIC, NICOP, SNIC): 13 digits, printed as 5-7-1."""

    ENTITY = "PK_CNIC"

    # A dash may be followed by a line break, because PDFs wrap there when copied.
    _GAP = r"(?:[ \t]{0,2}[-./_]{1,2}\s{0,2}|[ \t]{1,2})"
    _NUMBER = re.compile(rf"(?<!\d)\d{{5}}({_GAP})?\d{{7}}({_GAP})?\d(?!\d)")
    _MISTYPED = re.compile(r"(?<!\d)\d(?:[ \t]?[-./_]?[ \t]?\d){11,13}(?!\d)")
    _CONTEXT = words(
        r"[cs]?nic(?:op)?s?",
        r"(?:national )?id(?:entity)?(?: card)?(?: (?:no|number|num))?",
        r"sh[ai]na(?:kh|k|h)?ti(?: card)?",
        "شناختی(?: کارڈ)?",
    )

    def find(self, text: str) -> list[tuple[int, int, float]]:
        found = []
        for match in self._NUMBER.finditer(text):
            start, end = match.span()
            certain = (match[1] and match[2]) or word_nearby(self._CONTEXT, text, start, end)
            found.append((start, end, LIKELY if certain else UNLIKELY))
        exact = {start for start, _, _ in found}
        for match in self._MISTYPED.finditer(text):
            start, end = match.span()
            if start not in exact and self._CONTEXT.search(text[max(0, start - 25) : start]):
                found.append((start, end, MISTYPED))
        return found


class IbanRecognizer(TextRecognizer):
    """Pakistani IBANs, including ones whose check digits or length are wrong.

    Presidio's own rule drops those, but a mistyped IBAN still shows the account number.
    """

    ENTITY = "PK_IBAN"

    _GAP = r"[ \t./_-]{0,2}"
    # Keep mistyped identifiers private too. The bank identifier is four
    # alphanumeric characters in the registry format, not four letters only.
    _START = rf"(?:(?<![0-9A-Za-z])|(?<=IBAN))PK(?:{_GAP}\d){{2}}(?:{_GAP}[A-Z0-9]){{4}}"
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


class PhoneRecognizer(TextRecognizer):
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
    _CONTEXT = words(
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
            start, end = _without_bracket(match)
            certain = match["prefix"] or word_nearby(self._CONTEXT, text, start, end)
            found.append((start, end, LIKELY if certain else UNLIKELY))
        for match in self._LANDLINE.finditer(text):
            start, end = _without_bracket(match)
            digits = sum(c.isdigit() for c in text[match.start("area") : end])
            if digits not in (9, 10):
                continue
            certain = (
                match["prefix"] != "0"
                or match["gap"]
                or word_nearby(self._CONTEXT, text, start, end)
            )
            found.append((start, end, LIKELY if certain else UNLIKELY))
        return found


def _without_bracket(match: re.Match[str]) -> tuple[int, int]:
    """Leaves out a bracket around the whole number, but not the one in "(042) 35000000"."""
    start, end = match.span()
    return (start + 1 if match[0][0] == "(" and ")" not in match[0] else start), end


class AccountRecognizer(NamedNumberRecognizer):
    """Bank and wallet account numbers. Every bank has its own length, so only the word helps."""

    ENTITY = "PK_ACCOUNT"
    # Not a date: "account opened 30-12-2026".
    SHAPE = re.compile(
        r"(?<!\d)(?!\d{1,2}[-./]\d{1,2}[-./]\d{4}(?!\d))(?!\d{4}[-./]\d{1,2}[-./]\d{1,2}(?!\d))"
        r"\d(?:[ \t]?[-./_]?[ \t]?\d){7,19}(?!\d)"
    )
    NAME = words(
        r"a/?c", r"acc(?:t|ount)?s?", r"kh?ata", "iban", "اکاؤنٹ", "اکاونٹ", "کھاتہ", "کھاتا"
    )


class PassportRecognizer(NamedNumberRecognizer):
    ENTITY = "PK_PASSPORT"
    SHAPE = re.compile(r"(?<![0-9A-Za-z])[A-Z]{2}[ -]?\d{7}(?![0-9A-Za-z])", re.IGNORECASE)
    NAME = words("passports?", "پاسپورٹ")


class TaxNumberRecognizer(NamedNumberRecognizer):
    """National tax numbers (NTN) and sales tax registrations (STRN)."""

    ENTITY = "PK_NTN"
    SHAPE = re.compile(r"(?<!\d)\d{7}(?:[ ]?-[ ]?\d)?(?!\d)|(?<!\d)\d(?:[ -]?\d){12}(?!\d)")
    NAME = words("ntn", "strn", "tax (?:no|number|id)", "این ٹی این")
