# Cascade improvement: rules fixed before any variant result was seen (2026-12-02)

- Decision stage: Jev v001, existing runs only (train r0002, test r0003). No new Jev calls.
- Noise band: 1.0 accuracy point.
- Signal choice: variant 1 compares conf vs margin with the base Opus labels. Variants 2-4 use whichever signal gives the higher Best value train accuracy (tie -> conf).
- Grids: conf 0.50-0.90 step 0.05; margin 0.10-0.80 step 0.05.
- (a) Best value: over every (variant, threshold) on train with cost per 1,000 <= $0.08, take the highest accuracy; among points within 1.0 pt of it, pick the cheapest (tie -> lower threshold).
- (b) Best accuracy: highest train accuracy at any cost (tie -> cheaper).
- Test check: blind labels only for test rows below the chosen threshold, same prompt style and model. Keep a pipeline only if test accuracy >= 86.0%.
- Few-shot examples: 10 train rows (one per side of each confusable pair) that Jev answered with confidence >= 0.9, so they are in no batch.
- Agent cost: estimate, chars/4 at public list price: Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50 per 1M tokens.

## Outcome
- (a) Sonnet, margin < 0.25: train 85.0%, test 85.5% (r0019), ≈$0.032/1k → below 86.0% bar, NOT kept.
- (b) Sonnet, margin < 0.40: train 86.0%, test 84.0% (r0020), ≈$0.037/1k → below 86.0% bar, NOT kept.
- Current pipeline (Jev v001 + Opus blind agent, conf < 0.60, test 86.0%) stays final. Nothing run on final.csv.

# Round 2 rules (fixed before any round-2 result was seen)

