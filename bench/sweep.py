import score
from mask_before_send import RULES, mask
from mask_before_send.names import NameRecognizer, load_model

real = load_model()
rows = score.load("tune")
SETS = [["person"], ["person", "address"], ["person", "organization", "location"],
        ["person", "address", "phone number", "email"], ["person name"], ["first name", "person"]]
for labels in SETS:
    memo = {}

    class Model:
        def predict_entities(self, text, _, threshold):
            if text not in memo:
                memo[text] = real.predict_entities(text, labels, threshold=0.1)
            keep = [e for e in memo[text] if e["score"] >= least and e["label"] in ("person", "person name", "first name")]
            return [{**e, "score": max(e["score"], 0.5)} for e in keep]

    for least in (0.1, 0.2, 0.3, 0.4, 0.5):
        r = score.score(rows, lambda t: [(f.start, f.end) for f in mask(t, (*RULES, NameRecognizer(Model()))).finds])
        print("SWEEP", labels, least, "missed", r["missed"][0], {k: v[0] for k, v in r["by_language"].items()}, "false", r["false_alarms"][0], flush=True)
        if least in (0.2, 0.3): print("SWEEP   ", sorted({d.split(" in ")[0] for d in r["details"]}))
