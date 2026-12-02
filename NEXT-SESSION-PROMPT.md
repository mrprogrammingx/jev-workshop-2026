Read AGENT-BRIEF.md first and follow its rules (tune on train only, test is a pass/fail check, label blind through fresh subagents, honest cost, $2 cap, ask before any run over $1). Then read final.md, tuning_log.md and cascade_rules.md. They describe everything already tried. Do not repeat those experiments.

## Where we are
- Current final pipeline: Jev v001, plus a blind Claude Opus subagent for rows where Jev confidence < 0.60. Test 86.0%, about $0.046 per 1,000.
- About 30 runs of description edits, thresholds, Sonnet/Haiku swaps, 3-vote and short descriptions all landed between 82% and 86% on test. More of that will not move the number.

## Why accuracy is stuck (please check this first)
Bucket Jev v001's train errors (runs/r0002.json) by confidence. Of 35 errors, **17 have confidence >= 0.9** and only 11 are below 0.6. A confidence-based cascade can never send those 17 to the agent. Examples at confidence 1.00:
- "my card was declined at a restaurant" is labelled card_not_working, not declined_card_payment
- "my top-up hasn't gone through" is labelled pending_top_up, not top_up_failed

These are the dataset's **labelling conventions**, not a lack of understanding. Better wording does not teach them. Labelled examples do.

## What to try, in this order
Fix every rule in cascade_rules.md before you see any result, as before.

1. **Few-shot retrieval for the blind agent.** For each message, find the k = 5 most similar **train** rows (TF-IDF or word overlap, no outside labels) and put them in the subagent prompt as labelled examples. Never use test rows. For a train batch, leave each row out of its own neighbours. Measure the agent alone on all 200 train rows first. This shows whether examples raise the agent's ceiling above Jev.
2. **Route by pair, not just by confidence.** Most errors sit inside the 5 confusable pairs. Try: send to the retrieval agent every row where Jev's top two options are a known pair and the probability gap is under M, **even when confidence is high**. Sweep M on train and report cost per 1,000 for each point.
3. **Cheap Jev ensemble.** Run 3 to 4 existing Jev versions or state framings and average their probabilities. Jev costs about $0.02 per 1,000, so this is almost free. Use the averaged confidence for routing.
4. **Pairwise Jev follow-up.** When Jev's pick is in a pair, ask Jev a second two-option question for that pair. Write those two descriptions from train-example conventions, using a blind subagent that reads only train examples, not from my reading of errors. This avoids the overfitting that hurt v004 and v005.
5. **Best accuracy track (no cost cap).** Retrieval agent (Opus) on every row, with Jev as tie-breaker when two agent runs disagree.

## Judging results more honestly
- One test row is 0.5 points, so differences under about 2 points are noise. Alongside the 87% bar, report a paired comparison against the current pipeline on test: rows fixed versus rows broken. Adopt a change only if fixed is clearly greater than broken.
- Keep Best value (≤ $0.08 per 1,000) and Best accuracy as separate final candidates.
- Do not touch final.csv until I ask. The leaderboard allows 5 uploads, so we can submit both candidates.

Start by checking the confidence bucket numbers above. Then give me the rules and a cost estimate for step 1 and wait for my go-ahead.
