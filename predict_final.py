"""Final predictions (AGENT-BRIEF.md section 9). The only script that reads data/final.csv.

    python3 predict_final.py jev      call Jev v001 once per final row (refuses if already done),
                                      write rows below T as id,text batches for the blind subagent
    python3 predict_final.py merge    merge blind labels, write + validate submission.csv, print form values
"""

import csv
import json
import math
import os
import re
import sys

import clients
import cascade
from score import intent_labels

HERE = os.path.dirname(os.path.abspath(__file__))
JEV_OUT = os.path.join(HERE, "runs", "final_jev.json")
SUB = os.path.join(HERE, "submission.csv")


def final_pipeline():
    md = open(os.path.join(HERE, "final.md"), encoding="utf-8").read()
    m = re.findall(r"Pipeline: `(\w+)` · decision_version: (v\d+) · agent_version: (v\d+) · T: ([0-9.]+)", md)
    if len(m) != 1:
        raise SystemExit("final.md must mark exactly one pipeline")
    kind, dv, av, T = m[0]
    finals = [f for f in os.listdir(os.path.join(HERE, "versions"))
              if json.load(open(os.path.join(HERE, "versions", f)))["final"] and
              json.load(open(os.path.join(HERE, "versions", f)))["engine"] == "jev"]
    if finals != [dv + ".json"]:
        raise SystemExit(f"exactly one decision-model version must be final and match final.md ({finals})")
    desc = re.search(r"\*\*Description \(2 sentences\):\*\* (.+)", md).group(1).strip()
    return kind, dv, av, float(T), desc


