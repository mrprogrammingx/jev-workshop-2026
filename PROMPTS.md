# PROMPTS — one per step

Copy a block and paste it into your coding agent (Claude Code, Codex, Cursor or similar). Prompt numbers match the steps in `GUIDE.md`.

These are starting points. Each prompt has a **"Make it yours"** line, and three key prompts (6, 8, 10) also get a **"Write it yourself"** skeleton: the things your own version of the prompt must contain.

---

## Prompt 1: Open the kit · Step 1

```
Read AGENT-BRIEF.md in this folder fully before doing anything else. It is your task, your rules and the API contracts.
Then:
1. List the files in data/ and confirm they match the brief. Show me the first 3 rows of train.csv, test.csv and final.csv.
2. If this folder is a git repository, or might become one, create .gitignore with .env in it.
3. Create an empty .env file with the key names from section 5.1 of the brief, and tell me how to open it in a text editor. I will paste my key there myself, never in this chat.
4. In 3 short bullets, tell me what we are going to build tonight.
Do not call any API yet.
```

- **What to change if…** your agent can't find the files: open the folder that *contains* `AGENT-BRIEF.md` in your agent, not its parent.
- **Make it yours:** add one sentence about who you are ("I'm a PM, explain things without jargon").

## Prompt 2: Keys and a test call · Step 2

```
I have put my Jev key in .env. Without printing any key:
1. Tell me which route you found (TypeSafe direct by default; OpenRouter or AIML API only as fallbacks).
2. Write clients.py following section 5.2 of AGENT-BRIEF.md: retries, failure on missing credit, token and cost counting.
3. Make ONE paid test call to the decision model with the message "I was charged twice for the same coffee" and all intents from data/intents.md as options. Show me the choice, the confidence, the top 3 probabilities, the tokens and the cost.
Make no other call. There is no LLM API call tonight: the LLM stage is you, through a blind subagent (section 5.3).
If the call fails, explain the error in plain words and what I should do.
```

- **What to change if…** the call fails with `401` or a credit error: check that the key sits after `TYPESAFE_API_KEY=` (or the fallback name you used) in `.env`, and that your balance is above zero. See `SETUP-KEYS.md`.
- **Make it yours:** test with a message you write yourself, ideally a tricky one.

## Prompt 3: Explore the data · Step 3

```
Look at data/train.csv and data/intents.md. Do not open test.csv or final.csv. Tell me:
1. How many rows per intent, as a small table.
2. Two typical example messages per intent.
3. Which pairs of intents look easy to confuse, and why: which words or situations overlap. Give one example message for each pair.
4. Anything odd: duplicates, very short messages, labels that look wrong to you.
Keep it to one screen.
```

- **What to change if…** the answer is too long: add "max 15 lines".
- **Make it yours:** ask the question you would ask about your own product data ("which ones would a human also get wrong?").

## Prompt 4: Scoring and a baseline · Step 4

```
Build the evaluation, then a baseline, following AGENT-BRIEF.md sections 2, 4 and 6.
1. Do not split anything: tune on data/train.csv (the train set), check on data/test.csv (the test set). Never open final.csv.
2. Write score.py (accuracy, macro-F1, confusion matrix, top confusion pairs, worst examples) and run.py.
3. Create versions/v001.json for the decision model: the option descriptions are exactly the one-line descriptions from data/intents.md, the state framing is "Message from a customer to a bank's support chat:", comment "baseline".
4. Run v001 on train TWICE, to measure run-to-run noise.
5. Report in a small table: accuracy, macro-F1, cost, cost per 1,000 messages, the noise (difference between the two runs), and the top 5 confusion pairs with one example each.
From now on score.py and data/ are frozen.
```

- **What to change if…** a run fails halfway: ask "re-run only the failed rows and merge them".
- **Make it yours:** before running, write down your guess of the baseline accuracy and compare.

## Prompt 5: The experiment dashboard · Step 5

