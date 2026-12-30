import pytest

from mask_before_send.normalise import normalise


def test_plain_text_is_unchanged():
    clean = normalise("CNIC 35202-0000000-0")
    assert clean.text == "CNIC 35202-0000000-0"
    assert clean.original_span(5, 20) == (5, 20)


@pytest.mark.parametrize("digits", ["۰۱۲۳۴۵۶۷۸۹", "٠١٢٣٤٥٦٧٨٩", "０１２３４５６７８９"])
def test_digits_of_other_scripts_become_plain(digits):
    assert normalise(digits).text == "0123456789"


@pytest.mark.parametrize("dash", ["\u2010", "\u2011", "\u2013", "\u2014", "\u2212"])
def test_dashes_become_plain(dash):
    assert normalise(f"1{dash}2").text == "1-2"


def test_invisible_marks_are_dropped_but_covered_by_the_span():
    text = "x \u200f12\u200e34\u200f y"
    clean = normalise(text)
    assert clean.text == "x 1234 y"
    start, end = clean.original_span(2, 6)
    assert text[start:end] == "12\u200e34"


def test_arabic_keyboard_letters_match_urdu_ones():
    assert normalise("شناختي كارڈ").text == "شناختی کارڈ"


def test_characters_outside_the_basic_plane_keep_positions():
    text = "😀 ۱۲"
    clean = normalise(text)
    assert text[slice(*clean.original_span(2, 4))] == "۱۲"


def test_empty_text():
    assert normalise("").text == ""