def load_final():
    with open(os.path.join(HERE, "data", "final.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def phase_jev():
    kind, dv, av, T, _ = final_pipeline()
    if os.path.exists(JEV_OUT):
        raise SystemExit("Jev already ran on the final set (runs/final_jev.json). Not calling it again.")
    v = json.load(open(os.path.join(HERE, "versions", f"{dv}.json")))
    rows = load_final()
    items = [{"id": r["id"], "state": v["state_template"].replace("{text}", r["text"]),
              "instructions": v["instructions"], "options": v["options"]} for r in rows]
    res = clients.ask_jev_many(items, workers=8, model=v["model"])
    t = clients.totals(res)
    out = {"version": dv, "T": T, "n": len(res), "tokens_in": t["tokens_in"], "cost_usd": t["cost_usd"],
           "failed": t["failed"], "predictions": [{"id": r["id"], "pred": r["choice"] if not r["failed"] else None,
                                                    "confidence": r["confidence"]} for r in res]}
    json.dump(out, open(JEV_OUT, "w"), indent=1)
    text = {r["id"]: r["text"] for r in rows}
    low = sorted([p for p in out["predictions"] if p["pred"] is None or p["confidence"] < T], key=lambda p: p["id"])
    k = max(1, math.ceil(len(low) / cascade.MAX_BATCH)); size = math.ceil(len(low) / k) if low else 0
    for b in range(k if low else 0):
        part = [{"id": p["id"], "text": text[p["id"]]} for p in low[b * size:(b + 1) * size]]
        name = os.path.join(cascade.B, f"final_b{b + 1:02d}")
        with open(name + ".csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f); w.writerow(["id", "text"]); [w.writerow([r["id"], r["text"]]) for r in part]
        open(name + ".prompt.txt", "w", encoding="utf-8").write(cascade.make_prompt(v["options"], part))
        print(f"wrote agent_batches/final_b{b + 1:02d}: {len(part)} rows")
    print(f"Jev: {out['n']} rows, failed {out['failed']}, cost ${out['cost_usd']:.5f}; {len(low)} rows below T={T}")


def phase_merge():
    kind, dv, av, T, desc = final_pipeline()
    jev = json.load(open(JEV_OUT))
    labels, _ = cascade.load_agent_labels("final")
    v = json.load(open(os.path.join(HERE, "versions", f"{dv}.json")))
    valid = intent_labels()
    out, deferred = [], []
    for p in jev["predictions"]:
        if p["pred"] is None or p["confidence"] < T:
            lab = labels.get(p["id"])
            if lab is None:
                raise SystemExit(f"missing/invalid blind label for {p['id']}")
            deferred.append({"id": p["id"], "text": None}); out.append((p["id"], lab))
        else:
            out.append((p["id"], p["pred"]))
    # agent cost estimate uses the deferred rows' text, as sent
    text = {r["id"]: r["text"] for r in load_final()}
    for d in deferred: d["text"] = text[d["id"]]
    a_cost, a_in, a_out = cascade.agent_cost(deferred, labels, cascade.fixed_prompt_chars(v["options"]))
    with open(SUB, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["id", "label"]); w.writerows(out)
    # validate
    sub = list(csv.reader(open(SUB, encoding="utf-8")))
    sample = list(csv.reader(open(os.path.join(HERE, "data", "sample_submission.csv"), encoding="utf-8")))
    assert sub[0] == ["id", "label"], "bad header"
    ids = [r[0] for r in sub[1:]]
    assert len(ids) == 200 and len(set(ids)) == 200, "need 200 unique ids"
    assert set(ids) == {r[0] for r in sample[1:]}, "ids differ from sample_submission.csv"
    assert all(len(r) == 2 and r[1] in valid for r in sub[1:]), "invalid label"
    total = jev["cost_usd"] + a_cost
    print("submission.csv valid: header id,label; 200 unique ids matching sample_submission.csv; all labels exact from intents.md; UTF-8, comma-separated, no index")
    print(f"rows from Jev: {200 - len(deferred)}, rows from blind agent: {len(deferred)}")
    print("\nFORM VALUES")
    print("team: <your team name>")
    print(f"pipeline: {kind}")
    print(f"models: {jev.get('model', 'jev-1.14.0') if False else 'jev-1.14.0'} + coding agent ({cascade.AGENT_MODEL})")
    print(f"cost_usd: {total:.4f}   (Jev measured ${jev['cost_usd']:.4f} + blind agent ESTIMATE ${a_cost:.4f}; ${total/200*1000:.4f} per 1,000)")
    print(f"note: Jev v001 with plain intent descriptions; rows with confidence < {T} relabelled by a blind Claude Opus 5.5 subagent (agent cost estimated as chars/4 at $4/$20 per 1M).")
    print(f"description: {desc}")


RETR = "final-retrall-opus"
SUB2 = os.path.join(HERE, "submission_best_accuracy.csv")


def phase_retr_prep():
    """Best accuracy candidate: blind Opus agent with 5 nearest TRAIN examples, every final row, no Jev."""
    import glob
    import retrieval as R
    if glob.glob(os.path.join(cascade.B, RETR + "_b*.prompt.txt")):
        raise SystemExit("final retrieval batches already written; not rewriting them.")
    rows = sorted(load_final(), key=lambda r: r["id"])
    idx = R.Index(R.load_train())
    for b in range(0, len(rows), 25):
        part = [{"id": r["id"], "text": r["text"]} for r in rows[b:b + 25]]
        prompt, _ = R.build_prompt(part, idx, set())
        name = os.path.join(cascade.B, f"{RETR}_b{b // 25 + 1:02d}")
        with open(name + ".csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f); w.writerow(["id", "text"]); [w.writerow([r["id"], r["text"]]) for r in part]
        open(name + ".prompt.txt", "w", encoding="utf-8").write(prompt)
        print(f"wrote agent_batches/{RETR}_b{b // 25 + 1:02d}: {len(part)} rows")


def phase_retr_merge():
    import glob
    import retrieval as R
    labels = R.load_labels(RETR)
    rows = sorted(load_final(), key=lambda r: r["id"])
    bad = [r["id"] for r in rows if not labels.get(r["id"])]
    if bad:
        raise SystemExit(f"missing/invalid labels: {bad}")
    with open(SUB2, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["id", "label"]); w.writerows((r["id"], labels[r["id"]]) for r in rows)
    sub = list(csv.reader(open(SUB2, encoding="utf-8")))
    sample = list(csv.reader(open(os.path.join(HERE, "data", "sample_submission.csv"), encoding="utf-8")))
    valid = intent_labels()
    assert sub[0] == ["id", "label"]
    ids = [r[0] for r in sub[1:]]
    assert len(ids) == 200 and len(set(ids)) == 200 and set(ids) == {r[0] for r in sample[1:]}
    assert all(len(r) == 2 and r[1] in valid for r in sub[1:])
    cin = sum(len(open(p, encoding="utf-8").read()) for p in glob.glob(os.path.join(cascade.B, RETR + "_b[0-9][0-9].prompt.txt")))
    cout = sum(len(open(p, encoding="utf-8").read()) for p in glob.glob(os.path.join(cascade.B, RETR + "_b[0-9][0-9].out.csv")))
    cost = cin / 4 * R.PRICE_IN / 1e6 + cout / 4 * R.PRICE_OUT / 1e6
    print("submission_best_accuracy.csv valid: header id,label; 200 unique ids matching sample_submission.csv; exact labels; UTF-8, comma-separated, no index")
    print("\nFORM VALUES (Best accuracy)")
    print("team: <your team name>")
    print("pipeline: LLM only")
    print("models: coding agent (claude-opus-5-5)")
    print(f"cost_usd: {cost:.4f}   (ESTIMATE: chars/4 at Opus 5.5 $4/$20 per 1M tokens; ${cost/200*1000:.3f} per 1,000; no Jev)")
    print("note: Blind Claude Opus 5.5 subagent on every message, shown the 5 most similar train messages (TF-IDF) with their labels; cost is an estimate.")
    print("description: A blind Claude Opus 5.5 subagent labels every message, with the 5 most similar labelled train messages (TF-IDF) in its prompt so it follows the dataset's labelling conventions. On the check set it reached 90.5% (vs 86.0% for our cheaper cascade) at an estimated $0.73 per 1,000 messages.")


if __name__ == "__main__":
    {"jev": phase_jev, "merge": phase_merge, "retr-prep": phase_retr_prep, "retr-merge": phase_retr_merge}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