```
Build build_dashboard.py, which generates dashboard.html as described in AGENT-BRIEF.md section 7: one static file, no external scripts, that opens with a double-click.
It must show the runs table, accuracy over runs with the noise band, and for a chosen run the confusion matrix, top confusion pairs, worst examples and the calibration table.
Make it clear at a glance for someone who is not technical: at the top, a summary with 3–4 big numbers (best test accuracy, its cost per 1,000, number of runs) and one plain sentence on what worked best. Highlight the best run and the latest run, mute the rest. Use plain words in headings and labels ("how often it's right", not only "accuracy"), and one line under each chart saying how to read it. Put the details (confusion matrix, worst examples, calibration) below the summary, collapsed by default.
Rebuild it automatically at the end of every run.py call.
When done, tell me the exact file path to open in my browser.
```

- **What to change if…** the page is blank: "open dashboard.html yourself, check it for errors and fix them". Short on time: skip this step and ask for a table in chat after every run.
- **Make it yours:** add the one chart *you* would want to show your team ("cost vs accuracy for every run").

## Prompt 6: The autonomous tuning loop · Step 6 (key step)

```
Improve the decision model's accuracy by editing the option descriptions, the question and the state framing. Work by yourself in rounds, following this protocol exactly:

1. Data: use only the train set to choose. Check the best version on the test set at the end of each round, only to confirm that a gain on train is real: never read test-set errors to edit descriptions, and never take examples from it. Never open final.csv. Never change score.py or data/.
2. Noise: the noise band is the larger of (a) the difference between the two v001 runs and (b) 1 accuracy point. Re-run a candidate a second time before you declare it the new best.
3. One idea per round: look at the top confusion pairs and the worst examples on train, form ONE hypothesis, and save it as a new version with a comment (what changed, which confusion it targets).
4. Keep only real gains: a version becomes the new best only if its train accuracy beats the best by more than the noise band AND test accuracy does not drop by more than the noise band. Otherwise go back to the best version.
5. How to write descriptions: describe each intent by its signs (typical words, situations) and its boundary with its nearest neighbour, stated positively ("money left my account but the recipient says it hasn't arrived"). Avoid "not X" prohibitions: they often pull the wrong messages in. Do not write rules that name individual training messages.
6. Stop when: 3 rounds in a row bring no real gain, OR 8 rounds are done, OR the loop has spent $0.50, whichever comes first.
7. After every round, print one line: round, version, change, train accuracy, test accuracy, kept or reverted, total spend. Rebuild the dashboard.
8. At the end, mark the best version "final": true for the decision model and explain in 3 sentences what helped and what did not.
```

- **What to change if…** the loop gets stuck around the same accuracy: allow two linked changes per round for one confusion pair, or let it try a different state framing. If time is short, set "4 rounds".
- **Make it yours:** add your own hypothesis as round 1 ("first try adding where the message comes from").

**Write it yourself.** Your own loop prompt must contain:
1. **The goal and the levers**: which metric goes up, and what the agent may change (descriptions, framing). Name the things it may not change: data, scorer.
2. **The data boundary**: choose on the train set, check on the test set (never tune on its errors), never touch the final set.
3. **The noise rule**: measure noise first, and count a gain only if it is bigger than the noise.
4. **One change per round, with a log line**, so every gain can be traced to a change.
5. **The stopping rule**: plateau, round limit or spend cap, whichever comes first, plus "mark the final version".

## Prompt 7: An LLM alone, and calibration · Step 7

```
1. Your own model is the LLM stage (AGENT-BRIEF.md 5.3). You have already read train.csv with its labels during tuning, so you must not label train rows yourself: the blind subagent is what makes this comparison fair. Have a fresh blind subagent label the train set in batches of 25–50. It gets only the ids and texts, the intent descriptions from the final decision-model version, and nothing else. To save time you may use a 100-row sample of train instead: tell me which rows. Score its labels with score.py and save them as a run.
2. Estimate the cost of that labelling with the rule in AGENT-BRIEF.md 5.3. Tell me which model you are running and which prices you used.
3. Calibration of the final decision-model version: on its train run, show accuracy per confidence bucket (buckets from AGENT-BRIEF.md section 7): rows, share of rows, accuracy. Tell me in plain words whether higher confidence really means more often right, and below which confidence most errors sit.
4. Compare in one table, on the same train rows: decision model and your own model: accuracy, macro-F1, cost per 1,000 messages. Mark your model's cost as an estimate.
```

