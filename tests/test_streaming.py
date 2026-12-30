import time

import pytest
from hypothesis import given
from hypothesis import strategies as st

from mask_before_send import StreamRestorer, restore

LABELS = {"[CNIC_1]": "35202-0000000-0", "[PHONE_1]": "[CNIC_1]", "[TEXT_1]": "\\["}

PIECES = st.sampled_from(
    ["[CNIC_1]", "[cnic 1]", r"\[CNIC\_1\]", r"\[CNIC_1]", "[PHONE_1]", "[TEXT_1]", "[CNIC_9]"]
    + ["[", "]", "\\", "\\[", "\\]", "CNIC", "[CN", "_", "1", "000001", " ", "\n", "سارہ", "[note]"]
)


def stream(pieces):
    restorer = StreamRestorer(LABELS)
    return "".join([restorer.feed(piece) for piece in pieces] + [restorer.finish()])


@given(st.lists(PIECES | st.text(max_size=3), max_size=12).map("".join), st.data())
def test_any_cut_gives_the_same_as_the_whole(text, data):
    cuts = data.draw(st.lists(st.integers(0, len(text)), max_size=8).map(sorted))
    edges = [0, *cuts, len(text)]
    pieces = [text[a:b] for a, b in zip(edges, edges[1:], strict=False)]
    assert stream(pieces) == restore(text, LABELS)


@given(st.lists(PIECES, max_size=12).map("".join))
def test_one_character_at_a_time(text):
    assert stream(text) == restore(text, LABELS)


def test_only_a_possible_label_is_held_back():
    restorer = StreamRestorer(LABELS)
    assert restorer.feed("Your number is [CN") == "Your number is "
    assert restorer.feed("IC_1") == ""
    assert restorer.feed("], thanks") == "35202-0000000-0, thanks"
    assert restorer.finish() == ""


@pytest.mark.parametrize("text", ["see [note", "a [1", "[CNIC-", "[TABLE"])
def test_other_brackets_are_not_held(text):
    assert StreamRestorer(LABELS).feed(text) == text


def test_an_answer_that_stops_inside_a_label_is_shown_as_it_came():
    assert stream(["call [PHO"]) == "call [PHO"


def test_many_small_pieces_are_quick():
    started = time.perf_counter()
    stream("word [CNIC_1] " * 5000)
    assert time.perf_counter() - started < 10