- Confusable set C = {card_arrival, card_delivery_estimate, pending_transfer, transfer_not_received_by_recipient} (Jev's top choice).
- V1 per-intent thresholds: defer if (Jev pick in C and conf < Tc) or (pick not in C and conf < 0.60). Opus base labels. Tc grid 0.60-0.90.
- V2 voting: defer if conf < T; label = majority of 3 independent blind Sonnet subagents (base prompt); no majority -> first vote. Cost = 3x the single-agent estimate. T grid 0.50-0.90.
- V3 agreement check: defer only if Jev pick in C and conf < T. Opus base labels. T grid 0.50-0.90.
- V4 short Jev descriptions: new version v010 (~8 words per description), run once on train (and once on test as the check). Cascade at the current T = 0.60 with Opus base labels; Jev-only numbers shown too.
- Choosing the setting on train: highest train accuracy with cost per 1,000 <= $0.08; ties -> cheaper; then lower threshold.
- Blind labels are keyed by message id and reused across variants when the prompt and model are the same.
- Replacement rule (user's): a variant replaces the current pipeline only if TEST accuracy >= 87.0% and cost per 1,000 <= $0.08. Otherwise nothing changes.

## Round 2 outcome (bar: test >= 87.0% and <= $0.08 per 1,000)
- V1 per-intent thresholds (0.70 pairs / 0.60 rest): train 85.0%, test 86.0% (r0024), ~$0.052/1k -> not kept.
- V2 3-vote Sonnet (conf < 0.70): train 84.5%, test 82.5% (r0023), ~$0.074/1k -> not kept.
- V3 agreement check (pair intents, conf < 0.70): train 85.5%, test 83.5% (r0025), ~$0.042/1k -> not kept.
- V4 short Jev descriptions v010 + Opus (conf < 0.60): train 84.0%, test 84.5% (r0026), ~$0.047/1k -> not kept. Jev-only v010: train 83.5%, test 82.0%, same Jev cost as v001.
- Nothing passed. Current pipeline unchanged; final.csv not touched.

# Round 3 rule (fixed before any result)
Current pipeline unchanged (Jev v001, confidence < 0.60) except the second stage is a fresh blind Sonnet subagent (same base prompt/descriptions). Labelset "base2-sonnet". Replaces the current pipeline only if TEST accuracy >= 87.0%; otherwise nothing changes.

## Round 3 outcome
Sonnet second stage (conf < 0.60): train 82.5% (r0027), test 85.0% (r0028), ~$0.035/1k. Below the 87.0% bar: NOT adopted. Current Opus pipeline unchanged; final.csv not touched.

# Round 4 rule (fixed before any result)
Same as round 3 (Jev v001 runs r0002/r0003, confidence < 0.60, same base prompt) with fresh blind Sonnet subagents started with effort "high" set explicitly on the Agent call. Labelset "base3-sonnet". Replaces the current pipeline only if TEST accuracy >= 87.0%.

## Round 4 outcome
Sonnet second stage with effort "high" set explicitly (conf < 0.60): train 81.5% (r0029), test 84.5% (r0030), ~$0.034/1k. Below the 87.0% bar: NOT adopted. Current Opus pipeline unchanged; final.csv not touched.

# Round 5, step 1: retrieval few-shot agent alone on train (fixed before any result)
- TF-IDF over lowercased word tokens of train texts only (stdlib). k = 5 nearest train rows shown as "text" -> label before each message; v001 descriptions and instructions otherwise.
- Neighbours exclude every row of the batch being labelled (not only the row itself). Never test rows.
- 8 batches of 25 train rows, random order with seed 7, each labelled by a fresh blind Opus 5.5 subagent, effort unset (as the current pipeline).
- Near-duplicate check: also report accuracy on the rows whose best retrieved neighbour has cosine similarity <= 0.8 (subset; no extra labelling).
- Report: agent-only train accuracy vs Jev v001 (r0002, 82.5%); how many of Jev's 35 errors it fixes (17 of them at conf >= 0.9) and how many Jev-correct rows it breaks.
- Go to steps 2 and 5 only if agent-only train accuracy >= 87.0% and fixed clearly > broken. Test is not touched in step 1.
- Cost estimate: chars/4 at $4 / $20 per 1M tokens (Opus 5.5 list price).

## Round 5 step 1 outcome
Retrieval agent alone (Opus, k=5, batch excluded): train 90.0% (r0031) vs Jev 82.5%. Fixed 21 Jev errors (7 of the 17 at conf >= 0.9), broke 6. Rows without a near-duplicate neighbour (194): agent 89.7% vs Jev 83.0%. Est. $0.73 per 1,000 agent-only. Go criteria met (>= 87.0%, fixed 21 >> broken 6). Test not touched.

# Round 5 step 2: route by pair (fixed before any result)
- Pairs P = {card_arrival|card_delivery_estimate, pending_transfer|transfer_not_received_by_recipient, pending_top_up|top_up_failed, card_not_working|declined_card_payment, card_payment_fee_charged|extra_charge_on_statement}.
- Jev v001 train run r0002; retrieval-agent labels from step 1 (r0031). No new labels, no new Jev calls.
- Route A: send to the retrieval agent iff Jev's top-2 options form a pair in P and (top1 - top2) < M.
- Route B: route A OR confidence < 0.60 (keeps the current low-confidence rule).
- M grid 0.10 .. 1.00 step 0.05 (M = 1.00 means every row whose top-2 is a pair).
- Agent cost per routed row = that row's own prompt block (its message + its 5 examples) + its returned line, plus the fixed prompt head once per batch of up to 25 rows; chars/4 at Opus $4 / $20 per 1M. Jev measured cost on all rows.
- Best value pick: highest train accuracy with cost per 1,000 <= $0.08; among points within 1.0 pt of it, the cheapest (tie -> lower M, then route A).
- Report fixed vs broken against the current pipeline (conf < 0.60 + plain Opus) on train for the pick.

## Round 5 step 2 outcome
Under $0.08 the best is route A M<0.10: train 84.5% at ~$0.061/1k, same as the current pipeline (fixed 4, broken 4 on train) -> no Best value gain. Pair routing beats the current pipeline only above the cap: route A M<0.40 train 88.0% at ~$0.104/1k; M<1.00 89.5% at ~$0.41/1k. Reason: a retrieval prompt costs ~4x a plain prompt per row at Opus prices. Test not touched.

# Round 5 test check: route A M<0.40, Opus retrieval (fixed before the result)
- Test Jev run r0003 (v001). Rows whose top-2 is a pair in P and gap < 0.40 go to a fresh blind Opus retrieval agent; examples are the 5 nearest TRAIN rows (all 200 train rows available; no test rows ever shown).
- Compared with the current pipeline's test run r0018 (86.0%).
- Adopted as the Best accuracy candidate only if test >= 87.0% AND, on test vs r0018, fixed - broken >= 3 and fixed >= 2 x broken.

## Round 5 test outcome
Route A M<0.40 + Opus retrieval: test 86.5% (r0032), ~$0.108/1k. Vs current pipeline r0018: fixed 5, broken 4. Fails the bar (needs >= 87.0% and fixed - broken >= 3): NOT adopted as Best accuracy candidate. Current pipeline unchanged; final.csv not touched.

# Round 5 step 5: retrieval agent on every test row (fixed before the result)
- Fresh blind Opus agents, k=5 nearest TRAIN examples (all 200 train rows), 8 batches of 25 test rows in id order. No Jev in the decision for this run (agent alone, as measured on train: 90.0%, r0031).
- Adopted as the Best accuracy candidate only if test >= 87.0% AND vs current pipeline r0018: fixed - broken >= 3 and fixed >= 2 x broken.
- The two-run + Jev tie-break version needs a second run on train and test; not part of this run.

## Round 5 step 5 outcome
Retrieval agent alone (Opus, k=5 train examples) on all 200 test rows: test 90.5% (r0033), macro-F1 0.905, ~$0.73/1k (estimate). Vs current pipeline r0018: fixed 16, broken 7 (net +9, 16 >= 2x7). Passes: ADOPTED as the Best accuracy candidate. Best value candidate stays the current pipeline (86.0%, ~$0.046/1k). final.csv not touched.
