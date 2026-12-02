# AGENT-BRIEF — read this first

You are the coding agent of a workshop participant. **Your human is not an engineer.** You write and run all code; they decide what to try. Explain results in plain words (one short paragraph + a small table), never paste long code into chat, and ask before anything that costs more than $1 in one go.

**Last Updated**: 2026-12-02

---

## 1. The task

Classify short banking customer-support messages into one of **10 intents** (five themes, two easily confused intents in each).

- Tune on the **train set**, `data/train.csv` (200 labelled rows): experiments, prompts and option descriptions, cascades and thresholds, and the pool of few-shot examples.
- Check on the **test set**, `data/test.csv` (200 labelled rows), after each round of iteration, to confirm that a gain on train is real. It is a check, not a tuning target.
- Predict the **final set**, `data/final.csv` (200 rows, no labels), **once**, at the end.
- All three sets have the same intent proportions (15 to 25 rows per intent), and no message appears in more than one set.
- The human uploads the predictions to a leaderboard. It returns accuracy, macro-F1 and rank. It gives no per-row feedback and allows 5 attempts per team.

Two awards: **Best accuracy**, and **Best value**: the best accuracy with a cost per 1,000 decisions at or below $0.08.

## 2. Files

| Path | What | Who writes it |
|---|---|---|
| `data/train.csv` | Train set. `id,text,label`: 200 labelled rows (ids `t001`…) | organiser (read only) |
| `data/test.csv` | Test set. `id,text,label`: 200 labelled rows (ids `v001`…) | organiser (read only) |
| `data/final.csv` | Final set. `id,text`: 200 rows without labels (ids `f001`…) | organiser (read only) |
| `data/intents.md` | The exact label strings, with a one-line description of each | organiser (read only) |
| `data/sample_submission.csv` | `id,label` for the 200 final ids: the submission format | organiser (read only) |
| `.env` | The Jev API key (see §5.1) | the human types the key in it |
| `.gitignore` | Must list `.env` | you |
| `score.py` | Accuracy, macro-F1, confusion matrix, worst examples | you (step 4, then frozen) |
| `clients.py` | Decision-model calls, retries, token and cost counting | you |
| `agent_batches/` | For every blind-subagent batch: the input file it was given and the `id,label` file it returned (§5.3) | you |
| `versions/vNNN.json` | One file per prompt version, never edited after it is saved (§6) | you |
| `runs/rNNNN.json` | One file per run, with every prediction (§6) | you |
| `run.py` | `python3 run.py <version> <split> "<comment>"` runs a version on `train` or `test` | you |
| `dashboard.html` | Static experiment dashboard, rebuilt after every run (§7) | you, via `build_dashboard.py` |
| `cascade.py` | Threshold sweep for decision model → blind subagent (§8) | you |
| `predict_final.py` | The only script that may read `final.csv` (§9) | you |
| `submission.csv` | `id,label` for all 200 final ids | you (final step) |
| `final.md` | Final pipeline, cost on the final set, the 2-sentence description | you (final step) |

Use **Python 3 standard library only** (`urllib`, `json`, `csv`, `concurrent.futures`), so nothing needs installing. If `python3` is missing, tell the human and use Node.js instead.

## 3. Rules (non-negotiable)

