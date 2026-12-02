# Final pipeline

**Marked final:** decision model `v001` (Jev `jev-1.14.0`, TypeSafe direct) → blind agent `v009` (Claude Opus 5.5, same v001 descriptions) for rows with Jev confidence **< T = 0.60**.

Pipeline: `cascade` · decision_version: v001 · agent_version: v009 · T: 0.60

| | Jev only (v001) | Cascade T=0.60 |
|---|---|---|
| Train accuracy | 82.5% | 84.5% (20 rows to agent) |
| Test accuracy | 84.0% | 86.0% (18 rows to agent) |
| Test macro-F1 | 0.839 | 0.858 |
| Cost per 1,000 (test) | $0.0226 | ≈ $0.0456 (est.) |

**T rule (fixed before sweep):** lowest T whose train accuracy is within 1.0 pt of the best T and whose cost per 1,000 is ≤ $0.08. Best T was 0.90 (85.5%) but cost ≈ $0.086.

**Cost note:** Jev cost is measured ($0.042 per 1M input tokens). The agent part is an **estimate** per AGENT-BRIEF §5.3: characters ÷ 4, priced at Claude Opus 5.5 list price, $4 / 1M input and $20 / 1M output tokens.

**Description (2 sentences):** Jev v001 classifies every message with the plain intent descriptions; messages where its confidence is below 0.60 (about 10%) go to a blind Claude Opus 5.5 subagent that never saw labels. On the check set this raised accuracy from 84.0% to 86.0% for about $0.046 per 1,000 messages, under the $0.08 Best value limit.

## Final set (200 rows, run once)

Jev measured $0.0045 + blind agent **estimate** $0.0036 = **cost_usd 0.0082** ($0.041 per 1,000). 188 rows answered by Jev, 12 (confidence < 0.60) by the blind Claude Opus 5.5 subagent (estimate at $4 / $20 per 1M tokens, chars ÷ 4).

## Second candidate: Best accuracy (not yet run on the final set)

Pipeline: `LLM only` · blind Claude Opus 5.5 agent on every row, with the 5 most similar TRAIN messages (TF-IDF) and their labels in the prompt. No Jev in the decision.

| | Train | Test | Cost per 1,000 |
|---|---|---|---|
| Best value (above, cascade) | 84.5% | 86.0% | ≈ $0.046 (part estimate) |
| Best accuracy (retrieval agent) | 90.0% | 90.5% | ≈ $0.73 (estimate) |

Paired on test vs the cascade: fixed 16, broken 7. Agent cost is an estimate (chars ÷ 4, Opus 5.5 at $4 / $20 per 1M tokens).

### Best accuracy: final set (run once)
`submission_best_accuracy.csv` written and validated. cost_usd 0.1505 (**estimate**: chars ÷ 4, Opus 5.5 $4 / $20 per 1M; $0.75 per 1,000; no Jev). Differs from `submission.csv` on 17 of 200 rows.
