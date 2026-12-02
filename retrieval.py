"""Retrieval few-shot prompts for the blind agent (round 5). Examples come from data/train.csv only.
Never reads final.csv (predict_final.py may import build_prompt later).

    python3 retrieval.py prep-train                      8 batches of 25 train rows (seed 7), neighbours exclude the batch
    python3 retrieval.py score-train                     agent-only accuracy on train vs Jev v001 (r0002)
"""

import csv
import io
import json
import math
import os
import random
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(HERE, "agent_batches")
K = 5
SEED = 7
BATCH = 25
PRICE_IN, PRICE_OUT = 4.0, 20.0  # Claude Opus 5.5, USD per 1M tokens
PREFIX = "train-retr-opus"


def toks(s):
    return re.findall(r"[a-z0-9£$€]+", s.lower())


def load_train():
    with open(os.path.join(HERE, "data", "train.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Index:
    def __init__(self, rows):
        self.rows = rows
        df = Counter(t for r in rows for t in set(toks(r["text"])))
        n = len(rows)
        self.idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}
        self.vecs = [self.vec(r["text"]) for r in rows]

    def vec(self, text):
        tf = Counter(toks(text))
        v = {t: c * self.idf.get(t, math.log(1 + len(self.rows)) + 1) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def neighbours(self, text, exclude, k=K):
        q = self.vec(text)
        sims = []
        for r, v in zip(self.rows, self.vecs):
            if r["id"] in exclude:
                continue
            sims.append((sum(q[t] * v.get(t, 0.0) for t in q), r))
        sims.sort(key=lambda x: -x[0])
        return sims[:k]


def descriptions():
    return json.load(open(os.path.join(HERE, "versions", "v001.json"), encoding="utf-8"))["options"]


def build_prompt(rows, index, exclude):
    desc = "\n".join(f"{k}: {d}" for k, d in descriptions().items())
    head = ("You are labelling customer messages sent to a bank's support chat. Do not open, read or search any "
            "file, and do not use any tool: everything you need is below.\n\n"
            "Give each message exactly one of these 10 intent labels (use the label string exactly):\n"
            f"{desc}\n\nThis dataset has its own labelling conventions. Before each message you get the 5 most similar "
            "messages from a labelled reference set, with their labels; follow the conventions they show.\n\n")
    body, best = [], {}
    for r in rows:
        nb = index.neighbours(r["text"], exclude)
        best[r["id"]] = nb[0][0] if nb else 0.0
        ex = "".join(f'  "{n["text"]}" -> {n["label"]}\n' for _, n in nb)
        body.append(f"Similar labelled messages:\n{ex}Message to label: {r['id']} | {r['text']}\n\n")
    tail = "Reply with ONLY CSV lines in the form id,label for every message to label above, one per line, no header and no other text."
    return head + "".join(body) + tail, best


def prep_train():
    rows = load_train()
    idx = Index(rows)
    order = rows[:]
    random.Random(SEED).shuffle(order)
    best_all = {}
    for b in range(math.ceil(len(order) / BATCH)):
        part = order[b * BATCH:(b + 1) * BATCH]
        exclude = {r["id"] for r in part}
        prompt, best = build_prompt(part, idx, exclude)
        best_all.update(best)
        name = os.path.join(B, f"{PREFIX}_b{b + 1:02d}")
        with open(name + ".csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "text"])
            for r in part:
                w.writerow([r["id"], r["text"]])
        open(name + ".prompt.txt", "w", encoding="utf-8").write(prompt)
        print(f"wrote {os.path.basename(name)}: {len(part)} rows, {len(prompt)} chars")
    json.dump(best_all, open(os.path.join(B, f"{PREFIX}_bestsim.json"), "w"), indent=1)


def load_labels(prefix):
    import glob
    from score import intent_labels
    valid, out = set(intent_labels()), {}
    for p in sorted(glob.glob(os.path.join(B, prefix + "_b[0-9][0-9].out.csv"))):
        for line in open(p, encoding="utf-8"):
            if "," in line:
                i, lab = line.strip().split(",", 1)
                out[i] = lab if lab in valid else None
    return out


def score_train():
    import glob
    from score import score
    labels = load_labels(PREFIX)
    jev = {p["id"]: p for p in json.load(open(os.path.join(HERE, "runs", "r0002.json")))["predictions"]}
    best = json.load(open(os.path.join(B, f"{PREFIX}_bestsim.json")))
    preds = [{"id": i, "label": p["label"], "pred": labels.get(i), "confidence": None, "text": p["text"]} for i, p in jev.items()]
    missing = [p["id"] for p in preds if p["pred"] is None]
    s = score(preds)
    fixed = [i for i, p in jev.items() if p["pred"] != p["label"] and labels.get(i) == p["label"]]
    broken = [i for i, p in jev.items() if p["pred"] == p["label"] and labels.get(i) != p["label"]]
    hi = [i for i, p in jev.items() if p["pred"] != p["label"] and p["confidence"] >= 0.9]
    sub = [p for p in preds if best[p["id"]] <= 0.8]
    sub_acc = sum(p["pred"] == p["label"] for p in sub) / len(sub)
    sub_jev = sum(jev[p["id"]]["pred"] == p["label"] for p in sub) / len(sub)
    cin = sum(len(open(p, encoding="utf-8").read()) for p in glob.glob(os.path.join(B, PREFIX + "_b[0-9][0-9].prompt.txt")))
    cout = sum(len(open(p, encoding="utf-8").read()) for p in glob.glob(os.path.join(B, PREFIX + "_b[0-9][0-9].out.csv")))
    cost = cin / 4 * PRICE_IN / 1e6 + cout / 4 * PRICE_OUT / 1e6
    print(f"agent alone: acc {s['accuracy']*100:.1f}  F1 {s['macro_f1']:.3f}  missing/invalid {len(missing)}")
    print(f"Jev v001 r0002: acc 82.5")
    print(f"Jev errors fixed: {len(fixed)} of 35 (of the 17 at conf>=0.9: {len(set(fixed) & set(hi))});  Jev-correct rows broken: {len(broken)}")
    print(f"rows with best neighbour sim <= 0.8: {len(sub)}  agent {sub_acc*100:.1f}%  Jev {sub_jev*100:.1f}%")
    print(f"estimated agent cost: ${cost:.4f} for 200 rows (${cost/200*1000:.3f} per 1,000), Opus 5.5 $4/$20 per 1M")
    print("top confusions:", [(p["true"], p["pred"], p["count"]) for p in s["top_pairs"]])
    import run as runmod
    r, _ = runmod.save_run("agent:retrieval-opus", "train", "round 5 step 1: retrieval few-shot (k=5, batch excluded) blind Opus agent on all 200 train rows",
                           preds, round(cin / 4), round(cout / 4), cost,
                           extra={"engine": "agent", "model": "claude-opus-5-5 (blind, retrieval k=5)", "cost_is_estimate": True,
                                  "agent_prices": {"input_per_1m": PRICE_IN, "output_per_1m": PRICE_OUT},
                                  "fixed_vs_jev": len(fixed), "broken_vs_jev": len(broken)})
    print("saved runs/" + r["id"] + ".json")


if __name__ == "__main__":
    {"prep-train": prep_train, "score-train": score_train}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
