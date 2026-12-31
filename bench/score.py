"""Score a tool on the benchmark: python bench/score.py TOOL [--details]

A detail is hidden only if every letter and digit of it is covered. The test set is locked: it is
meant to be scored once, so it needs --test.
"""

import argparse
import hashlib
import json
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

DATA = Path(__file__).parent / "data"
Spans = list[tuple[int, int]]


def ours() -> Callable[[str], Spans]:
    from mask_before_send import mask

    return lambda text: [(find.start, find.end) for find in mask(text).finds]


def rules() -> Callable[[str], Spans]:
    """Without the name model."""
    from mask_before_send import RULES, mask

    return lambda text: [(find.start, find.end) for find in mask(text, RULES).finds]


def presidio(skip: tuple[str, ...] = ()) -> Callable[[str], Spans]:
    """Presidio as it comes: English, its own rules, its default language model."""
    from presidio_analyzer import AnalyzerEngine

    engine = AnalyzerEngine()
    return lambda text: [
        (r.start, r.end) for r in engine.analyze(text, language="en") if r.entity_type not in skip
    ]


TOOLS = {
    "ours": ours,
    "rules": rules,
    "presidio": presidio,
    "presidio-nodates": lambda: presidio(("DATE_TIME", "URL", "NRP")),
}


def load(split: str) -> list[dict]:
    raw = (DATA / f"{split}.jsonl").read_bytes()
    expected = json.loads((DATA / "sha256.json").read_text())[split]
    if hashlib.sha256(raw).hexdigest() != expected:
        raise SystemExit(f"{split}.jsonl has changed since it was frozen")
    return [json.loads(line) for line in raw.decode().splitlines()]


def score(rows: list[dict], find: Callable[[str], Spans]) -> dict:
    kinds = defaultdict(lambda: [0, 0])
    languages = defaultdict(lambda: [0, 0])
    leaked, false_alarms = 0, 0
    details = []
    for row in rows:
        text = row["text"]
        spans = find(text)
        covered = {i for start, end in spans for i in range(start, end)}
        missed_here = 0
        for start, end, kind in row["spans"]:
            missed = any(text[i].isalnum() and i not in covered for i in range(start, end))
            missed_here += missed
            if missed:
                details.append(f"missed {kind} `{text[start:end]}` in {row['id']}")
            for table, key in ((kinds, kind), (languages, row["language"])):
                table[key][0] += missed
                table[key][1] += 1
        leaked += missed_here > 0
        for start, end in spans:
            if all(end <= s or start >= e for s, e, _ in row["spans"]):
                false_alarms += 1
                details.append(f"false alarm `{text[start:end]}` in {row['id']}")
    missed, total = (sum(column) for column in zip(*languages.values(), strict=True))
    return {
        "missed": [missed, total],
        "messages_with_a_miss": [leaked, sum(bool(row["spans"]) for row in rows)],
        "false_alarms": [false_alarms, len(rows)],
        "by_language": dict(languages),
        "by_kind": dict(sorted(kinds.items())),
        "details": details,
    }


def show(tool: str, split: str, result: dict) -> str:
    def share(pair):
        return f"{pair[0]} of {pair[1]} ({pair[0] / pair[1]:.0%})"

    lines = [f"### {tool} on the {split} set", "", "| | Missed |", "|---|---|"]
    lines.append(f"| **All details** | **{share(result['missed'])}** |")
    lines.append(f"| Messages with at least one miss | {share(result['messages_with_a_miss'])} |")
    for table in ("by_language", "by_kind"):
        lines += [f"| {key} | {share(pair)} |" for key, pair in result[table].items()]
    lines += ["", "False alarms: {} in {} messages".format(*result["false_alarms"]), ""]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tool", choices=TOOLS)
    parser.add_argument("--test", action="store_true", help="score the locked test set")
    parser.add_argument("--details", action="store_true", help="list misses and false alarms")
    args = parser.parse_args()
    split = "test" if args.test else "tune"
    result = score(load(split), TOOLS[args.tool]())
    print(show(args.tool, split, result))
    if args.details:
        print("\n".join(f"- {line}" for line in result["details"]))