- **What to change if…** the subagent answers with a label that doesn't exist: "validate every label against data/intents.md and send the invalid rows again in a new blind batch". If it is slow: use the 100-row sample in batches of 50.
- **Make it yours:** before it runs, write down whether you expect your agent's model to beat Jev, and by how much.

## Prompt 8: The cascade and its threshold · Step 8 (key step)

```
Build cascade.py (AGENT-BRIEF.md section 8). The first stage is the final decision-model version: it answers every message. Messages with Jev confidence below the threshold T go to the second stage, the blind subagent (AGENT-BRIEF.md 5.3). Reuse the existing Jev runs and the blind labels from step 7. Do not pay again.
1. On train, sweep the threshold T from 0.50 to 0.99. Rows below T need blind labels: reuse step 7's, and have the blind subagent label any missing train rows below the highest T. For each T: share of messages sent to the subagent, accuracy, macro-F1, cost per 1,000 (Jev measured + the estimated subagent cost).
2. Pick T with this rule, decided now before looking: the lowest T whose accuracy is within the noise band of the best T.
3. Check the chosen T on test the same way: the blind subagent labels only the test rows below T.
4. Add an accuracy-vs-cost chart to the dashboard: one point per T, plus "decision model only" and "agent only".
5. Tell me in 3 sentences which pipeline you recommend for (a) Best accuracy and (b) Best value at or below $0.08 per 1,000, and why. Remember the agent part of the cost is an estimate.
Then write final.md with the chosen pipeline (Jev version, T, your model, and the prices used for the cost estimate).
```

- **What to change if…** the cascade is no better than the agent alone: give the subagent only Jev's top 3 options (with their descriptions) for each deferred message, or add 2 train examples per intent to its input (Prompt O2).
- **Make it yours:** replace the threshold rule with your own business rule ("send at most 20% of messages to the agent").

**Write it yourself.** Your own cascade prompt must contain:
1. **The two stages**: Jev first on every message, the blind subagent second on the rows below T only, and that existing runs and blind labels are reused.
2. **The dial**: the range of thresholds to sweep, and the metrics for each (share deferred, accuracy, cost per 1,000 with the agent part estimated).
3. **The choice rule, fixed before the sweep**, and on which set it is made (train).
4. **A check on the test set** of the chosen point, with blind labels for the test rows below T only.
5. **The constraint you care about**: a cost cap, a maximum share sent to the agent, or a minimum accuracy.

## Prompt 9: Final run and submission · Step 9

```
Write predict_final.py as described in AGENT-BRIEF.md section 9 and run it ONCE on data/final.csv for the pipeline in final.md.
1. Jev answers all 200 final rows. Only the rows below T go, as ids and texts, to a fresh blind subagent (AGENT-BRIEF.md 5.3). Merge its labels.
2. Write submission.csv and validate it: header id,label, all 200 final ids once, only exact labels from data/intents.md.
3. Report the cost of the 200 final rows: Jev's real cost plus the estimated subagent cost, and the cost per 1,000. Label the agent part as an estimate in final.md.
4. Print the values for the leaderboard form (section 10): team, pipeline, models, cost_usd, note.
5. Write a 2-sentence description of our approach into final.md (what we did, what made the difference), in plain English, for a 30-second talk.
Do not submit it yourself.
```

- **What to change if…** the validation fails: "show me exactly which rows are wrong and fix only the format". Don't re-tune at this point.
- **Make it yours:** rewrite the 2 sentences in your own voice. You may be the one saying them.

---

## Fast lane prompt · use if setup took 20+ minutes

```
Read AGENT-BRIEF.md. We are short on time: about 20 minutes. Do this with minimal chat:
1. score.py and run.py as in the brief. No dashboard; print a table after each run.
2. Decision-model baseline v001 on train (once).
3. Two rounds of improving the decision-model descriptions for the top confusion pairs (keep a change only if train accuracy rises by more than 1 point).
4. A cascade sweep on train from T 0.50 to 0.95: a blind subagent (brief 5.3) labels only the train rows with Jev confidence below 0.95. Pick the lowest threshold within 1 point of the best, and check it once on test (blind labels for the test rows below T only).
5. Write final.md, run predict_final.py once, validate submission.csv and print the form values, with the agent cost estimated by the rule in 5.3.
Stop and ask me before spending more than $0.50.
```

