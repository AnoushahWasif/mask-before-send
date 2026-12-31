"""Try a name-finding model on the tuning set: python bench/try_names.py MODEL [REVISION]

Used once to choose a model. It never reads the test set.
"""

import sys
import time

import score

PERSON = {"per", "person", "private_person", "nep", "name"}
ADDRESS = {"address", "private_address"}


def load(model: str, revision: str | None):
    """A function from text to (start, end, kind, score)."""
    if "gliner" in model:
        from gliner import GLiNER

        tagger = GLiNER.from_pretrained(model, revision=revision)
        return lambda text: [
            (e["start"], e["end"], e["label"], e["score"])
            for e in tagger.predict_entities(text, ["person", "address"], threshold=0.1)
        ]
    from transformers import pipeline

    tagger = pipeline(
        "token-classification", model=model, revision=revision, aggregation_strategy="simple"
    )
    print("labels:", sorted(set(tagger.model.config.id2label.values())), "\n")

    def find(text):
        found = []
        for e in tagger(text):
            kind = e["entity_group"].lower()
            kind = "person" if kind in PERSON else "address" if kind in ADDRESS else None
            if kind:
                found.append((e["start"], e["end"], kind, float(e["score"])))
        return found

    return find


def main(model: str, revision: str | None = None) -> None:
    rows = score.load("tune")
    find = load(model, revision)
    started = time.perf_counter()
    found = {row["text"]: find(row["text"]) for row in rows}
    each = (time.perf_counter() - started) / len(rows)
    print(f"### {model}\n\n{each * 1000:.0f} ms per message\n")
    print("| Least score | Names missed: en | roman | ur | Addresses missed | False alarms |")
    print("|---|---|---|---|---|---|")
    for least in (0.1, 0.3, 0.5, 0.7):
        cells = []

        def spans(text, least=least):
            return [(s, e) for s, e, _, value in found[text] if value >= least]

        for language in ("en", "roman", "ur"):
            part = [
                {**row, "spans": [s for s in row["spans"] if s[2] == "person"]}
                for row in rows
                if row["language"] == language
            ]
            cells.append("{} of {}".format(*score.score(part, spans)["missed"]))
        whole = score.score(rows, spans)
        cells.append("{} of {}".format(*whole["by_kind"]["address"]))
        cells.append(str(whole["false_alarms"][0]))
        print(f"| {least} | {' | '.join(cells)} |")

    print("\nMissed at 0.3, one per sentence:\n")
    seen = set()
    for row in rows:
        sentence = row["id"].rsplit("-", 1)[0]
        covered = {i for s, e, _, v in found[row["text"]] if v >= 0.3 for i in range(s, e)}
        for start, end, kind in row["spans"]:
            hidden = all(i in covered for i in range(start, end) if row["text"][i].isalnum())
            if kind in ("person", "address") and not hidden and sentence not in seen:
                seen.add(sentence)
                print(f"- {kind} `{row['text'][start:end]}` in {sentence}")


if __name__ == "__main__":
    main(*sys.argv[1:])
