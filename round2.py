"""Round-2 cascade variants (rules in cascade_rules.md). No new Jev calls except variant 4's v010 runs.
Never reads final.csv.

    python3 round2.py need  <variant> <split> <jev_run> <thr>     list ids missing blind labels for that setting
    python3 round2.py prep  <labelset> <split> <id,id,...>         write blind batches for those ids
    python3 round2.py sweep <variant> <split> <jev_run>            train table for one variant
    python3 round2.py point <variant> <split> <jev_run> <thr> "<comment>"   score one setting, save a run

variant: v1 (per-intent thresholds), v2 (3-vote Sonnet), v3 (agreement check), v4 (current rule on another Jev run)
"""

import csv
import json
import math
import os
import sys
from collections import Counter

import cascade_variants as cv
import run as runmod
from score import score

HERE = os.path.dirname(os.path.abspath(__file__))
C = {"card_arrival", "card_delivery_estimate", "pending_transfer", "transfer_not_received_by_recipient"}
BASE_T = 0.60
VALUE_LIMIT = 0.08
GRID = {"v1": [round(0.60 + 0.05 * i, 2) for i in range(7)], "v2": cv.GRIDS["conf"], "v3": cv.GRIDS["conf"], "v4": [BASE_T]}
LABELSETS = {"v1": ["base-opus"], "v3": ["base-opus"], "v4": ["base-opus"],
             "v2": ["base-sonnet", "vote2-sonnet", "vote3-sonnet"]}


def deferred(variant, p, thr):
    if variant == "v1":
        return p["confidence"] < (thr if p["pred"] in C else BASE_T)
    if variant == "v3":
        return p["pred"] in C and p["confidence"] < thr
    return p["confidence"] < thr  # v2, v4


def batch_cost(rows, labels, labelset):
    """Estimated agent cost (5.3) for one labelset over these rows, batches of <= 50."""
    st, model = cv.style(labelset)
    _, pin, pout = cv.PRICES[model]
    if not rows:
        return 0.0, 0, 0
    fixed = sum(len(x) for x in cv.fixed_part(st))
    cin = math.ceil(len(rows) / cv.MAX_BATCH) * fixed + sum(len(cv.row_part(st, p)) for p in rows)
    cout = sum(len(f"{p['id']},{labels.get(p['id']) or ''}\n") for p in rows)
    return cin / 4 * pin / 1e6 + cout / 4 * pout / 1e6, cin / 4, cout / 4


def evaluate(variant, split, jev, thr):
    sets = {ls: cv.load_labels(ls, split) for ls in LABELSETS[variant]}
    preds, dfr, missing = [], [], []
    for p in jev["predictions"]:
        q = {"id": p["id"], "text": p["text"], "label": p["label"]}
        if deferred(variant, p, thr):
            votes = [sets[ls].get(p["id"]) for ls in LABELSETS[variant]]
            if any(v is None for v in votes):
                missing.append(p["id"])
                continue
            lab = Counter(votes).most_common(1)[0]
            q.update(pred=lab[0] if lab[1] > 1 or len(votes) == 1 else votes[0], confidence=None, source="agent")
            dfr.append(p)
        else:
            q.update(pred=p["pred"], confidence=p["confidence"], source="jev")
        preds.append(q)
    if missing:
        return None, missing
    acost = tin = tout = 0.0
    for ls in LABELSETS[variant]:
        c, i, o = batch_cost(dfr, sets[ls], ls)
        acost, tin, tout = acost + c, tin + i, tout + o
    s = score(preds)
    total = jev["cost_usd"] + acost
    return {"variant": variant, "thr": thr, "n_deferred": len(dfr), "deferred": len(dfr) / len(preds),
            "accuracy": s["accuracy"], "macro_f1": s["macro_f1"], "agent_cost_usd_est": acost,
            "tokens_in_est": round(tin), "tokens_out_est": round(tout), "cost_usd": total,
            "cost_per_1000": total / len(preds) * 1000, "preds": preds}, []


