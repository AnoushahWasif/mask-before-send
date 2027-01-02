import time

import pytest

from mask_before_send.pakistan import PhoneRecognizer
from mask_before_send.recognizer import LIKELY, UNLIKELY

recognizer = PhoneRecognizer()


def found(text):
    return [(text[r.start : r.end], r.score) for r in recognizer.analyze(text, ["PK_PHONE"])]


@pytest.mark.parametrize(
    "number",
    [
        "03000000000",
        "0300-0000000",
        "0300/0000000",
        "0300_0000000",
        "0300--0000000",
        "092 300 0000000",
        "0300 000 00 00",
        "+923000000000",
        "+92 300 0000000",
        "+92 (0)300 0000000",
        "(+92) 300 0000000",
        "00923000000000",
        "923000000000",
        "۰۳۰۰۰۰۰۰۰۰۰",
        "0300\u200e-\u200e0000000",
        "042-35000000",
        "(042) 35000000",
        "+92 42 35000000",
        "021 3500 0000",
        "0544-600000",
        "022-2000000",
    ],
)
def test_usual_ways_of_writing(number):
    assert found(f"Sara Example, {number}, Lahore") == [(number, LIKELY)]


@pytest.mark.parametrize("text", ["call 3000000000", "فون 3000000000", "phone 0423500000"])
def test_bare_number_counts_when_a_word_is_nearby(text):
    [(_, score)] = found(text)
    assert score == LIKELY


@pytest.mark.parametrize("text", ["order 3000000000", "ref 0423500000"])
def test_bare_number_without_a_word_stays_unlikely(text):
    [(_, score)] = found(text)
    assert score == UNLIKELY


@pytest.mark.parametrize(
    "text",
    [
        "05-10-2026 1430",
        "03-10-2026 143",
        "2026-12-30 03:00",
        "Rs 3,000,000,000",
        "35202-0000000-0",
        "0300-000000",
        "0300-00000000",
        "UAN 021-111-222-333",
        "",
    ],
)
def test_dates_amounts_and_other_numbers(text):
    assert found(text) == []


@pytest.mark.parametrize("text", ["1.03000000000", "1-0300-0000000", "2)0300-0000000"])
def test_numbered_list_without_a_space(text):
    [(_, score)] = found(text)
    assert score == LIKELY


def test_two_numbers_side_by_side():
    assert len(found("0300-0000000 / 0321-0000000")) == 2
    assert len(found("0300-0000000/0321-0000000")) == 2
    assert len(found("0300-0000000, 0321-0000000")) == 2
    assert len(found("0300-0000000 0321-0000000")) == 2


@pytest.mark.parametrize("piece", ["0", "3", "0300 ", "+92", "(0300) ", "- ", "042-"])
def test_long_hostile_text_is_quick(piece):
    text = piece * (500_000 // len(piece))
    started = time.perf_counter()
    recognizer.analyze(text, ["PK_PHONE"])
    assert time.perf_counter() - started < 5


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("Usman Ali (0304-0000000) called", "0304-0000000"),
        ("Usman Ali (+92 304 0000000) called", "+92 304 0000000"),
        ("Office (042-35000000), ask for Hira", "042-35000000"),
        ("Office (042) 35000000, ask for Hira", "(042) 35000000"),
        ("Call (0304) 0000000 now", "(0304) 0000000"),
        ("Office ((042) 35000000)", "(042) 35000000"),
    ],
)
def test_takes_only_a_bracket_that_belongs_to_the_number(text, number):
    [(start, end, _)] = PhoneRecognizer().find(text)
    assert text[start:end] == number
