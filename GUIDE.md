# GUIDE — 60 minutes of practice

**The task**: sort 200 bank-support messages into 10 intents, as accurately and cheaply as you can. Then upload your predictions to the leaderboard.

**Your role**: your coding agent writes and runs all the code. You steer: pick what to try, read the results and decide. You never need to read code.

**Prefer a guided page?** Open `guide.html` in your browser: the same steps with the reasoning behind each one, a progress tracker, and the prompts hidden behind Hint buttons so you can try writing your own first.

**What's in this kit**

| File | Use it for |
|---|---|
| `guide.html` | The interactive step-by-step guide: open it in a browser |
| `GUIDE.md` | This page: the steps |
| `PROMPTS.md` | A ready prompt for every step (Prompt 1 = Step 1, and so on) |
| `SETUP-KEYS.md` | The Jev account, billing, the key and expected spend |
| `AGENT-BRIEF.md` | Instructions for your agent. You point it there; you don't need to read it |
| `data/` | `train.csv` (train set, 200 labelled), `test.csv` (test set, 200 labelled), `final.csv` (final set, 200 unlabelled), `intents.md`, `sample_submission.csv` |

**Rules**
- Tune on the train set only. The test set is for checking that a gain is real, not for tuning. The final set is for the final predictions.
- You need one key, for Jev. The LLM is your coding agent's own model, on your subscription. When it labels messages, it does so blind, through a fresh subagent that never sees the labels.
- Report the cost honestly. Your agent adds up Jev's tokens × price, and estimates the cost of its own labelling with one fixed rule that everyone uses (`AGENT-BRIEF.md` §5.3).
- Don't search for the answers online.
- Work solo or in pairs.
- At most 5 submissions per team.

**Awards**
- **Best accuracy**.
- **Best value**: the best accuracy with a cost at or below $0.08 per 1,000 decisions.

---

## Timeline

| Min | Step | You leave with |
|---|---|---|
| 0–5 | 1. Open the kit | The agent knows the task, and `.env` exists |
| 5–10 | 2. Keys and a test call | One working paid call to the decision model |
| 10–13 | 3. Explore the data | The intents that are easy to confuse |
| 13–20 | 4. Scoring and baseline | First accuracy, cost and noise |
| 20–24 | 5. Dashboard | A page that shows every run |
| 24–40 | 6. Autonomous tuning loop | A better decision-model version, found by the agent |
| 40–46 | 7. LLM alone + calibration | Your agent's model vs the decision model; is confidence trustworthy? |
| 46–55 | 8. Cascade | The threshold and the pipeline you'll submit |
| 55–60 | 9. Final and submit | A score on the leaderboard |

Lost 20 minutes on setup? Jump to the **Fast lane** below.

---

## Step 1 · Open the kit (0–5)

**Goal**: your agent has read the brief, and the key file is ready.