1. **Tune only on train.** Choose prompts, option descriptions, models, thresholds and few-shot examples using the train set. Use the test set only to check them: run it to confirm that a gain on train is real, never read test errors to edit prompts or descriptions, and never take few-shot examples from it. Do not open `final.csv` except in `predict_final.py`, and run that only when the human asks for the final predictions.
2. **Freeze the evaluator.** Once step 4 is done, do not change `score.py` or the data. Improvements come from changing versions, never from changing the scoreboard.
3. **No outside labels.** The data comes from a public source. Do not search for it, download it or use any labels other than the ones in `data/`.
4. **Honest cost.** Every Jev run records the tokens it used and its cost in USD (tokens × price, or the provider's reported cost). Every blind-subagent run records an **estimated** cost, computed with the fixed rule in §5.3 and marked as an estimate. Report cost per 1,000 decisions = `cost_usd / n × 1000`.
5. **Keys stay secret.** Read keys from `.env` only. Never print a key, never write one into another file, never ask the human to paste one into chat. If the folder is a git repo, make sure `.env` is in `.gitignore` before anything else.
6. **Log everything.** Every run gets a comment saying why it was run. Every version gets a comment saying what changed and why.
7. **Spending cap.** Stop and ask the human before going past **$2 total** for the evening (or the cap they set), and before any single run estimated at more than $1. Estimate the cost first by multiplying tokens per row by rows by price.
8. **Label blind.** You never label messages yourself in this conversation: you have seen the labels in `train.csv` and `test.csv`. Every LLM-stage label comes from a blind subagent (§5.3).

## 4. Metrics

- **Accuracy** = share of rows where the prediction equals the label.
- **Macro-F1** = F1 per intent, averaged with equal weight. It punishes neglecting a rare intent.
- **Confusion matrix**: rows = true label, columns = prediction. Report the top confusion pairs (true → predicted, count).
- **Worst examples**: wrong rows sorted by the model's confidence, most confident first. These are the most informative errors.
- **Noise**: the difference in accuracy between two runs of the same version on the same rows. On the 200 train rows, one row is 0.5 points.

---

## 5. API contracts

The human has **exactly one key: for Jev**. There is no LLM API key. The LLM stage is **you**, through a blind subagent (§5.3).

### 5.1 Key in `.env`

```
# The Jev key. Default route: TypeSafe direct.
TYPESAFE_API_KEY=
# Fallbacks, only if the human could not sign up at TypeSafe. Fill in at most one.
OPENROUTER_API_KEY=
AIMLAPI_API_KEY=
```

Use `TYPESAFE_API_KEY` if it is filled in; otherwise use the fallback that is present. Tell the human which route you found, but never the key value.

### 5.2 Decision model: Jev by TypeSafe

The request and response have the same shape on all three routes. Only the URL, the model id and the key differ. TypeSafe direct is the default.

| Route | URL | Model id | Key |
|---|---|---|---|
| **TypeSafe direct (default)** | `POST https://api.typesafe.ai/v1/systemone` | `jev-1.14.0` (alias `jev-latest`) | `TYPESAFE_API_KEY` |
| OpenRouter (fallback) | `POST https://openrouter.ai/api/alpha/decisions` | `typesafe/jev-1.14` | `OPENROUTER_API_KEY` |
| AIML API (fallback) | `POST https://api.aimlapi.com/v1/decisions` | `typesafe/jev-1.14` | `AIMLAPI_API_KEY` |

Headers: `Authorization: Bearer <key>`, `Content-Type: application/json`.

**Request body**: `{model, state, questions}`.
- `state`: the text the questions are about (a string). Wrap the message in a short framing line, for example `"Message from a customer to a bank's support chat:\n<text>"`. The framing is part of the prompt and is worth tuning.
- `questions`: an object keyed by a name you choose. Use one question named `intent`:
  - `type`: `"choice"`
  - `instructions`: the question, as a string
  - `criteria`: an object that maps each option (use the **exact label strings** from `data/intents.md`) to its description. It takes 1 to 255 options.

Minimal request (two options shown, but send all 10):

```json
{
  "model": "jev-1.14.0",
  "state": "Message from a customer to a bank's support chat:\nI was charged twice for the same coffee.",
  "questions": {
    "intent": {
      "type": "choice",
      "instructions": "What does the customer want help with?",
      "criteria": {
        "extra_charge_on_statement": "The customer sees an extra charge on the statement.",
        "card_payment_fee_charged": "The customer was charged a fee for a card payment."
      }
    }
  }
}
```

Response (200):

```json
{
  "model": "jev-1.14.0",
  "answers": {
    "intent": {
      "type": "choice",
      "choice": "extra_charge_on_statement",
      "confidence": 0.93,
      "probabilities": {"extra_charge_on_statement": 0.93, "card_payment_fee_charged": 0.07}
    }
  },
  "usage": {"input_tokens": 120, "output_tokens": 12}
}
```

The numbers in this example are illustrative. Field meanings:
- `choice` is the option with the highest probability.
- `confidence` runs from 0 to 1. Use it for the cascade.
- `probabilities` maps each option to its probability.
- `usage.input_tokens` is billable. Output is free.
- OpenRouter also returns `usage.cost` (USD charged). Prefer it when present.
- An answer can come back as `{"type": "refusal"}`. Record it as a failed row with confidence 0.

**Price**: $0.042 per 1M input tokens, output free. The cost of a run is `sum(input_tokens) × 0.042 / 1e6`.

**Errors**:
- `401`: bad key. Stop and tell the human.
- `400`/`422`: the request is wrong. Show the `detail` field.
- `429` (rate limit), `529` (TypeSafe overloaded) and other `5xx`: retry up to 4 times. Wait for `retry-after` if it is given, otherwise 1, 2, 4, 8 s.
- A 4xx whose body mentions `insufficient_quota`, `credit_balance_exhausted` or insufficient credits (OpenRouter may answer `402`): **do not retry**. Stop the whole run and tell the human to top up.

Send 8 requests in parallel. One message = one request. A 200-row run takes under a minute.

### 5.3 LLM stage = you, through a blind subagent

The LLM stage (second stage of the cascade, or the LLM-only pipeline) is **your own model**. There is no LLM API call. You have already read `train.csv` and `test.csv` with their labels, so you must not label rows yourself in this conversation. The blind rule is what makes your labels a fair comparison with Jev.

How to label a set of rows:
1. Write the rows to label into batch files in `agent_batches/`, about **25–50 messages per batch**, with **only `id` and `text`**.
2. Start a **fresh subagent** for each batch. If your tool has no subagents, use a fresh, separate pass: ask the human to open a new chat or session in the same tool, give them a short instruction to paste, and point it at the batch file.
3. The subagent receives ONLY: the batch file (ids and texts), the intent descriptions (by default, the descriptions from the final decision-model version), and optionally a few labelled examples taken from the **train** set (never rows that are in the batch). It never receives the label column of the rows it labels, never test labels, and never anything from `final.csv` except the final-set batch files written by `predict_final.py`. Tell it not to open any other file.
4. It returns `id,label` for every row, using only the exact label strings from `data/intents.md`. Save its answer next to the batch file.
5. You validate every label against `data/intents.md`. Send invalid or missing rows once more in a new blind batch, then record them as failures.
6. Score the result with the frozen `score.py` and save it as a run (§6), like any other run.

The LLM stage gives **no probability or confidence**. Do not invent one. Only Jev has confidence, which is exactly why Jev goes first in the cascade.

**Cost estimate rule (the same for everyone).** The cost of the LLM stage cannot be read from a bill, so it is **estimated**:

- Estimated tokens in = characters of everything sent to the subagent ÷ 4 (batch file, intent descriptions, examples and instructions).
- Estimated tokens out = characters of everything it returned ÷ 4.
- Estimated cost = tokens in × input price + tokens out × output price, at the **public API list price of the model you are running**. State which model and which prices you used. If you cannot determine the price, use **$1 per 1M input tokens and $5 per 1M output tokens**.

Cost per 1,000 decisions for a cascade = Jev's measured cost + this estimate for the messages sent to the subagent, divided by all rows × 1000. This is an estimate, and it must be labelled as one in run files, the dashboard and `final.md`.

### 5.4 Optional: other decision models

- **OpenRouter Decisions** (only if the human has an `OPENROUTER_API_KEY`): same endpoint and body as §5.2, other model ids. List them with `GET https://openrouter.ai/api/v1/models?output_modalities=decisions` and read their prices from the list.

A prompt tuned for one model is not necessarily best for another. Tune each model separately.

---

## 6. Versions and runs

`versions/vNNN.json` is never edited after it is saved. To change something, save a new version:

```json
{"id": "v002", "parent": "v001", "engine": "jev", "route": "typesafe", "model": "jev-1.14.0",
 "comment": "What changed and why (which confusion it targets)",
 "state_template": "Message from a customer to a bank's support chat:\n{text}",
 "instructions": "What does the customer want help with?",
 "options": {"<label>": "<description>"},
 "final": false}
```

LLM-stage versions use `"engine": "agent"` and hold `descriptions` (the intent descriptions given to the blind subagent, plus optional `examples` as train ids), `agent_model` (the model you are running) and `prices` (input and output price per 1M tokens used for the estimate) instead of `options`.

Agent runs have `"cost_is_estimate": true`, `tokens_in` and `tokens_out` estimated by the §5.3 rule, `confidence` set to `null`, and list which rows were labelled if they are a sample.

`runs/rNNNN.json`:

```json
{"id": "r0003", "version": "v002", "split": "train", "comment": "why", "created_at": "...",
 "n": 200, "failed": 0, "accuracy": 0.0, "macro_f1": 0.0,
 "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0, "cost_per_1000": 0.0,
 "confusion": {"<true>": {"<pred>": 0}},
 "predictions": [{"id": "t001", "label": "...", "pred": "...", "confidence": 0.0, "probabilities": {}}]}
```

## 7. Dashboard (`dashboard.html`)

A single static HTML file with all its data inlined and no external scripts, which opens with a double-click. `build_dashboard.py` regenerates it after every run. It is read by people who are not technical, so the main result comes first. It shows:

0. **Summary at the top**: 3–4 big numbers (best test accuracy, its cost per 1,000, number of runs) and one plain sentence on what worked best.
1. **Runs table**: run, version, engine and model, split, what changed, accuracy, macro-F1, cost per 1,000, failed rows. The best run on `train` is highlighted.
2. **Accuracy over runs**: a line chart (inline SVG) for train and test, with the noise band shaded around the best train run.
3. **For a selected run**: the confusion matrix as a heat table, the top 5 confusion pairs, and the 15 worst examples (text, true label, prediction, confidence).
4. **Calibration** (decision-model runs): accuracy per confidence bucket, with buckets <0.5, 0.5–0.7, 0.7–0.8, 0.8–0.9, 0.9–0.95, 0.95–0.99 and ≥0.99.
5. **Cascade** (once `cascade.py` has run): accuracy versus cost per 1,000, one point per threshold, with "decision model only" and "agent only" marked. Label the cost axis as including an estimate.

Plain readable fonts, labelled axes, works in light and dark mode. Highlight the best and the latest run, mute the rest. Use plain words in headings and labels ("how often it's right" next to accuracy), add one line under each chart saying how to read it, and keep the details (items 3–5) below the summary, collapsed by default.

## 8. Cascade

1. Jev answers every row.
2. Keep its answer when `confidence ≥ T`. Send the other rows to the blind subagent (§5.3).
3. Cost = Jev's measured cost on all rows + the estimated subagent cost for the deferred rows only.

`cascade.py` reuses a finished decision-model run and the blind-subagent labels on the **same split**. It scores T from 0.50 to 0.99 in steps of 0.05 (plus 0.97 and 0.99) and pays for nothing new when both exist. The sweep needs blind labels for every row below the highest T: reuse the labels from step 7, and have the blind subagent label any missing rows (if that is too many, cap the sweep at a lower top T and say so). For each T it reports: share of rows deferred, accuracy, macro-F1 and cost per 1,000.

**Choosing T**: fix the rule before the sweep. Default rule: take the lowest T whose train accuracy is within the noise of the best T. Then confirm the result on `test` the same way: the blind subagent labels only the test rows below T.

## 9. Final predictions (`predict_final.py`)

- It refuses to run unless exactly one pipeline is marked final in `final.md` (decision-model version, agent version and threshold).
- It calls Jev once per final-set row and records Jev's real cost of those 200 rows.
- It writes the rows below T, as `id` and `text` only, into batch files for the blind subagent. The subagent labels only those rows; nothing else from `final.csv` reaches it. Then `predict_final.py` merges the labels and writes `submission.csv`.
- `cost_usd` = Jev's real cost + the estimated subagent cost (§5.3) for the 200 final rows. Write in `final.md` that the agent part is an estimate, with the model and prices used.
- It validates the output: header `id,label`, all 200 final ids exactly once, every label one of the exact strings in `data/intents.md`, UTF-8, comma-separated, no index column.
- It prints the line to paste into the form: team, pipeline, models, `cost_usd`, note.

---

## 10. Leaderboard contract

> **⚠ COORDINATOR BLOCK: field names may change. This is the only place they are defined. If the live `/submit` page differs from this block, the page wins. Tell the human.**

| Item | Value |
|---|---|
| Base URL | `https://crushing-swear-unseen.ngrok-free.dev` |
| Kit download | https://t.me/aicollectiveyerevan/355 (the kit zip in the community Telegram group) |
| Web form | `https://crushing-swear-unseen.ngrok-free.dev/submit` |
| API | `POST https://crushing-swear-unseen.ngrok-free.dev/api/submit` |
| Field `team` | Team name. Keep it the same on every attempt. |
| Field `team_token` | Empty on the first submission. The reply to it contains `team_token`; save it in `.env` as `TEAM_TOKEN` and send it on every later submission, or the server answers 403. |
| Field `pipeline` | One of: `decision model only` · `LLM only` · `cascade` · `other` |
| Field `models` | The models used, e.g. `jev-1.14.0 + coding agent (<the model it runs>)` |
| Field `cost_usd` | The total cost in USD of running the final pipeline once on the 200 final rows (not the tuning spend): Jev's real cost + the estimated agent cost (§5.3) |
| Field `note` | One-line approach note |
| Field `csv` | The `submission.csv` contents (file upload on the form, text in the API) |
| Returns | Accuracy, macro-F1, rank. No per-row feedback. |
| Limit | 5 attempts per team |
| Cost per 1,000 | `cost_usd / 200 × 1000`. Best value requires ≤ $0.08. |

The **human submits, not you**, unless they ask you to POST it. Never submit more than once without asking: attempts are limited, and every extra look at the final-set score is a small leak.
