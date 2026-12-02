"""Round 5 step 2: route rows whose Jev top-2 is a confusable pair (and gap < M) to the retrieval agent.
    python3 route_pairs.py sweep <split> <jev_run> <retrieval_label_prefix> <batch_csv_prefix>
Never reads final.csv."""
import csv, glob, json, math, os, sys
import retrieval as R
from score import score
HERE = os.path.dirname(os.path.abspath(__file__))
P = [{"card_arrival", "card_delivery_estimate"}, {"pending_transfer", "transfer_not_received_by_recipient"},
     {"pending_top_up", "top_up_failed"}, {"card_not_working", "declined_card_payment"},
     {"card_payment_fee_charged", "extra_charge_on_statement"}]
GRID = [round(0.10 + 0.05 * i, 2) for i in range(19)]
BATCH = 25

def top2(p):
    t = sorted(p["probabilities"].items(), key=lambda kv: -kv[1]) + [("", 0.0)] * 2
    return t[0], t[1]

def routed(p, M, route):
    (a, pa), (b, pb) = top2(p)
    hit = {a, b} in P and (pa - pb) < M
    return hit or (route == "B" and p["confidence"] < 0.60)

def row_costs(prefix):
    """Per-row prompt-block chars as actually built for that row's batch, and fixed head chars."""
    train = R.load_train(); idx = R.Index(train)
    blocks, head = {}, None
    for f in sorted(glob.glob(os.path.join(R.B, prefix + "_b[0-9][0-9].csv"))):
        part = list(csv.DictReader(open(f, encoding="utf-8")))
        full, _ = R.build_prompt(part, idx, {r["id"] for r in part})
        empty, _ = R.build_prompt([], idx, set())
        head = len(empty)
        for r in part:
            one, _ = R.build_prompt([r], idx, {x["id"] for x in part})
            blocks[r["id"]] = len(one) - head
    return blocks, head

def evaluate(jev, labels, blocks, head, M, route):
    preds, dfr = [], []
    for p in jev["predictions"]:
        q = {"id": p["id"], "text": p["text"], "label": p["label"]}
        if routed(p, M, route):
            q.update(pred=labels[p["id"]], confidence=None, source="agent"); dfr.append(p)
        else:
            q.update(pred=p["pred"], confidence=p["confidence"], source="jev")
        preds.append(q)
    cin = math.ceil(len(dfr) / BATCH) * head + sum(blocks[p["id"]] for p in dfr) if dfr else 0
    cout = sum(len(f"{p['id']},{labels[p['id']]}\n") for p in dfr)
    acost = cin / 4 * R.PRICE_IN / 1e6 + cout / 4 * R.PRICE_OUT / 1e6
    s = score(preds); n = len(preds)
    return {"M": M, "route": route, "n_deferred": len(dfr), "accuracy": s["accuracy"], "macro_f1": s["macro_f1"],
            "agent_cost_usd_est": acost, "tokens_in_est": round(cin / 4), "tokens_out_est": round(cout / 4),
            "cost_per_1000": (jev["cost_usd"] + acost) / n * 1000}, preds

if __name__ == "__main__":
    _, cmd, split, jev_id, lab_prefix, batch_prefix = sys.argv
    jev = json.load(open(os.path.join(HERE, "runs", jev_id + ".json")))
    labels = R.load_labels(lab_prefix)
    blocks, head = row_costs(batch_prefix)
    pts = []
    for route in ("A", "B"):
        for M in GRID:
            pt, _ = evaluate(jev, labels, blocks, head, M, route); pts.append(pt)
            print(f"{route} M<{M:.2f}  sent {pt['n_deferred']/2:4.1f}%  acc {pt['accuracy']*100:5.1f}  F1 {pt['macro_f1']:.3f}  ${pt['cost_per_1000']:.4f}/1k")
    ok = [p for p in pts if p["cost_per_1000"] <= 0.08]
    top = max(p["accuracy"] for p in ok)
    pick = sorted([p for p in ok if p["accuracy"] * 100 >= top * 100 - 1.0], key=lambda p: (p["cost_per_1000"], p["M"], p["route"]))[0]
    print(f"PICK (Best value rule): route {pick['route']} M<{pick['M']}  acc {pick['accuracy']*100:.1f}  ${pick['cost_per_1000']:.4f}/1k  (best <= $0.08 was {top*100:.1f})")
    json.dump({"points": pts, "pick": pick}, open(os.path.join(HERE, "cascade", f"route_pairs_{split}.json"), "w"), indent=1)
    # fixed vs broken against current pipeline on train (r0017 = conf<0.60 + plain Opus)
    cur = {p["id"]: p for p in json.load(open(os.path.join(HERE, "runs", "r0017.json")))["predictions"]}
    _, preds = evaluate(jev, labels, blocks, head, pick["M"], pick["route"])
    fixed = sum(1 for q in preds if q["pred"] == q["label"] and cur[q["id"]]["pred"] != q["label"])
    broken = sum(1 for q in preds if q["pred"] != q["label"] and cur[q["id"]]["pred"] == q["label"])
    print(f"vs current pipeline on train: fixed {fixed}, broken {broken}")
