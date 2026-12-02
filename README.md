<div align="center">

# Jev Workshop 2026 · Banking Intent Classification

**Sorting short bank-support messages into 10 intents: a cheap decision model, a blind LLM agent, and an honest record of what worked.**

![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-standard%20library%20only-2ea44f)
![Best accuracy](https://img.shields.io/badge/test%20accuracy-90.5%25-blueviolet)
![Best value](https://img.shields.io/badge/best%20value-86.0%25%20%40%20%240.046%2F1k-orange)

</div>

---

## Results at a glance

Two final pipelines, each chosen on the **train** set and confirmed once on the held-out **test** set.

| Candidate | Pipeline | Train | **Test** | Macro-F1 (test) | Cost per 1,000 messages |
|---|---|---|---|---|---|
| 🏆 **Best accuracy** | Blind Claude Opus 5.5 agent + 5 retrieved train examples per message | 90.0% | **90.5%** | 0.905 | ≈ $0.73 *(estimate)* |
| 💰 **Best value** | Jev v001 → blind Claude Opus 5.5 agent when Jev confidence < 0.60 | 84.5% | **86.0%** | 0.858 | ≈ $0.046 *(part estimate)* |
| Baseline | Jev v001 alone | 82.5% | 84.0% | 0.839 | $0.023 |

On the test set, the Best accuracy pipeline **fixed 16** rows the Best value pipeline got wrong and **broke 7**, a net gain of 9 rows (+4.5 points).

> One test row is 0.5 accuracy points, so differences below about 2 points are noise. Every change in this repo was judged against that.

---

## The task

Customers write short messages to a bank's support chat. Each one has exactly one intent from **5 themes × 2 easily confused intents**:

| Theme | Intent A | Intent B |
|---|---|---|
| Card delivery | `card_arrival` | `card_delivery_estimate` |
| Card use | `card_not_working` | `declined_card_payment` |
| Transfers | `pending_transfer` | `transfer_not_received_by_recipient` |
| Top-ups | `pending_top_up` | `top_up_failed` |
| Charges | `card_payment_fee_charged` | `extra_charge_on_statement` |

| Split | Rows | Labels | Used for |
|---|---|---|---|
| `data/train.csv` | 200 | ✅ | All tuning: prompts, thresholds, few-shot examples |
| `data/test.csv` | 200 | ✅ | Pass/fail check only; never used to edit anything |
| `data/final.csv` | 200 | ❌ | Predicted **once** per candidate, scored on the leaderboard |

---

## How the pipelines work

### 💰 Best value: confidence cascade

```mermaid
flowchart LR
    M[Message] --> J["Jev v001<br/>decision model<br/>~$0.02 / 1k"]
    J -->|confidence ≥ 0.60<br/>~90% of rows| A1[Jev's answer]
    J -->|confidence < 0.60<br/>~10% of rows| B["Blind Claude Opus 5.5<br/>subagent"]
    B --> A2[Agent's answer]
```

Jev returns a probability for every intent. Most messages are easy, so only the uncertain tenth goes to the more expensive LLM.

### 🏆 Best accuracy: retrieval few-shot agent

```mermaid
flowchart LR
    M[Message] --> R["TF-IDF search<br/>over TRAIN only"]
    R -->|5 most similar labelled<br/>train messages| B["Blind Claude Opus 5.5<br/>subagent"]
    M --> B
    B --> A[Label]
```

**Why this works.** About half of Jev's errors came with confidence ≥ 0.9 (17 of 35 on train). They weren't misunderstandings: they were the dataset's own **labelling conventions**. For example, "my card was declined at a restaurant" is labelled `card_not_working`, not `declined_card_payment`. Better wording can't teach a convention, but labelled neighbours can.

---

## What we tried

Every experiment had its decision rule written down **before** its result was seen ([`cascade_rules.md`](cascade_rules.md)).

| Idea | Best train | Test | Verdict |
|---|---|---|---|
| Rewrite intent descriptions (7 rounds, [`tuning_log.md`](tuning_log.md)) | 86.75% | 82.0% | ❌ Train gains didn't transfer: it overfit train quirks |
| Confidence cascade, Opus second stage | 84.5% | **86.0%** | ✅ **Best value** |
| Margin signal (top-1 − top-2) instead of confidence | 85.5% | – | ≈ same as confidence |
| Top-3 options only / fixed few-shot examples | 85.5% / 84.5% | – | ❌ No gain, higher cost |
| Sonnet or Haiku as second stage | 86.0% | 84.0–85.5% | ❌ Cheaper, less accurate |
| 3-vote Sonnet ensemble | 84.5% | 82.5% | ❌ Votes weren't independent |
| Per-intent thresholds / agreement check | 85.0–85.5% | 83.5–86.0% | ❌ Within noise |
| Shorter Jev descriptions | 83.5% | 82.0% | ❌ Saved no tokens |
| Route confusable pairs to the retrieval agent | 88.0% | 86.5% | ❌ +1 net row, over the $0.08 cap |
| **Retrieval agent on every row** | **90.0%** | **90.5%** | ✅ **Best accuracy** |

---

## Ground rules

- **Tune on train, check on test.** Test errors were never read to edit prompts. Only headline accuracy and paired fixed/broken counts were looked at.
- **Blind labelling.** Every LLM label comes from a fresh subagent that sees only message ids and texts, the intent descriptions and (where stated) labelled **train** examples. It never sees the labels of the rows it is labelling. In train batches, retrieved examples exclude the whole batch.
- **Frozen evaluator.** [`score.py`](score.py) and `data/` were made read-only after the baseline.
- **Honest cost.** Jev cost is measured: input tokens × $0.042 per 1M. Agent cost is an **estimate**: characters ÷ 4 at the model's public list price (Opus 5.5: $4 / $20 per 1M input / output tokens).
- **Spending cap.** $2 total. Actual: about $0.70 (Jev $0.094 measured + about $0.61 for agents, estimated).

---

## Repository layout

```text
.
├── README.md                      ← you are here
├── AGENT-BRIEF.md                 workshop brief: task, rules, API contracts
├── data/                          train / test / final splits + intents.md (read-only)
│
├── clients.py                     Jev API client: retries, credit errors, token & cost counting
├── score.py                       frozen evaluator: accuracy, macro-F1, confusion, worst examples
├── run.py                         run a Jev version on train/test → runs/rNNNN.json
├── versions/                      immutable prompt versions (v001 … v010)
├── runs/                          one JSON per run, with every prediction
│
├── cascade.py                     confidence cascade: sweep, choose T, check on test
├── cascade_variants.py            margin signal, top-3, few-shot, Sonnet/Haiku variants
├── round2.py                      per-intent thresholds, voting, agreement check
├── route_pairs.py                 route confusable pairs to the retrieval agent
├── retrieval.py                   TF-IDF retrieval + few-shot prompt builder
├── agent_batches/                 every blind-agent input prompt and returned labels
├── cascade/                       sweep results (accuracy vs cost per threshold)
│
├── predict_final.py               the ONLY script that reads final.csv
├── submission.csv                 💰 Best value predictions
├── submission_best_accuracy.csv   🏆 Best accuracy predictions
├── final.md                       final pipelines, costs, descriptions
│
├── build_dashboard.py             builds dashboard.html after every run
├── dashboard.html                 static experiment dashboard (open in a browser)
├── cascade_rules.md               pre-registered rules + outcome of every experiment
└── tuning_log.md                  description-tuning rounds
```

---

## Quick start

No packages to install: everything uses the **Python 3 standard library**.

```bash
git clone https://github.com/mrprogrammingx/jev-workshop-2026.git
cd jev-workshop-2026
cp .env.example .env        # then paste your Jev key after TYPESAFE_API_KEY=
```

```bash
# score any saved run (no API call)
python3 score.py runs/r0033.json

# rebuild and open the dashboard (no API call)
python3 build_dashboard.py && open dashboard.html

# run a Jev prompt version on train (~$0.005)
python3 run.py v001 train "why this run"

# sweep the confidence cascade on saved runs and labels (no API call; saves a new run file)
python3 cascade.py sweep train r0002
```

> The LLM stage runs through **blind subagents** of a coding agent, not an API key. Prompts are written to `agent_batches/*.prompt.txt`, and labels come back as `*.out.csv`. See `AGENT-BRIEF.md` §5.3.

---

## Dashboard

`dashboard.html` is a single static file with no external scripts and works in light or dark mode. It shows:

- a summary with the best test accuracy and its cost;
- every run, with best and latest highlighted;
- accuracy over runs with the noise band;
- per-run confusion matrix, worst mistakes and confidence calibration;
- the cascade accuracy-vs-cost chart.

---

## Acknowledgements

- Workshop kit, data splits and leaderboard by the AI Collective Yerevan workshop organisers. The messages come from a public banking-intents dataset; no outside labels were used.
- Decision model: **Jev** by TypeSafe. LLM stage: **Claude Opus 5.5**, run as blind subagents.