def main():
    cmd = sys.argv[1]
    if cmd == "prep":
        labelset, split, ids = sys.argv[2], sys.argv[3], sys.argv[4].split(",")
        st, _ = cv.style(labelset)
        rows = {r["id"]: r for r in csv.DictReader(open(os.path.join(HERE, "data", f"{split}.csv"), encoding="utf-8"))}
        todo = [{"id": i, "text": rows[i]["text"]} for i in sorted(ids)]
        k = math.ceil(len(todo) / cv.MAX_BATCH)
        size = math.ceil(len(todo) / k)
        pre = cv.prefix(labelset, split)
        start = len([f for f in os.listdir(cv.B) if f.startswith(pre + "_b") and f.endswith(".prompt.txt")]) + 1
        head, tail = cv.fixed_part(st)
        for b in range(k):
            part = todo[b * size:(b + 1) * size]
            name = os.path.join(cv.B, f"{pre}_b{start + b:02d}")
            with open(name + ".csv", "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["id", "text"])
                for r in part:
                    w.writerow([r["id"], r["text"]])
            open(name + ".prompt.txt", "w", encoding="utf-8").write(head + "".join(cv.row_part(st, r) for r in part) + "\n" + tail)
            print(f"wrote {os.path.basename(name)}: {len(part)} rows")
        return
    variant, split, jev_id = sys.argv[2:5]
    if split not in ("train", "test"):
        raise SystemExit("train or test only")
    jev = json.load(open(os.path.join(HERE, "runs", f"{jev_id}.json"), encoding="utf-8"))
    assert jev["split"] == split
    if cmd == "need":
        thr = float(sys.argv[5])
        sets = {ls: cv.load_labels(ls, split) for ls in LABELSETS[variant]}
        for ls in LABELSETS[variant]:
            ids = [p["id"] for p in jev["predictions"] if deferred(variant, p, thr) and p["id"] not in sets[ls]]
            print(ls, len(ids), ",".join(ids))
    elif cmd == "sweep":
        pts = []
        for thr in GRID[variant]:
            pt, miss = evaluate(variant, split, jev, thr)
            if pt is None:
                print(f"{variant} {thr:.2f}: {len(miss)} rows lack labels")
                continue
            pts.append(pt)
            print(f"{variant} {thr:.2f}  sent {pt['deferred']*100:4.0f}%  acc {pt['accuracy']*100:5.1f}  F1 {pt['macro_f1']:.3f}  ${pt['cost_per_1000']:.4f}/1k")
        ok = [p for p in pts if p["cost_per_1000"] <= VALUE_LIMIT]
        if ok:
            best = sorted(ok, key=lambda p: (-p["accuracy"], p["cost_per_1000"], p["thr"]))[0]
            print(f"CHOSEN by rule: {variant} thr={best['thr']}  acc {best['accuracy']*100:.1f}  ${best['cost_per_1000']:.4f}/1k")
    elif cmd == "point":
        thr, comment = float(sys.argv[5]), sys.argv[6]
        pt, miss = evaluate(variant, split, jev, thr)
        if pt is None:
            raise SystemExit(f"missing labels: {','.join(miss)}")
        models = {"v2": "claude-sonnet-5-5 x3 vote"}.get(variant, "claude-opus-5-5")
        extra = {"engine": "cascade", "model": f"{jev.get('model', 'jev-1.14.0')} + blind agent ({models})",
                 "jev_run": jev_id, "decision_version": jev["version"], "variant": variant, "T": thr,
                 "n_deferred": pt["n_deferred"], "cost_is_estimate": True, "jev_cost_usd": jev["cost_usd"],
                 "agent_cost_usd_est": pt["agent_cost_usd_est"]}
        r, _ = runmod.save_run(f"cascade:{variant}", split, comment, pt["preds"], jev["tokens_in"] + pt["tokens_in_est"],
                               pt["tokens_out_est"], pt["cost_usd"], extra=extra)
        print(f"{split} {variant} thr={thr}: sent {pt['n_deferred']}, acc {pt['accuracy']*100:.1f}, F1 {pt['macro_f1']:.3f}, ${pt['cost_per_1000']:.4f}/1k (est.)  saved runs/{r['id']}.json")


if __name__ == "__main__":
    main()
