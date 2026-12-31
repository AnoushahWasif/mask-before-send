import time

import pytest

from mask_before_send.address import AddressRecognizer

recognizer = AddressRecognizer()


def found(text):
    return [text[r.start : r.end] for r in recognizer.analyze(text, ["ADDRESS"])]


@pytest.mark.parametrize(
    "address",
    [
        "House 12, Street 4, F-8/3, Islamabad",
        "H# 12, St 4, Gulberg III, Lahore",
        "house no. 12-B, street no 4, saddar, rawalpindi",
        "Flat 3, 2nd Floor, Example Plaza, Main Boulevard, Lahore",
        "Plot 7, Phase 6, DHA, Karachi",
        "makan number 12, gali number 4, sialkot",
        "House 12, Street 4, Green Town",
        "House 12\nStreet 4\nLahore",
        "مکان نمبر 12، گلی نمبر 4، گلبرگ، لاہور",
        "مکان نمبر ۱۲، گلی نمبر ۴، اسلام آباد",
        "فلیٹ ۳، بلاک ۵، کراچی",
    ],
)
def test_address(address):
    assert found(f"Send it to {address}") == [address]


def test_text_after_the_city_stays():
    assert found("parcel House 12, Street 4, Lahore pe bhej dein") == ["House 12, Street 4, Lahore"]


def test_two_addresses():
    text = "From House 1, Street 2, Lahore to House 3, Street 4, Karachi"
    assert found(text) == ["House 1, Street 2, Lahore", "House 3, Street 4, Karachi"]


@pytest.mark.parametrize(
    "text",
    [
        "I live in Lahore",
        "see block 5 of the form",
        "Flat 20% off in Lahore",
        "from Karachi to Lahore",
        "Room 204",
        "I came to house 5. Lahore was hot.",
        "",
    ],
)
def test_one_part_is_not_an_address(text):
    assert found(text) == []


def test_a_long_word_stuck_to_a_number_is_quick():
    started = time.perf_counter()
    found("house 1" + "a" * 100_000 + "!")
    assert time.perf_counter() - started < 5


@pytest.mark.parametrize("piece", ["house 5, ", "h", "1-", "house 1-1", "Lahore ", ", A"])
def test_long_hostile_text_is_quick(piece):
    text = piece * (200_000 // len(piece))
    started = time.perf_counter()
    recognizer.analyze(text, ["ADDRESS"])
    assert time.perf_counter() - started < 5
