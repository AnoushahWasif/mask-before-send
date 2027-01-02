import time

import pytest
from conftest import mask_with_rules as mask
from hypothesis import given
from hypothesis import strategies as st
from presidio_analyzer import RecognizerResult

import mask_before_send
from mask_before_send import restore
from mask_before_send.masking import _merge

CNIC = "35202-0000000-0"
PHONE = "0300-0000000"
IBAN = "PK36SCBL0000001123456702"

# Bits that have a chance of confusing each other when they end up side by side.
PIECES = st.sampled_from(
    [CNIC, PHONE, IBAN, "۳۵۲۰۲-۰۰۰۰۰۰۰-۰", "CNIC ", "[CNIC_1]", "[cnic 1]", "[PHONE_", "[TEXT_1]"]
    + ["[", "]", "_1]", "\\", "\\[", "1", "0", "-", " ", "\n", "\u200f", "سارہ", "😀"]
)
TEXTS = st.lists(PIECES | st.text(max_size=4), max_size=12).map("".join)


def test_details_become_labels():
    masked = mask(f"CNIC {CNIC}, call {PHONE} or 0321-0000000. IBAN {IBAN}")
    assert masked.text == "CNIC [CNIC_1], call [PHONE_1] or [PHONE_2]. IBAN [IBAN_1]"
    assert masked.labels["[PHONE_2]"] == "0321-0000000"


def test_same_detail_gets_the_same_label():
    assert mask(f"{PHONE}, again {PHONE}").text == "[PHONE_1], again [PHONE_1]"


def test_finds_point_into_the_original():
    text = f"شناختی کارڈ {CNIC}"
    [find] = mask(text).finds
    assert text[find.start : find.end] == CNIC
    assert (find.kind, find.label) == ("PK_CNIC", "[CNIC_1]")


def test_every_copy_of_a_detail_is_hidden():
    masked = mask(f"{CNIC}{CNIC} and {CNIC}")
    assert masked.text == "[CNIC_1][CNIC_1] and [CNIC_1]"


def test_a_backslash_before_a_detail_survives():
    masked = mask(rf"\{PHONE}")
    assert restore(masked.text, masked.labels) == rf"\{PHONE}"


def test_text_without_details_is_unchanged():
    assert mask("Nothing here.").text == "Nothing here."
    assert mask("").text == ""


@given(TEXTS)
def test_masking_then_restoring_gives_the_same_text(text):
    masked = mask(text)
    assert restore(masked.text, masked.labels) == text


@given(TEXTS)
def test_no_hidden_detail_is_left_where_it_was_found(text):
    masked = mask(text)
    rest = masked.text
    for find in masked.finds:
        before, _, rest = rest.partition(find.label)
        assert text[find.start : find.end] not in before


def test_a_label_typed_by_someone_else_does_not_become_a_real_number():
    masked = mask(f"[CNIC_1] {CNIC}")
    assert masked.text == "[TEXT_1] [CNIC_1]"
    assert restore("They wrote [TEXT_1].", masked.labels) == "They wrote [CNIC_1]."


@pytest.mark.parametrize(
    "written", ["[CNIC_1]", "[cnic_1]", "[CNIC 1]", "[ CNIC_1 ]", r"\[CNIC\_1\]", "[CNIC_۱]"]
)
def test_labels_copied_loosely_still_restore(written):
    assert restore(f"Yours is {written}.", {"[CNIC_1]": CNIC}) == f"Yours is {CNIC}."


@pytest.mark.parametrize("written", ["[CNIC_2]", "[CNIC_11]", "[NAME_1]", "CNIC_1", "[Table 1]"])
def test_anything_else_stays(written):
    assert restore(written, {"[CNIC_1]": CNIC}) == written


def test_logging_a_result_does_not_show_details():
    assert CNIC not in repr(mask(f"CNIC {CNIC}"))


def test_a_failing_recognizer_gives_no_text_at_all():
    class Broken:
        supported_entities = ["PK_CNIC"]

        def analyze(self, *_):
            raise RuntimeError("model gone")

    with pytest.raises(RuntimeError):
        mask_before_send.mask(f"CNIC {CNIC}", recognizers=[Broken()])


def test_overlapping_finds_are_joined():
    joined = _merge(
        [
            RecognizerResult("PK_PHONE", 4, 12, 0.6),
            RecognizerResult("PK_IBAN", 0, 8, 1.0),
            RecognizerResult("PK_CNIC", 12, 20, 0.85),
        ]
    )
    assert [(r.entity_type, r.start, r.end) for r in joined] == [
        ("PK_IBAN", 0, 12),
        ("PK_CNIC", 12, 20),
    ]


def test_a_big_list_of_details_is_quick():
    text = "\n".join(f"CNIC 35202-{i:07d}-1, 0300-{i:07d}" for i in range(5000))
    started = time.perf_counter()
    masked = mask(text)
    assert restore(masked.text, masked.labels) == text
    assert len(masked.labels) == 10_000
    assert time.perf_counter() - started < 10


def test_what_a_person_adds_is_hidden_everywhere():
    masked = mask("PIN 4821, yes 4821", also={"4821": "OTHER"})
    assert masked.text == "PIN [DETAIL_1], yes [DETAIL_1]"
    assert restore(masked.text, masked.labels) == "PIN 4821, yes 4821"


def test_leaving_a_detail_only_counts_for_exactly_that_detail():
    assert mask(f"{PHONE} {CNIC}", leave={PHONE}).text == f"{PHONE} [CNIC_1]"
    assert mask(f"{PHONE} {CNIC}", leave={PHONE[:5], "", " "}).text == "[PHONE_1] [CNIC_1]"


def test_hiding_wins_over_leaving():
    assert mask(f"call {PHONE}", also={PHONE: "PK_PHONE"}, leave={PHONE}).text == "call [PHONE_1]"
    assert mask(f"call {PHONE} x", also={f"{PHONE} x": "OTHER"}, leave={PHONE}).text[:6] == "call ["


def test_a_label_lookalike_cannot_be_left():
    masked = mask(f"[CNIC_1] {CNIC}", leave={"[CNIC_1]"})
    assert restore(masked.text, masked.labels) == f"[CNIC_1] {CNIC}"
    assert "[TEXT_1]" in masked.text


@given(TEXTS, st.lists(PIECES, max_size=3), st.lists(PIECES, max_size=3))
def test_corrections_never_break_restoring(text, also, leave):
    masked = mask(text, also=dict.fromkeys(also, "OTHER"), leave=leave)
    assert restore(masked.text, masked.labels) == text
