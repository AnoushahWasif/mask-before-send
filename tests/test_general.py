import time

import pytest
from conftest import mask_with_rules as mask

from mask_before_send.general import CardRecognizer, EmailRecognizer
from mask_before_send.recognizer import LIKELY, MISTYPED, UNLIKELY


def found(recognizer, text):
    return [
        (text[r.start : r.end], r.score)
        for r in recognizer.analyze(text, recognizer.supported_entities)
    ]


@pytest.mark.parametrize(
    "address",
    [
        "sara@example.com",
        "sara.example+bills@mail.example.com.pk",
        "SARA_1@EXAMPLE.COM",
        "o'sara@example.com",
        "سارہ@example.com",
        "sara@مثال.com",
        "sara@example.xn--mgbai9azgqp6j",
        "sara\u200e@example.com",
    ],
)
def test_email(address):
    assert found(EmailRecognizer(), f"write to {address}, please") == [(address, LIKELY)]


@pytest.mark.parametrize("text", ["@sara", "sara@home", "5 @ 3.50", "a@b.1", ""])
def test_not_email(text):
    assert found(EmailRecognizer(), text) == []


def test_email_at_the_end_of_a_sentence():
    assert found(EmailRecognizer(), "It's sara@example.com.") == [("sara@example.com", LIKELY)]


# Test numbers the card networks publish, not real cards.
@pytest.mark.parametrize(
    "number",
    [
        "4242424242424242",
        "4242 4242 4242 4242",
        "5555-5555-5555-4444",
        "۴۲۴۲ ۴۲۴۲ ۴۲۴۲ ۴۲۴۲",
    ],
)
def test_card(number):
    assert found(CardRecognizer(), f"paid with {number} today") == [(number, LIKELY)]


def test_card_with_a_typo_counts_when_named():
    number = "4242 4242 4242 4243"
    assert found(CardRecognizer(), f"my card {number}") == [(number, MISTYPED)]
    assert found(CardRecognizer(), f"tracking {number}") == []


def test_other_lengths_need_a_word():
    number = "378282246310005"
    assert found(CardRecognizer(), f"ref {number}") == [(number, UNLIKELY)]
    assert found(CardRecognizer(), f"card {number}") == [(number, LIKELY)]


def test_card_after_the_word_id_is_hidden_whole():
    assert mask("ID card and 4242 4242 4242 4242").text == "ID card and [CARD_1]"


@pytest.mark.parametrize("piece", ["a", "a@", "a.", "4", "4242 ", "a@a."])
@pytest.mark.parametrize("recognizer", [EmailRecognizer(), CardRecognizer()])
def test_long_hostile_text_is_quick(recognizer, piece):
    text = piece * (200_000 // len(piece))
    started = time.perf_counter()
    recognizer.analyze(text, recognizer.supported_entities)
    assert time.perf_counter() - started < 5
