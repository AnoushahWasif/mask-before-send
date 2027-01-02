import time

import pytest

from mask_before_send.pakistan import IbanRecognizer
from mask_before_send.recognizer import LIKELY

recognizer = IbanRecognizer()


def found(text):
    return [(text[r.start : r.end], r.score) for r in recognizer.analyze(text, ["PK_IBAN"])]


def test_label_stuck_to_the_number():
    assert found("IBANPK36SCBL0000001123456702") == [("PK36SCBL0000001123456702", 1.0)]


# The example IBAN from the public IBAN registry, not a real account.
@pytest.mark.parametrize(
    "iban",
    [
        "PK36SCBL0000001123456702",
        "PK36 SCBL 0000 0011 2345 6702",
        "PK36-SCBL-0000-0011-2345-6702",
        "PK36/SCBL/0000/0011/2345/6702",
        "PK36  SCBL  0000001123456702",
        "pk36scbl0000001123456702",
        "PK۳۶SCBL۰۰۰۰۰۰۱۱۲۳۴۵۶۷۰۲",
    ],
)
def test_valid_iban(iban):
    assert found(f"send to {iban} please") == [(iban, 1.0)]


@pytest.mark.parametrize(
    "iban",
    [
        "PK37SCBL0000001123456702",
        "PK36SCBL000000112345670",
        "PK36SCBL00000011234567021",
        "PK36 SCBL 0000 0011 2345 670",
    ],
)
def test_mistyped_iban_is_still_hidden(iban):
    assert found(f"IBAN {iban}, thanks") == [(iban, LIKELY)]


def test_mistyped_bank_identifier_with_a_digit_is_still_hidden():
    iban = "PK36 5CBL 0000 0011 2345 6702"
    assert found(f"IBAN {iban}, thanks") == [(iban, LIKELY)]


@pytest.mark.parametrize(
    "text",
    [
        "DE89370400440532013000",
        "PK36 is a flight",
        "SPK36SCBL0000001123456702",
        "PK 12 April 2026",
        "",
    ],
)
def test_other_text(text):
    assert found(text) == []


@pytest.mark.parametrize("piece", ["PK36", "PK36SCBL", "PK36 SCBL 0000 0011 ", "P"])
def test_long_hostile_text_is_quick(piece):
    text = piece * (500_000 // len(piece))
    started = time.perf_counter()
    recognizer.analyze(text, ["PK_IBAN"])
    assert time.perf_counter() - started < 5
