"""Frozen evaluator (AGENT-BRIEF.md section 4). Do not edit after step 4.

Library:
    score(predictions, labels=None) -> dict
        predictions: list of {"id", "label", "pred", "confidence"(optional), "text"(optional)}
        labels: the intent list (default: data/intents.md). A missing or invalid
        pred counts as wrong.
CLI:
    python3 score.py runs/r0001.json      prints the report for a saved run
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def intent_labels(path=os.path.join(HERE, "data", "intents.md")):
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"\|\s*`([^`]+)`\s*\|", line)
            if m:
                out.append(m.group(1))
    return out


def score(predictions, labels=None, n_worst=15, n_pairs=5):
    labels = labels or intent_labels()
    n = len(predictions)
    correct = sum(1 for p in predictions if p.get("pred") == p["label"])
    failed = sum(1 for p in predictions if p.get("pred") not in labels)

    # confusion[true][pred]; invalid/missing preds go to column "(failed)"
    confusion = {t: {} for t in labels}
    for p in predictions:
        pred = p.get("pred") if p.get("pred") in labels else "(failed)"
        row = confusion.setdefault(p["label"], {})
        row[pred] = row.get(pred, 0) + 1

    per_intent = {}
    f1s = []
    for lab in labels:
        tp = sum(1 for p in predictions if p["label"] == lab and p.get("pred") == lab)
        fp = sum(1 for p in predictions if p["label"] != lab and p.get("pred") == lab)
        fn = sum(1 for p in predictions if p["label"] == lab and p.get("pred") != lab)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        per_intent[lab] = {"support": tp + fn, "precision": prec, "recall": rec, "f1": f1}
        f1s.append(f1)

    pairs = []
    for t, row in confusion.items():
        for pr, c in row.items():
            if pr != t and c:
                pairs.append({"true": t, "pred": pr, "count": c})
    pairs.sort(key=lambda x: (-x["count"], x["true"], x["pred"]))

    wrong = [p for p in predictions if p.get("pred") != p["label"]]
    wrong.sort(key=lambda p: -(p.get("confidence") or 0.0))
    worst = [{"id": p["id"], "text": p.get("text", ""), "label": p["label"],
              "pred": p.get("pred"), "confidence": p.get("confidence")} for p in wrong[:n_worst]]

    return {
        "n": n,
        "failed": failed,
        "accuracy": correct / n if n else 0.0,
        "macro_f1": sum(f1s) / len(f1s) if f1s else 0.0,
        "per_intent": per_intent,
        "confusion": confusion,
        "top_pairs": pairs[:n_pairs],
        "all_pairs": pairs,
        "worst": worst,
    }


def report(s):
    lines = [f"n={s['n']}  accuracy={s['accuracy']:.3f}  macro-F1={s['macro_f1']:.3f}  failed={s['failed']}",
             "top confusions (true -> predicted, count):"]
    for p in s["top_pairs"]:
        lines.append(f"  {p['true']} -> {p['pred']}: {p['count']}")
    lines.append("worst examples (most confident wrong first):")
    for w in s["worst"]:
        c = "n/a" if w["confidence"] is None else f"{w['confidence']:.2f}"
        lines.append(f"  {w['id']} [{c}] {w['label']} -> {w['pred']}: {w['text'][:80]}")
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python3 score.py runs/rNNNN.json")
        sys.exit(2)
    with open(sys.argv[1], encoding="utf-8") as f:
        run = json.load(f)
    print(report(score(run["predictions"])))
