# Decision-model tuning loop (2026-12-02)

Rules fixed before the loop: noise band = max(v001 run gap 0.5, 1.0) = **1.0 pt**. Train score = mean of two train runs. Kept only if train beats best by > 1.0 AND test drops by no more than 1.0 vs the best's test. Test used only as a pass/fail check (headline accuracy only; no test errors read).

| Round | Version | Change | Train (mean) | Test | Result | Train errors with conf < 0.7 | Total spend |
|---|---|---|---|---|---|---|---|
| 0 | v001 | baseline (intents.md descriptions) | 82.25 | 84.0 | start | 15 / 36, 14 / 35 | $0.0136 |
| 1 | v002 | card_arrival vs delivery_estimate: ordered-and-waiting vs general shipping question | 84.0 | 82.5 | reverted (test −1.5) | 10, 12 | $0.0285 |
| 2 | v003 | transfer pair: pending status vs named recipient says not arrived | 82.0 | – | reverted (no train gain) | 18 | $0.0335 |
| 3 | v004 | card_arrival = "their new card"; estimate = timing, country, date, speed | 85.0 | 83.0 | **kept** (test −1.0, at the limit) | 10 / 30 | $0.0433 |
| 4 | v005 | transfer pair: seller / EU transfer = pending; friend waiting = not received | 86.75 | 82.0 | **kept** (test −1.0, at the limit) | 7 / 26, 9 / 27 | $0.0592 |
| 5 | v006 | fee for card payment vs small £1/$1/€1 statement charge | 87.5 (1 run) | – | reverted (+0.75, inside noise) | 10 | $0.0697 |
| 6 | v007 | widen "not received" to "money has not arrived, where did it go" | 86.5 | – | reverted | 12 | $0.0750 |
| 7 | v008 | question wording: "main problem… closest situation" | 86.5 | – | reverted; 3 rounds without gain → stop | 12 | $0.0804 |

Final decision-model version: **v005** (`"final": true`). Cost ≈ $0.027 per 1,000 messages (633 input tokens per message).

Warning: test accuracy slid 84.0 → 83.0 → 82.0 across the two kept versions, each step exactly at the 1.0 limit. Paired count on test: 4 rows v001 got right and v005 got wrong, 0 the other way. The train gains did not carry over to test.
