"""Run one version on train or test and save runs/rNNNN.json (AGENT-BRIEF.md section 6).

    python3 run.py <version> <split> "<comment>"      split = train | test

Never reads final.csv. Decision-model (engine "jev") versions call Jev through
clients.py. Agent versions are labelled by blind subagents; their runs are saved
with save_run() from this module, not through this command.

Spending guard: estimates the cost first (tokens per row x rows x price) and
refuses if this run would cost more than $1 or take the evening's total past
the cap (default $2, override with SPEND_CAP_USD in the environment).
"""

import csv
import datetime
import glob
import json
import os
import subprocess
import sys

import clients
from score import score, report

HERE = os.path.dirname(os.path.abspath(__file__))
SPLITS = {"train": "data/train.csv", "test": "data/test.csv"}
RUN_LIMIT_USD = 1.0
CAP_USD = float(os.environ.get("SPEND_CAP_USD", "2.0"))


def load_split(split):
    if split not in SPLITS:
        raise SystemExit(f"split must be one of {list(SPLITS)} (final.csv is only for predict_final.py)")
    with open(os.path.join(HERE, SPLITS[split]), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_version(vid):
    with open(os.path.join(HERE, "versions", f"{vid}.json"), encoding="utf-8") as f:
        return json.load(f)


def all_runs():
    out = []
    for p in sorted(glob.glob(os.path.join(HERE, "runs", "r*.json"))):
        with open(p, encoding="utf-8") as f:
            out.append(json.load(f))
    return out


def next_run_id():
    nums = [int(os.path.basename(p)[1:5]) for p in glob.glob(os.path.join(HERE, "runs", "r[0-9][0-9][0-9][0-9].json"))]
    return f"r{(max(nums) + 1 if nums else 1):04d}"


def spent_so_far():
    return sum(r.get("cost_usd", 0.0) for r in all_runs())


def estimate_cost(version, rows):
    """Measured tokens per row from earlier runs of the same version if any,
    else a rough count: characters of the full request / 4."""
    prev = [r for r in all_runs() if r["version"] == version["id"] and r.get("n")]
    if prev:
        per_row = prev[-1]["tokens_in"] / prev[-1]["n"]
    else:
        fixed = len(version["instructions"]) + sum(len(k) + len(v) for k, v in version["options"].items())
        avg_text = sum(len(r["text"]) for r in rows) / len(rows)
        per_row = (fixed + len(version["state_template"]) + avg_text) / 4 * 1.5  # 1.5 = safety margin
    return per_row * len(rows) * clients.PRICE_PER_M_INPUT / 1e6


def save_run(version_id, split, comment, predictions, tokens_in, tokens_out, cost_usd,
             extra=None):
    """Score predictions with the frozen score.py and write runs/rNNNN.json."""
    s = score(predictions)
    run = {
        "id": next_run_id(), "version": version_id, "split": split, "comment": comment,
        "created_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "n": s["n"], "failed": s["failed"], "accuracy": s["accuracy"], "macro_f1": s["macro_f1"],
        "tokens_in": tokens_in, "tokens_out": tokens_out, "cost_usd": cost_usd,
        "cost_per_1000": cost_usd / s["n"] * 1000 if s["n"] else 0.0,
        "confusion": s["confusion"], "top_pairs": s["top_pairs"], "per_intent": s["per_intent"],
    }
    if extra:
        run.update(extra)
    run["predictions"] = predictions
    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    path = os.path.join(HERE, "runs", f"{run['id']}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(run, f, indent=1, ensure_ascii=False)
    dash = os.path.join(HERE, "build_dashboard.py")
    if os.path.exists(dash):
        subprocess.run([sys.executable, dash], cwd=HERE, check=False)
    return run, s


def run_jev(version, split, comment):
    rows = load_split(split)
    est = estimate_cost(version, rows)
    spent = spent_so_far()
    print(f"{version['id']} on {split}: {len(rows)} rows, estimated ${est:.4f} "
          f"(spent so far ${spent:.4f}, cap ${CAP_USD:.2f})")
    if est > RUN_LIMIT_USD:
        raise SystemExit(f"STOP: estimated ${est:.2f} is over the $1 per-run limit. Ask the human first.")
    if spent + est > CAP_USD:
        raise SystemExit(f"STOP: this run would take the total past the ${CAP_USD:.2f} cap. Ask the human first.")

    items = [{"id": r["id"], "state": version["state_template"].replace("{text}", r["text"]),
              "instructions": version["instructions"], "options": version["options"]} for r in rows]
    try:
        results = clients.ask_jev_many(items, workers=8, model=version.get("model"))
    except clients.JevError as e:
        part = getattr(e, "partial", [])
        cost = sum(x["cost_usd"] for x in part)
        print(f"RUN STOPPED ({type(e).__name__}): {e}")
        print(f"{len(part)} rows had finished, costing ${cost:.5f}. Nothing was saved.")
        sys.exit(1)

    by_id = {r["id"]: r for r in rows}
    preds = []
    for res in results:
        row = by_id[res["id"]]
        preds.append({"id": res["id"], "text": row["text"], "label": row["label"],
                      "pred": res["choice"] if not res["failed"] else None,
                      "confidence": res["confidence"], "probabilities": res["probabilities"],
                      "input_tokens": res["input_tokens"], "error": res["error"]})
    t = clients.totals(results)
    run, s = save_run(version["id"], split, comment, preds, t["tokens_in"], t["tokens_out"], t["cost_usd"],
                      extra={"engine": "jev", "route": results[0]["route"] if results else None,
                             "model": results[0]["model"] if results else version.get("model"),
                             "cost_is_estimate": False,
                             "cost_reported_by_provider": any(x["cost_reported_by_provider"] for x in results)})
    print(f"saved runs/{run['id']}.json  cost ${run['cost_usd']:.5f}  (${run['cost_per_1000']:.4f} per 1,000)")
    if split == "test":
        # Test is a check only: show the headline numbers, never which rows were wrong.
        print(f"n={s['n']}  accuracy={s['accuracy']:.3f}  macro-F1={s['macro_f1']:.3f}  failed={s['failed']}")
    else:
        print(report(s))
    return run


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(2)
    vid, split, comment = sys.argv[1], sys.argv[2], sys.argv[3]
    v = load_version(vid)
    if v.get("engine") != "jev":
        raise SystemExit(f"{vid} has engine {v.get('engine')!r}: agent versions are labelled by blind "
                         "subagents (section 5.3) and saved with run.save_run().")
    run_jev(v, split, comment)