1. Download the kit zip from the community Telegram group (https://t.me/aicollectiveyerevan/355) and unzip it.
2. Open the unzipped folder in your coding agent: the folder that contains `AGENT-BRIEF.md`.
3. Paste **Prompt 1**.

**You're done when** the agent has listed the data files, created `.env` and `.gitignore`, and summed up the plan in 3 bullets.
**If stuck**: if the agent can't see the files, you opened the wrong folder. In Claude Code, `cd` into the kit folder and restart it.

## Step 2 · Keys and a test call (5–10)

**Goal**: one paid call to Jev works.

1. Follow `SETUP-KEYS.md`. The main route is TypeSafe direct: one account, one key for Jev. You need no LLM key: the LLM tonight is your coding agent's own model.
2. Paste your key into `.env` after `TYPESAFE_API_KEY=` with a text editor. **Never paste a key into the chat.**
3. Paste **Prompt 2**.

**You're done when** you see Jev's choice, its confidence and the cost of one call (a tiny fraction of a cent).
**If stuck**: see Troubleshooting (401, payment). Can't sign up at TypeSafe? Use the OpenRouter or AIML API fallback in `SETUP-KEYS.md`. No card or no account at all? Pair up with a neighbour, or use the No-Jev-key prompt in `PROMPTS.md`.

## Step 3 · Explore the data (10–13)

**Goal**: know where the difficulty is before you tune anything.

Paste **Prompt 3**.

**You're done when** you can name 2–3 intent pairs that look alike (for example, "pending transfer" vs "transfer not received").
**If stuck**: if the answer is too long, ask for "max 15 lines".

## Step 4 · Scoring and baseline (13–20)

**Goal**: build a fixed scoreboard, then get a first honest number.

Paste **Prompt 4**. The agent will:
- use the **train set** for choosing and the **test set** for checking (no splitting needed);
- write the scorer;
- run the decision model twice on the train set with the plain descriptions from `intents.md`.

**You're done when** you have a table with accuracy, macro-F1, cost per 1,000, **noise** (the gap between the two identical runs) and the top confusion pairs.
**If stuck**: if some rows failed, ask "re-run only the failed rows". If accuracy is suspiciously low (under 20%), the labels are probably misspelled. Ask the agent to check the label strings against `intents.md`.

## Step 5 · Dashboard (20–24)

**Goal**: watch the improvement instead of reading logs.

Paste **Prompt 5**, then open `dashboard.html` in your browser. Refresh it after every run.

**You're done when** the page shows your runs, an accuracy chart, the confusion matrix and the worst examples.
**If stuck**: skip it and ask the agent for a table in chat after each run. It's a nice-to-have.

## Step 6 · Autonomous tuning loop (24–40)

**Goal**: the agent improves the option descriptions by itself, under rules that keep it honest.

Paste **Prompt 6**, then watch the dashboard. While it works, your job is to:
- read the "kept / reverted" lines;
- read the changed descriptions: do they make sense to a human?
- stop it if it starts writing rules about single messages.

**Why the rules exist**
1. **Train / test / final**: a model tuned on the data it is scored on looks better than it is. The test set catches overfitting, as long as the agent never reads its errors to edit prompts, and the final set stays a fair final exam.
2. **Measure noise first**: the same prompt can score a little differently from run to run, and on 200 rows one message is 0.5 points. Without a noise band, the agent will celebrate random luck.
3. **One change per round**: if you change five things and accuracy moves, you don't know which one did it, so you can't keep the good part and drop the bad.
4. **Describe by signs and boundaries, not prohibitions**: a decision model matches the text against each description. "Not about X" puts the words of X into the description, so it often pulls those messages in.
5. **Stop at the plateau, a round cap or a spend cap**: after the real gains, further edits mostly fit individual messages. Train goes up, new data goes down, and money goes out.
6. **Frozen scorer and data**: the agent improves whatever it is scored on. If it could edit the scorer or the data, "better" would mean nothing.

**You're done when** the loop stops on its own and marks a final version. Typically you'll see a few kept rounds and then a plateau.
**If stuck**: past minute 40 and still running? Tell it "finish the current round, then stop and mark the best version final."

## Step 7 · LLM alone + calibration (40–46)

**Goal**: know whether your agent's own model beats the decision model, and whether Jev's confidence can be trusted.

Paste **Prompt 7**. Your agent labels the train set (or a 100-row sample of it) through a fresh **blind subagent** that sees only the message texts and the intent descriptions, never the labels. Your agent has already read the train labels while tuning, so this is what keeps the comparison fair. Labelling 100–200 messages takes a few minutes.

**You're done when** you have:
- a table comparing the decision model and your agent's model on accuracy, macro-F1 and cost per 1,000 (the agent's cost is an estimate);
- a calibration table showing whether accuracy rises with confidence.

Only Jev gives a confidence; the agent's labels have none. If Jev's accuracy rises with confidence, the cascade will work.
**If stuck**: if the subagent gives labels that don't exist, ask the agent to "validate every label against data/intents.md and send the invalid rows again in a new blind batch".

## Step 8 · Cascade (46–55)

**Goal**: the decision model handles the messages it is sure about, and your agent's blind subagent gets only the doubtful ones. You pick the threshold.

Paste **Prompt 8**. Sending only the doubtful 15–25% of messages to the subagent is fast. Read the accuracy-vs-cost chart:
- a **higher threshold** sends more messages to the agent: usually more accurate, more expensive;
- a **lower threshold** is cheaper, and more errors slip through.

The agent part of the cost is an estimate, computed with the same rule for everyone.

**You're done when** `final.md` names one pipeline. Decide which award you're aiming for:
- **Best accuracy**: the best point on the chart;
- **Best value**: the best point at or below $0.08 per 1,000.

**If stuck**: if the cascade is no better than the agent alone, just submit the better of the two. That's a valid finding.

## Step 9 · Final and submit (55–60)

**Goal**: one honest run on the final set, and a score.

1. Paste **Prompt 9**. Jev answers all 200 final rows, the blind subagent labels only the rows below the threshold, and the agent validates `submission.csv` and prints the form values.
2. Open `https://crushing-swear-unseen.ngrok-free.dev/submit`. Enter the team name, pipeline type, models, cost in USD for the 200 final rows (Jev's cost plus the agent's estimate) and a one-line note, then upload `submission.csv`.
3. Read your accuracy, macro-F1 and rank.
4. Keep the 2-sentence description from `final.md` ready in case you win.

**You're done when** your team is on the board, by 20:30.
**If stuck**: if the form rejects the file, see Troubleshooting (CSV format). Don't re-tune on the leaderboard score. You have 5 attempts, but each extra look teaches you about the final set, not about your model.

