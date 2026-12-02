"""Cascade variants on a finished Jev v001 run (no new Jev calls). Never reads final.csv.

    python3 cascade_variants.py prep  <labelset> <split> <jev_run> <signal> <thr>   write batches+prompts
    python3 cascade_variants.py sweep <labelset> <split> <jev_run> <signal>         table for one variant
    python3 cascade_variants.py point <labelset> <split> <jev_run> <signal> <thr> "<comment>"  score + save run

labelset: name of the blind-label set and its prompt style, e.g. "base-opus", "top3-opus",
          "fewshot-opus", "base-sonnet", "base-haiku". Files: agent_batches/<split>-<labelset>_bNN.*
          ("base-opus" on train/test reuses the existing <split>_bNN files.)
signal:   conf (Jev top-1 probability) or margin (top-1 minus top-2 probability); rows below thr go to the agent.

Agent cost is an ESTIMATE (AGENT-BRIEF 5.3): characters / 4 at the model's public list price.
Per threshold it counts, for the deferred rows only: the fixed prompt part once per batch of <= 50 rows,
each deferred row's own prompt lines, and each returned id,label line.
"""

import csv
import glob
import io
import json
import math
import os
import sys

import run as runmod
from score import intent_labels, score

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(HERE, "agent_batches")
PRICES = {"opus": ("claude-opus-5-5", 4.0, 20.0), "sonnet": ("claude-sonnet-5-5", 2.0, 10.0),
          "haiku": ("claude-haiku-5-5", 0.10, 0.50)}
MAX_BATCH = 50
GRIDS = {"conf": [round(0.50 + 0.05 * i, 2) for i in range(9)],      # 0.50 .. 0.90
         "margin": [round(0.10 + 0.05 * i, 2) for i in range(15)]}   # 0.10 .. 0.80 (margin < 0.8 implies conf < 0.9)
DESC = json.load(open(os.path.join(HERE, "versions", "v001.json"), encoding="utf-8"))["options"]
# Few-shot examples: train rows Jev answered with confidence >= 0.9 (never in any train batch), one per side of each confusable pair.
FEWSHOT = ["t024", "t196", "t016", "t008", "t039", "t121", "t075", "t053", "t113", "t181"]

HEAD = ("You are labelling customer messages sent to a bank's support chat. Do not open, read or search any "
        "file, and do not use any tool: everything you need is below.\n\n")
TAIL = "Reply with ONLY CSV lines in the form id,label for every message above, one per line, no header and no other text."


def style(labelset):
    s, m = labelset.split("-")
    return s, m


