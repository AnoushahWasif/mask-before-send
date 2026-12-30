import json
import re
import sys
from pathlib import Path

import pytest

BENCH = Path(__file__).parent.parent / "bench"
sys.path.insert(0, str(BENCH))

import make  # noqa: E402
import score  # noqa: E402

ROW = {"id": "x", "language": "en", "text": "call 0360-0000000 now", "spans": [[5, 17, "phone"]]}


@pytest.mark.parametrize("split", ["tune", "test"])
def test_files_are_what_the_generator_writes(split):
    assert (BENCH / f"data/{split}.jsonl").read_text("utf-8") == make.write(split)


@pytest.mark.parametrize("split", ["tune", "test"])
def test_files_match_their_hashes(split):
    assert len(score.load(split)) == 222


def test_a_changed_file_is_refused(tmp_path, monkeypatch):
    (tmp_path / "test.jsonl").write_text("{}\n")
    (tmp_path / "sha256.json").write_text(json.dumps({"test": "0" * 64}))
    monkeypatch.setattr(score, "DATA", tmp_path)
    with pytest.raises(SystemExit, match="changed"):
        score.load("test")


def test_sets_share_no_sentence_and_no_name():
    def lines(split):
        files = (BENCH / "templates").glob(f"{split}.*.txt")
        return {line for file in files for line in file.read_text("utf-8").splitlines()}

    assert not lines("tune") & lines("test")
    for names in (make.FIRST, make.LAST, make.FIRST_UR, make.LAST_UR):
        assert not set(names["tune"]) & set(names["test"])


@pytest.mark.parametrize("split", ["tune", "test"])
def test_numbers_come_from_unused_ranges(split):
    shapes = {
        "phone": r"(\+92|0092|0) ?(3[689]|42[- ]0).*",
        "cnic": r"0.*",
        "iban": r"PK\d\d ?ZZZZ.*",
        "passport": r"ZZ.*",
        "email": r".*@example\.com",
    }
    for row in score.load(split):
        for start, end, kind in row["spans"]:
            value = "".join(str(int(c)) if c.isdigit() else c for c in row["text"][start:end])
            assert re.fullmatch(shapes.get(kind, ".*"), value), row["id"]


@pytest.mark.parametrize(
    ("spans", "missed", "false_alarms"),
    [
        ([(5, 17)], 0, 0),
        ([(0, 21)], 0, 0),
        ([(5, 9), (10, 17)], 0, 0),
        ([(5, 16)], 1, 0),
        ([], 1, 0),
        ([(18, 21)], 1, 1),
    ],
)
def test_only_full_cover_counts_as_hidden(spans, missed, false_alarms):
    result = score.score([ROW], lambda text: spans)
    assert result["missed"] == [missed, 1]
    assert result["messages_with_a_miss"] == [missed, 1]
    assert result["false_alarms"] == [false_alarms, 1]