**Before you submit, check:**
- [ ] The pipeline was chosen on the train set and checked on the test set only.
- [ ] The final set was predicted once, with the final pipeline.
- [ ] `submission.csv` passed validation: 200 rows, exact labels.
- [ ] The cost is for the 200 final rows: Jev's real cost plus the agent's estimate, labelled as an estimate in `final.md`.
- [ ] The team name is the same as on any earlier attempt.
- [ ] From the second attempt on, the team token from your first submission is filled in (the form remembers it in the same browser).

---

## Fast lane (setup took 20+ minutes)

Skip Step 3, Step 5 and the calibration part of Step 7. Paste the **Fast lane prompt** from `PROMPTS.md`. It does a baseline, two quick tuning rounds, blind labels from your agent for the doubtful rows, a cascade and the submission in one go. Still submit, even if only a baseline: a baseline on the board beats a perfect plan in your head.

## Going further (finished early?)

- **Another decision model**: Prompt O1 (needs an OpenRouter key). Tune it separately, because a prompt tuned for Jev isn't optimal for another model.
- **Few-shot examples** for the blind subagent: Prompt O2. Take the examples from the train set only.
- **Per-intent thresholds**: a stricter threshold only for the intents that get confused.
- **A better confidence signal**: use the gap between the top two probabilities instead of the top probability alone.
- **A cheaper second stage**: give the subagent only Jev's top 3 options for that message.
- **Shorter descriptions**: input tokens are the whole cost of Jev. How short can they get before accuracy drops?
- **Error audit**: read the 10 most confident errors. Is the label wrong, or the model?

---

## Troubleshooting

| Symptom | Likely cause | What to tell your agent / do |
|---|---|---|
| `401 Unauthorized` | Wrong or missing key, or the key is under the wrong name in `.env` | Check the name matches `AGENT-BRIEF.md` §5.1 (`TYPESAFE_API_KEY` by default), there are no spaces or quotes, and the file is saved. "Re-read .env and retry one call." |
| `402` / "insufficient credits" / `credit_balance_exhausted` | No balance | Top up on the provider's billing page. The agent must not retry. |
| `429` or `529` | Too many requests, or the provider is overloaded | "Lower parallel requests to 4 and retry with backoff." It usually clears in a minute. |
| Accuracy near 0, or "unknown label" | Label strings don't match `intents.md` exactly | "Use the exact label strings from data/intents.md as option names and validate every prediction." |
| Leaderboard rejects the CSV | Wrong header, missing ids, extra index column, wrong labels | "Validate submission.csv against sample_submission.csv and intents.md, and show me the bad rows." |
| The agent opened or used `final.csv` while tuning, or edited prompts from test-set errors | It forgot the rules | "Stop. Re-read AGENT-BRIEF.md §3. Delete any run that used the final set, revert any change made from test-set errors, and continue on train." |
| The agent labels messages itself in the main chat, or its subagent was given labels | It skipped the blind rule | "Stop. Re-read AGENT-BRIEF.md §5.3. Discard those labels and relabel with a fresh blind subagent that gets only ids and texts." |
| The agent edits `score.py` or `data/` mid-loop | It is "improving" the scoreboard | "Revert score.py and data/ to the step-4 version. They are frozen." |
| Costs show $0 or are missing | Tokens aren't being recorded | "Record input/output tokens on every Jev call and compute cost per AGENT-BRIEF.md §5. Estimate the agent's cost with the §5.3 rule. Recompute for the past runs from their saved tokens." |
| The agent asks for permission on every command | Your agent's normal safety prompts | Approve the ones that run `python3` in the kit folder. Never approve anything that touches other folders. |
| `python3: command not found` | Python isn't installed | On a Mac, run `xcode-select --install`, or tell the agent to "use Node.js instead". |
| The loop runs past minute 40 | No stop condition reached yet | "Finish this round, stop, mark the best version final." |

---

## Repeat at home on your own data

The same flow works for any decision that is a choice from fixed options that a person makes in a few seconds. For example: route a ticket, flag a risky message, tag feedback by topic, decide if a lead is qualified.

1. **Define the decision**: a list of options (at most 255), each described by its signs and its boundary with its neighbours.
2. **Get labels**:
   - Have your coding agent label 400–600 examples through a blind subagent, using written rules ("LLM-as-a-judge").
   - Check 50 random rows yourself.
   - If you agree on fewer than ~90%, fix the **rules** and relabel. Don't patch single labels.
3. **Split**: a train set for tuning, a test set for checking, and a final set (by time, if your data changes over time) that nothing touches until the end.
4. **Repeat Steps 4–9**: baseline, dashboard, tuning loop, LLM alone, calibration, cascade, one final check.

Paste **Prompt 10** from `PROMPTS.md` and fill in the three `< >` lines. Budget: a few dollars, plus an evening.