## No-Jev-key prompt · LLM-only track, using your coding agent's own model

Use this only if you can't get a Jev key and can't pair with someone. Limits: there are no confidence scores (so no cascade and no calibration), and the cost is an estimate.

```
We have no Jev key. The whole pipeline is the LLM stage: you label through the blind subagent in AGENT-BRIEF.md 5.3. Never label rows yourself in this conversation.
1. Read data/intents.md. Write a labelling guide: for each intent, its signs and its boundary with the nearest neighbour. Use train.csv only to learn the intents.
2. Test honestly: a fresh blind subagent labels the 200 rows of test.csv from batch files with only their ids and texts, using the guide (and optionally a few examples from train). It never sees the test labels. Then score with score.py and show me the confusion pairs.
3. Write the 200 rows of final.csv, as ids and texts only, into batch files of 25–50. A fresh blind subagent labels them with the same guide. Write and validate submission.csv.
4. Estimate the cost of the final-set labelling with the rule in AGENT-BRIEF.md 5.3. Tell me the model and the prices you used, and say clearly that it is an estimate.
```

On the form, choose pipeline `LLM only` and write in the note that the labels came from the coding agent's own model through a blind subagent and that the cost is an estimate.

## Optional prompts · for the quick ones

**O1: another decision model**
```
This needs an OpenRouter key in .env; if there is none, tell me and stop. List the other decision models available on OpenRouter (AGENT-BRIEF.md 5.4) with their prices. Run the best candidate on train with our final descriptions copied into a new version, then tune it for 3 rounds with the Prompt 6 protocol. Compare it with Jev in one table.
```

**O2: few-shot examples for the blind subagent**
```
Create a new agent version that adds 2 example messages per intent from the TRAIN set (never test, never final) to what the blind subagent receives (AGENT-BRIEF.md 5.3). Have a fresh blind subagent label the same train rows as in step 7, leaving out the example rows themselves. Compare accuracy and estimated cost per 1,000 with the version without examples.
```

---

## Prompt 10: Repeat at home on your own data · GUIDE "Repeat at home" (key step)

```
I want to repeat tonight's workflow on my own classification task. Read AGENT-BRIEF.md and the runs/ and versions/ folders to see how we worked, then adapt everything to my task:

My decision: <what is being decided, e.g. "route each support ticket to one of 8 teams">
The options: <the list, each with a one-line description; at most 255 options>
My data: <file path, which column has the text, roughly how many rows, any dates>

1. Help me sharpen the options: is each one a choice a human could make in under 10 seconds? Do any overlap? Suggest an "other" option if needed.
2. Labels: if my data has no labels, have a fresh blind subagent (AGENT-BRIEF.md 5.3: your own model, given only ids, texts and explicit written rules per option) label 400 rows as an LLM-as-a-judge. Then give me 50 random rows to check by hand in a simple HTML page. Report the agreement between me and the judge. If it is below 90%, fix the RULES (not individual labels) and relabel.
3. Split: if the data has dates, use the most recent 30% as the final set. Otherwise use a random 30%. Split the rest into a train set and a test set.
4. Then repeat steps 4–9 of tonight: baseline, dashboard, the tuning loop with the same protocol, your own model alone through the blind subagent, calibration, cascade. Do one honest final check on the final set.
5. Finish with a one-page summary: accuracy, cost per 1,000 decisions (with the agent part estimated by the 5.3 rule), and what it would cost per month at <my monthly volume>.
Keep the Jev key in .env and the same spending rules.
```

- **What to change if…** you have fewer than 200 examples: label more first. With fewer than ~20 per option, the noise swamps every change.
- **Make it yours:** fill in the three `< >` lines carefully. They matter more than anything else in this prompt.

**Write it yourself.** Your own version must contain:
1. **The decision and its options**, each described by signs and boundaries.
2. **Where the labels come from** (a blind subagent with written rules per option), and how a human checks them (sample size, agreement target, fix rules not labels).
3. **The split**: a train set, a test set and a final set kept untouched until the end, by time if the data changes over time.
4. **The tuning protocol** from Prompt 6: noise, one change per round, stopping rule.
5. **The decision you will make at the end**: the metric and the cost target (Jev measured, the agent part estimated) that decide the pipeline.
