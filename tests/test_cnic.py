import time

import pytest

from mask_before_send.pakistan import CnicRecognizer
from mask_before_send.recognizer import LIKELY, MISTYPED, UNLIKELY

recognizer = CnicRecognizer()


def found(text):
    return [(text[r.start : r.end], r.score) for r in recognizer.analyze(text, ["PK_CNIC"])]


@pytest.mark.parametrize(
    "number",
    [
        "35202-0000000-0",
        "35202 0000000 0",
        "35202 - 0000000 - 0",
        "35202\u20130000000\u20130",
        "35202\u00a00000000\u00a00",
        "35202-\n0000000-0",
        "35202/0000000/0",
        "35202.0000000.0",
        "35202_0000000_0",
        "35202--0000000--0",
        "۳۵۲۰۲-۰۰۰۰۰۰۰-۰",
        "35202\u200e-\u200e0000000\u200e-\u200e0",
    ],
)
def test_separated_number_needs_no_other_word(number):
    assert found(f"Sara Example, {number}, Lahore") == [(number, LIKELY)]


@pytest.mark.parametrize(
    "text",
    [
        "CNIC: 3520200000000",
        "cnic no 3520200000000",
        "NICOP 3520200000000",
        "my ID card number is 3520200000000",
        "mera shanakhti card 3520200000000 hai",
        "mera shinakhti card number 3520200000000 hai",
        "3520200000000 is my CNIC",
        "شناختی کارڈ نمبر 3520200000000",
        "شناختي كارڈ 3520200000000",
        "CNIC3520200000000",
        "CNIC 35202-00000000",
    ],
)
def test_bare_number_counts_when_a_word_is_nearby(text):
    [(_, score)] = found(text)
    assert score == LIKELY


@pytest.mark.parametrize(
    "text",
    ["sent at 1767052800000", "barcode 8964000000000", "the nice 3520200000000", ""],
)
def test_bare_number_without_a_word_stays_unlikely(text):
    assert all(score == UNLIKELY for _, score in found(text))


@pytest.mark.parametrize(
    "text",
    [
        "35202-0000000-00",
        "135202-0000000-0",
        "CNIC 35202000000",
        "CNIC 352020000000000",
        "order 352020000000",
        "35202\n0000000\n0",
    ],
)
def test_other_lengths_and_columns_are_not_cnics(text):
    assert found(text) == []


@pytest.mark.parametrize(
    "number", ["35202-000000-0", "35202-0000000-00", "352020000000", "35202000000000"]
)
def test_one_digit_off_is_still_hidden_after_the_word(number):
    assert found(f"CNIC no: {number}, Lahore") == [(number, MISTYPED)]


def test_every_number_in_a_list_is_found():
    assert len(found("35202-0000000-0, 35202-0000000-1\n35202-0000000-2")) == 3


@pytest.mark.parametrize(
    "text", ["1-35202-0000000-0", "1.35202-0000000-0", "a)35202-0000000-0-Lahore"]
)
def test_number_stuck_to_other_text(text):
    assert found(text) == [("35202-0000000-0", LIKELY)]


def test_other_entities_are_ignored():
    assert recognizer.analyze("35202-0000000-0", ["EMAIL_ADDRESS"]) == []


@pytest.mark.parametrize("piece", ["3", "35202-", "35202 ", "35202-0000000-0 ", "- "])
def test_long_hostile_text_is_quick(piece):
    text = piece * (500_000 // len(piece))
    started = time.perf_counter()
    recognizer.analyze(text, ["PK_CNIC"])
    assert time.perf_counter() - started < 5
