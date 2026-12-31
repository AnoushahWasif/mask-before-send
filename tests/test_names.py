import re
import sys

import pytest

from mask_before_send import RULES, NamesNotAvailable, mask, restore
from mask_before_send.names import NameRecognizer, load_model


class FakeModel:
    """Knows one name and, like the real one, sees only the first 384 words."""

    def __init__(self, name="Sara"):
        self.name, self.texts = name, []

    def predict_entities(self, text, labels, threshold):
        self.texts.append(text)
        words = list(re.finditer(r"\w+|[^\w\s]", text))
        seen = text[: words[383].end()] if len(words) > 384 else text
        return [
            {"start": m.start(), "end": m.end(), "label": labels[0], "score": threshold}
            for m in re.finditer(rf"\b{re.escape(self.name)}\b", seen)
        ]


def with_names(text, model=None):
    return mask(text, (*RULES, NameRecognizer(model or FakeModel())))


def test_name_becomes_a_label():
    masked = with_names("Sara, call 0360-0000000")
    assert masked.text == "[PERSON_1], call [PHONE_1]"
    assert restore(masked.text, masked.labels) == "Sara, call 0360-0000000"


@pytest.mark.parametrize("words_before", [0, 100, 148, 149, 150, 151, 270, 383, 384, 5000])
def test_name_is_found_anywhere_in_a_long_text(words_before):
    assert "Sara" not in with_names("word " * words_before + "Sara" + " word" * 200).text


def test_name_on_the_edge_of_a_window_is_whole_in_one_of_them():
    for before in range(110, 155):
        model = FakeModel("Sara Example")
        masked = with_names("word " * before + "Sara Example" + " word" * 100, model)
        assert masked.text.count("[PERSON_1]") == 1, before


def test_other_spellings_of_a_found_name_are_hidden_too():
    masked = with_names("Sara said so. SARA! sara? Sarai and Kisara stay.")
    assert masked.text == "[PERSON_1] said so. [PERSON_2]! [PERSON_3]? Sarai and Kisara stay."


def test_text_without_words():
    model = FakeModel()
    assert with_names("", model).text == ""
    assert with_names(" \n ", model).text == " \n "
    assert model.texts == []


def test_without_the_model_nothing_is_returned(monkeypatch):
    load_model.cache_clear()
    monkeypatch.setitem(sys.modules, "gliner", None)
    with pytest.raises(NamesNotAvailable, match="RULES"):
        mask("Sara")


@pytest.mark.model
class TestRealModel:
    @pytest.mark.parametrize(
        "text",
        [
            "Dear Sara Khan, your parcel is here.",
            "mera naam Sara Khan hai aur mein Lahore mein rehti hoon",
            "میرا نام سارہ خان ہے۔",
        ],
    )
    def test_name(self, text):
        masked = mask(text)
        assert "[PERSON_1]" in masked.text
        assert "Khan" not in masked.text and "خان" not in masked.text
        assert restore(masked.text, masked.labels) == text

    @pytest.mark.parametrize(
        "filler", ["بجلی کا بل ادا کر دیا گیا ہے۔ ", "TID 98765432101, ", "a-1.b/2 "]
    )
    @pytest.mark.parametrize("times", [40, 400])
    def test_end_of_a_long_text(self, filler, times):
        assert "Khan" not in mask(filler * times + "\nMy name is Sara Khan.").text