def train_rows():
    with open(os.path.join(HERE, "data", "train.csv"), encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def fixed_part(st):
    desc = "\n".join(f"{k}: {d}" for k, d in DESC.items())
    s = HEAD + "Give each message exactly one of these 10 intent labels (use the label string exactly):\n" + desc + "\n\n"
    if st == "fewshot":
        tr = train_rows()
        s += "Labelled examples (for guidance only, not to be labelled):\n"
        s += "".join(f'"{tr[i]["text"]}" -> {tr[i]["label"]}\n' for i in FEWSHOT) + "\n"
    if st == "top3":
        s = (HEAD + "Intent labels and what they mean:\n" + desc + "\n\nFor each message, choose ONE label from the "
             "three candidates listed after it (use the label string exactly).\n\n")
        return s + "Messages (id | text | candidates):\n", TAIL
    return s + "Messages (CSV with id,text):\nid,text\n", TAIL


def row_part(st, p):
    if st == "top3":
        top = sorted(p["probabilities"].items(), key=lambda kv: -kv[1])[:3]
        return f'{p["id"]} | {p["text"]} | {", ".join(k for k, _ in top)}\n'
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerow([p["id"], p["text"]])
    return buf.getvalue()


def signal(p, sig):
    if sig == "conf":
        return p["confidence"]
    v = sorted(p["probabilities"].values(), reverse=True) + [0, 0]
    return v[0] - v[1]


def prefix(labelset, split):
    return f"{split}" if labelset == "base-opus" else f"{split}-{labelset}"


def load_labels(labelset, split):
    valid, out = set(intent_labels()), {}
    for p in sorted(glob.glob(os.path.join(B, prefix(labelset, split) + "_b[0-9][0-9].out.csv"))):
        for line in open(p, encoding="utf-8"):
            if "," in line:
                i, lab = line.strip().split(",", 1)
                out[i] = lab if lab in valid else None
    return out


def evaluate(jev, labels, labelset, sig, thr):
    st, model = style(labelset)
    mid, pin, pout = PRICES[model]
    fixed = sum(len(x) for x in fixed_part(st))
    preds, deferred = [], []
    for p in jev["predictions"]:
        q = {"id": p["id"], "text": p["text"], "label": p["label"]}
        if signal(p, sig) < thr:
            if p["id"] not in labels:
                raise SystemExit(f"missing blind label for {p['id']}")
            q.update(pred=labels[p["id"]], confidence=None, source="agent")
            deferred.append(p)
        else:
            q.update(pred=p["pred"], confidence=p["confidence"], source="jev")
        preds.append(q)
    cin = math.ceil(len(deferred) / MAX_BATCH) * fixed + sum(len(row_part(st, p)) for p in deferred) if deferred else 0
    cout = sum(len(f"{p['id']},{labels.get(p['id']) or ''}\n") for p in deferred)
    acost = cin / 4 * pin / 1e6 + cout / 4 * pout / 1e6
    s = score(preds)
    total = jev["cost_usd"] + acost
    return {"labelset": labelset, "signal": sig, "thr": thr, "n_deferred": len(deferred), "deferred": len(deferred) / len(preds),
            "accuracy": s["accuracy"], "macro_f1": s["macro_f1"], "agent_cost_usd_est": acost,
            "tokens_in_est": round(cin / 4), "tokens_out_est": round(cout / 4),
            "cost_usd": total, "cost_per_1000": total / len(preds) * 1000, "agent_model": mid,
            "agent_prices": {"input_per_1m": pin, "output_per_1m": pout}}, preds


def main():
    cmd, labelset, split, jev_id, sig = sys.argv[1:6]
    jev = json.load(open(os.path.join(HERE, "runs", f"{jev_id}.json"), encoding="utf-8"))
    assert jev["version"] == "v001" and jev["split"] == split
    st, _ = style(labelset)
    if cmd == "prep":
        thr = float(sys.argv[6])
        have = load_labels(labelset, split)
        todo = sorted([p for p in jev["predictions"] if signal(p, sig) < thr and p["id"] not in have], key=lambda p: p["id"])
        if st == "fewshot":
            assert not set(FEWSHOT) & {p["id"] for p in todo}, "few-shot example inside a batch"
        k = math.ceil(len(todo) / MAX_BATCH) if todo else 0
        size = math.ceil(len(todo) / k) if k else 0
        start = len(glob.glob(os.path.join(B, prefix(labelset, split) + "_b[0-9][0-9].prompt.txt"))) + 1
        head, tail = fixed_part(st)
        for b in range(k):
            part = todo[b * size:(b + 1) * size]
            name = os.path.join(B, f"{prefix(labelset, split)}_b{start + b:02d}")
            with open(name + ".csv", "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["id", "text"])
                for p in part:
                    w.writerow([p["id"], p["text"]])
            open(name + ".prompt.txt", "w", encoding="utf-8").write(head + "".join(row_part(st, p) for p in part) + "\n" + tail)
            print(f"wrote {os.path.basename(name)}: {len(part)} rows")
        return
    labels = load_labels(labelset, split)
    if cmd == "sweep":
        rows = []
        for thr in GRIDS[sig]:
            pt, _ = evaluate(jev, labels, labelset, sig, thr)
            rows.append(pt)
            print(f"{labelset:13s} {sig:6s} {thr:.2f}  sent {pt['deferred']*100:4.0f}%  acc {pt['accuracy']*100:5.1f}  F1 {pt['macro_f1']:.3f}  ${pt['cost_per_1000']:.4f}/1k")
        os.makedirs(os.path.join(HERE, "cascade"), exist_ok=True)
        json.dump(rows, open(os.path.join(HERE, "cascade", f"variant_{split}_{labelset}_{sig}.json"), "w"), indent=1)
    elif cmd == "point":
        thr, comment = float(sys.argv[6]), sys.argv[7]
        pt, preds = evaluate(jev, labels, labelset, sig, thr)
        extra = {"engine": "cascade", "model": f"jev-1.14.0 + blind agent ({pt['agent_model']})", "jev_run": jev_id,
                 "decision_version": "v001", "labelset": labelset, "signal": sig, "T": thr, "n_deferred": pt["n_deferred"],
                 "cost_is_estimate": True, "jev_cost_usd": jev["cost_usd"], "agent_cost_usd_est": pt["agent_cost_usd_est"],
                 "agent_model": pt["agent_model"], "agent_prices": pt["agent_prices"]}
        r, _ = runmod.save_run(f"cascade:{labelset}:{sig}", split, comment, preds, jev["tokens_in"] + pt["tokens_in_est"],
                               pt["tokens_out_est"], pt["cost_usd"], extra=extra)
        print(f"{split} {labelset} {sig}<{thr}: sent {pt['n_deferred']}, acc {pt['accuracy']*100:.1f}, F1 {pt['macro_f1']:.3f}, ${pt['cost_per_1000']:.4f}/1k (est.)  saved runs/{r['id']}.json")


if __name__ == "__main__":
    main()
