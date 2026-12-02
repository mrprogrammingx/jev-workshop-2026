"""Cascade: Jev first, blind subagent for rows where Jev's confidence < T (AGENT-BRIEF.md section 8).

Reuses a finished Jev run and saved blind-subagent labels; pays Jev nothing new.

    python3 cascade.py prep  <split> <jev_run> <T>     write id,text batches + prompts for rows below T
                                                       that have no blind label yet
    python3 cascade.py sweep <split> <jev_run>         T = 0.50..0.90 step 0.05; picks T; saves runs
    python3 cascade.py check <split> <jev_run> <T>     score one fixed T (e.g. on test); saves a run

Blind labels are read from agent_batches/<split>_bNN.out.csv (id,label), the
prompt that produced them from agent_batches/<split>_bNN.prompt.txt.

Agent cost is an ESTIMATE (section 5.3): tokens = characters / 4, priced at the
public list price of the model running the subagent (Claude Opus 5.5: $4 / $20
per 1M input / output tokens). Per T it counts, for the deferred rows only:
the fixed part of a prompt (instructions + descriptions) once per batch of up to
50 rows, each deferred row's CSV line, and each returned id,label line.
Never reads final.csv.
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
AGENT_MODEL = "claude-opus-5-5"
PRICE_IN, PRICE_OUT = 4.0, 20.0  # USD per 1M tokens, public list price
MAX_BATCH = 50
NOISE_PTS = 1.0
VALUE_LIMIT = 0.08
AGENT_VERSION = "v009"
DECISION_VERSION = "v001"
T_GRID = [round(0.50 + 0.05 * i, 2) for i in range(9)]  # 0.50 .. 0.90


def make_prompt(descriptions, rows):
    desc = "\n".join(f"{k}: {d}" for k, d in descriptions.items())
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "text"])
    for r in rows:
        w.writerow([r["id"], r["text"]])
    return ("You are labelling customer messages sent to a bank's support chat. Do not open, read or "
            "search any file, and do not use any tool: everything you need is below.\n\n"
            "Give each message exactly one of these 10 intent labels (use the label string exactly):\n"
            f"{desc}\n\nMessages (CSV with id,text):\n{buf.getvalue()}\n"
            "Reply with ONLY CSV lines in the form id,label for every message above, one per line, "
            "no header and no other text.")


def row_line(r):
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerow([r["id"], r["text"]])
    return buf.getvalue()


def load_jev(run_id):
    with open(os.path.join(HERE, "runs", f"{run_id}.json"), encoding="utf-8") as f:
        return json.load(f)


def load_agent_labels(split):
    labels, prompts, valid = {}, [], set(intent_labels())
    for p in sorted(glob.glob(os.path.join(B, f"{split}_b*.out.csv"))):
        with open(p, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if "," in line:
                    i, lab = line.split(",", 1)
                    lab = lab.strip()
                    labels[i.strip()] = lab if lab in valid else None
    for p in sorted(glob.glob(os.path.join(B, f"{split}_b*.prompt.txt"))):
        with open(p, encoding="utf-8") as f:
            prompts.append(f.read())
    return labels, prompts


def fixed_prompt_chars(descriptions):
    return len(make_prompt(descriptions, []))


def agent_cost(deferred, labels, fixed_chars):
    if not deferred:
        return 0.0, 0, 0
    batches = math.ceil(len(deferred) / MAX_BATCH)
    chars_in = batches * fixed_chars + sum(len(row_line(p)) for p in deferred)
    chars_out = sum(len(f"{p['id']},{labels.get(p['id']) or ''}\n") for p in deferred)
    tin, tout = chars_in / 4, chars_out / 4
    return tin * PRICE_IN / 1e6 + tout * PRICE_OUT / 1e6, round(tin), round(tout)


def cascade_at(jev, labels, T, fixed_chars):
    preds, deferred = [], []
    for p in jev["predictions"]:
        q = {"id": p["id"], "text": p["text"], "label": p["label"]}
        if p["confidence"] < T:
            if p["id"] not in labels:
                raise SystemExit(f"missing blind label for {p['id']} (confidence {p['confidence']:.2f} < T={T}); run prep first")
            q.update(pred=labels[p["id"]], confidence=None, source="agent", jev_pred=p["pred"], jev_confidence=p["confidence"])
            deferred.append(p)
        else:
            q.update(pred=p["pred"], confidence=p["confidence"], source="jev")
        preds.append(q)
    a_cost, a_in, a_out = agent_cost(deferred, labels, fixed_chars)
    s = score(preds)
    n = len(preds)
    total = jev["cost_usd"] + a_cost
    return {"T": T, "deferred": len(deferred) / n, "n_deferred": len(deferred),
            "accuracy": s["accuracy"], "macro_f1": s["macro_f1"],
            "jev_cost_usd": jev["cost_usd"], "agent_cost_usd_est": a_cost,
            "agent_tokens_in_est": a_in, "agent_tokens_out_est": a_out,
            "cost_usd": total, "cost_per_1000": total / n * 1000}, preds


def ensure_agent_version(descriptions):
    p = os.path.join(HERE, "versions", f"{AGENT_VERSION}.json")
    if os.path.exists(p):
        return
    v = {"id": AGENT_VERSION, "parent": DECISION_VERSION, "engine": "agent",
         "comment": "Blind subagent stage of the cascade: same intent descriptions as v001 (the final decision-model version), no examples.",
         "agent_model": AGENT_MODEL, "prices": {"input_per_1m": PRICE_IN, "output_per_1m": PRICE_OUT},
         "descriptions": descriptions, "examples": [], "final": True}
    with open(p, "x", encoding="utf-8") as f:
        json.dump(v, f, indent=1, ensure_ascii=False)


def save_cascade_run(split, jev, point, preds, comment):
    extra = {"engine": "cascade", "model": f"{jev.get('model')} + blind agent ({AGENT_MODEL})",
             "jev_run": jev["id"], "decision_version": jev["version"], "agent_version": AGENT_VERSION,
             "T": point["T"], "n_deferred": point["n_deferred"], "cost_is_estimate": True,
             "jev_cost_usd": point["jev_cost_usd"], "agent_cost_usd_est": point["agent_cost_usd_est"],
             "agent_model": AGENT_MODEL, "agent_prices": {"input_per_1m": PRICE_IN, "output_per_1m": PRICE_OUT}}
    tin = jev["tokens_in"] + point["agent_tokens_in_est"]
    tout = point["agent_tokens_out_est"]
    run, _ = runmod.save_run(AGENT_VERSION, split, comment, preds, tin, tout, point["cost_usd"], extra=extra)
    return run


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        sys.exit(2)
    cmd, split, jev_id = sys.argv[1:4]
    if split not in ("train", "test"):
        raise SystemExit("split must be train or test (final rows go through predict_final.py)")
    jev = load_jev(jev_id)
    if jev["split"] != split or jev["version"] != DECISION_VERSION:
        raise SystemExit(f"{jev_id} is {jev['version']} on {jev['split']}, expected {DECISION_VERSION} on {split}")
    with open(os.path.join(HERE, "versions", f"{DECISION_VERSION}.json"), encoding="utf-8") as f:
        descriptions = json.load(f)["options"]
    fixed = fixed_prompt_chars(descriptions)
    labels, _ = load_agent_labels(split)

    if cmd == "prep":
        T = float(sys.argv[4])
        todo = sorted([p for p in jev["predictions"] if p["confidence"] < T and p["id"] not in labels], key=lambda p: p["id"])
        if not todo:
            print("nothing to label")
            return
        os.makedirs(B, exist_ok=True)
        start = len(glob.glob(os.path.join(B, f"{split}_b*.prompt.txt"))) + 1
        k = math.ceil(len(todo) / MAX_BATCH)
        size = math.ceil(len(todo) / k)
        for b in range(k):
            rows = [{"id": p["id"], "text": p["text"]} for p in todo[b * size:(b + 1) * size]]
            name = f"{split}_b{start + b:02d}"
            with open(os.path.join(B, name + ".csv"), "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["id", "text"])
                for r in rows:
                    w.writerow([r["id"], r["text"]])
            with open(os.path.join(B, name + ".prompt.txt"), "w", encoding="utf-8") as f:
                f.write(make_prompt(descriptions, rows))
            print(f"wrote {name}: {len(rows)} rows")
        return

    ensure_agent_version(descriptions)
    if cmd == "sweep":
        points = []
        for T in T_GRID:
            pt, _ = cascade_at(jev, labels, T, fixed)
            points.append(pt)
        jev_only = {"accuracy": jev["accuracy"], "macro_f1": jev["macro_f1"], "cost_per_1000": jev["cost_per_1000"], "deferred": 0.0}
        best = max(p["accuracy"] for p in points)
        ok = [p for p in points if p["accuracy"] * 100 >= best * 100 - NOISE_PTS and p["cost_per_1000"] <= VALUE_LIMIT]
        chosen = min(ok, key=lambda p: p["T"]) if ok else None
        # agent vs Jev on the rows below the highest T (same rows, both answered)
        rows = [p for p in jev["predictions"] if p["confidence"] < T_GRID[-1]]
        agent_acc = sum(labels.get(p["id"]) == p["label"] for p in rows) / len(rows)
        jev_acc = sum(p["pred"] == p["label"] for p in rows) / len(rows)
        out = {"split": split, "jev_run": jev_id, "points": points, "jev_only": jev_only,
               "chosen_T": chosen["T"] if chosen else None,
               "rule": f"lowest T with accuracy within {NOISE_PTS} pt of the best T and cost per 1,000 <= ${VALUE_LIMIT}",
               "rows_below_top_T": len(rows), "agent_acc_on_those": agent_acc, "jev_acc_on_those": jev_acc,
               "agent_model": AGENT_MODEL, "agent_prices": {"input_per_1m": PRICE_IN, "output_per_1m": PRICE_OUT},
               "cost_is_estimate": True}
        os.makedirs(os.path.join(HERE, "cascade"), exist_ok=True)
        with open(os.path.join(HERE, "cascade", f"cascade_{split}.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
        print(f"Jev only: acc {jev['accuracy']*100:.1f}  ${jev['cost_per_1000']:.4f}/1k")
        print(f"rows below {T_GRID[-1]}: {len(rows)}  Jev right {jev_acc*100:.0f}%  agent right {agent_acc*100:.0f}%")
        print(" T     sent   acc    F1     $/1k(est)")
        for p in points:
            mark = "  <- chosen" if chosen and p["T"] == chosen["T"] else ""
            print(f" {p['T']:.2f}  {p['deferred']*100:4.0f}%  {p['accuracy']*100:5.1f}  {p['macro_f1']:.3f}  {p['cost_per_1000']:.4f}{mark}")
        if chosen:
            _, preds = cascade_at(jev, labels, chosen["T"], fixed)
            r = save_cascade_run(split, jev, chosen, preds, f"cascade sweep on {split}: chosen T={chosen['T']} ({out['rule']})")
            print(f"saved runs/{r['id']}.json")
        else:
            runmod.subprocess.run([sys.executable, os.path.join(HERE, "build_dashboard.py")], cwd=HERE)
    elif cmd == "check":
        T = float(sys.argv[4])
        pt, preds = cascade_at(jev, labels, T, fixed)
        r = save_cascade_run(split, jev, pt, preds, f"cascade check on {split} at T={T} (chosen on train)")
        with open(os.path.join(HERE, "cascade", f"cascade_{split}.json"), "w", encoding="utf-8") as f:
            json.dump({"split": split, "jev_run": jev_id, "points": [pt], "chosen_T": T, "cost_is_estimate": True,
                       "jev_only": {"accuracy": jev["accuracy"], "macro_f1": jev["macro_f1"], "cost_per_1000": jev["cost_per_1000"], "deferred": 0.0}}, f, indent=1)
        runmod.subprocess.run([sys.executable, os.path.join(HERE, "build_dashboard.py")], cwd=HERE)
        print(f"{split} T={T}: sent {pt['n_deferred']} rows, acc {pt['accuracy']*100:.1f}, F1 {pt['macro_f1']:.3f}, ${pt['cost_per_1000']:.4f}/1k (est.)  saved runs/{r['id']}.json")
    else:
        raise SystemExit("command must be prep, sweep or check")


if __name__ == "__main__":
    main()
