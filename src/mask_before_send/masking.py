"""Swap personal details for labels, and put them back."""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from presidio_analyzer import EntityRecognizer, RecognizerResult

from . import labels as label
from .address import AddressRecognizer
from .general import BirthDateRecognizer, CardRecognizer, EmailRecognizer
from .names import NameRecognizer
from .pakistan import (
    AccountRecognizer,
    CnicRecognizer,
    IbanRecognizer,
    PassportRecognizer,
    PhoneRecognizer,
    TaxNumberRecognizer,
)

THRESHOLD = 0.5
# Everything that works without the language model.
RULES = (
    CnicRecognizer(),
    IbanRecognizer(),
    PhoneRecognizer(),
    AccountRecognizer(),
    PassportRecognizer(),
    TaxNumberRecognizer(),
    BirthDateRecognizer(),
    AddressRecognizer(),
    CardRecognizer(),
    EmailRecognizer(),
)


@dataclass(frozen=True)
class Find:
    kind: str
    start: int
    end: int
    score: float
    label: str


@dataclass(frozen=True)
class Masked:
    text: str
    finds: tuple[Find, ...]
    # Kept out of repr so that logging a result doesn't print the details.
    labels: Mapping[str, str] = field(repr=False)


def mask(
    text: str,
    recognizers: Sequence[EntityRecognizer] = (*RULES, NameRecognizer()),
    threshold: float = THRESHOLD,
    also: Mapping[str, str] = MappingProxyType({}),
    leave: Collection[str] = (),
) -> Masked:
    """`also` hides more: the text and what kind of detail it is. `leave` keeps found details
    visible. Both are corrections by a person who looked at the result."""
    results = [
        result
        for recognizer in recognizers
        for result in recognizer.analyze(text, recognizer.supported_entities, None)
        if result.score >= threshold
    ]
    results += [r for r in _occurrences(text, also) if r.end > r.start]
    results += _other_copies(text, results)
    # Text that already looks like a label gets one of its own. Otherwise a "[CNIC_1]" typed by
    # someone else would turn into a real number when the answer is restored.
    results += [
        RecognizerResult("LABEL_LOOKALIKE", *match.span(), 1.0)
        for match in label.LABEL.finditer(text)
    ]

    pieces, finds = [], []
    label_of: dict[tuple[str, str], str] = {}
    counts: Counter[str] = Counter()
    position = 0
    for found in _merge(results):
        value = text[found.start : found.end]
        # Hiding wins over leaving, and what looks like a label is never left.
        if value in leave and value not in also and not label.LABEL.search(value):
            continue
        key = (found.entity_type, value)
        if key not in label_of:
            counts[found.entity_type] += 1
            label_of[key] = label.write(found.entity_type, counts[found.entity_type])
        pieces += [text[position : found.start], label_of[key]]
        finds.append(Find(found.entity_type, found.start, found.end, found.score, label_of[key]))
        position = found.end
    pieces.append(text[position:])
    return Masked("".join(pieces), tuple(finds), {name: key[1] for key, name in label_of.items()})


def restore(text: str, labels: Mapping[str, str]) -> str:
    """Put the details back. Labels that were never handed out stay as they are."""
    return label.LABEL.sub(lambda match: labels.get(label.tidy(match), match[0]), text)


class StreamRestorer:
    """Restores an answer that arrives in pieces, giving the same text as restoring it whole."""

    def __init__(self, labels: Mapping[str, str]):
        self._labels = labels
        self._held = ""

    def feed(self, piece: str) -> str:
        """Everything that is safe to show so far. The start of a label is held back."""
        text = self._held + piece
        cut = label.unfinished_from(text)
        self._held = text[cut:]
        return restore(text[:cut], self._labels)

    def finish(self) -> str:
        held, self._held = self._held, ""
        return restore(held, self._labels)


def _other_copies(text: str, results: list[RecognizerResult]) -> list[RecognizerResult]:
    """The same details elsewhere in the text, where the recognizer didn't see them."""
    details = {text[r.start : r.end]: r.entity_type for r in results if r.entity_type != "PERSON"}
    copies = _occurrences(text, details)
    # Names also count in capitals or small letters, but only as whole words: not "Ali" in "Alice".
    lowered = _lower(text)
    names = {lowered[r.start : r.end]: "PERSON" for r in results if r.entity_type == "PERSON"}
    copies += [
        copy
        for copy in _occurrences(lowered, names)
        if not (
            text[copy.start - 1 : copy.start].isalnum() or text[copy.end : copy.end + 1].isalnum()
        )
    ]
    return copies


def _occurrences(text: str, kinds: Mapping[str, str]) -> list[RecognizerResult]:
    # One pass per length stays quick with thousands of details, where searching for each doesn't.
    return [
        RecognizerResult(kinds[text[start : start + length]], start, start + length, THRESHOLD)
        for length in {len(value) for value in kinds}
        for start in range(len(text) - length + 1)
        if text[start : start + length] in kinds
    ]


def _lower(text: str) -> str:
    """Lower case without changing the length, which str.lower() does for a few letters."""
    return "".join(low if len(low := char.lower()) == 1 else char for char in text)


def _merge(results: list[RecognizerResult]) -> list[RecognizerResult]:
    """Join overlapping finds into one that covers them all, named after the surest."""
    merged: list[RecognizerResult] = []
    for result in sorted(results, key=lambda r: (r.start, r.end)):
        if not merged or result.start >= merged[-1].end:
            merged.append(result)
            continue
        last = merged[-1]
        surest = max(last, result, key=lambda r: (r.score, r.end - r.start))
        merged[-1] = RecognizerResult(
            surest.entity_type, last.start, max(last.end, result.end), surest.score
        )
    return merged
