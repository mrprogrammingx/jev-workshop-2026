# Workshop data: bank support messages, 10 intents

**Last Updated**: 2026-12-02

Short messages that customers wrote to a bank's support chat. Each message has one intent (what the customer is asking about). Your pipeline reads a message and picks one of 10 intents. The intents come from five themes (card delivery, card use, transfers, top-ups, charges), with two easily confused intents in each.

## Files

| File | Rows | Columns | What |
|---|---|---|---|
| `train.csv` | 200 | `id,text,label` | Labelled messages. Experiment here: tune prompts and descriptions, pick thresholds, take few-shot examples. |
| `test.csv` | 200 | `id,text,label` | Labelled messages. Check your pipeline here after each round of tuning. Do not tune on it. |
| `final.csv` | 200 | `id,text` | Messages without labels. Your pipeline labels these once; the leaderboard scores them. |
| `sample_submission.csv` | 200 | `id,label` | The submission format, with a placeholder label in every row. |
| `intents.md` | 10 | | The 10 labels and a plain one-line description of each. |

All three sets have the same mix of intents (15 to 25 messages per intent, in the proportions of the original dataset), and no message appears in more than one set.

Message length (characters): train median 50, max 318; test median 49, max 245; final median 47, max 268.

## Submission format

A CSV file with a header row and exactly these two columns:

```
id,label
f001,declined_card_payment
f002,pending_transfer
...
```

- One row for each of the 200 ids in `final.csv` (`f001` … `f200`), each id once.
- `label` is one of the 10 label strings in `intents.md`, written exactly (lowercase, underscores).
- The score is accuracy: the share of the 200 rows where your label matches the reference label.

## Things to know

- The labels come from the original dataset's annotators. Some messages could fit two intents, and a few labels look wrong. That is normal for real support data; the final set has the same kind of noise.
- The descriptions in `intents.md` are deliberately plain. Writing better ones is part of the exercise.
- Do not try to find the final-set labels in the public dataset. Score on `train.csv` and `test.csv` while you work.

## Source and licence

- A public intent-detection dataset created by PolyAI (Casanueva et al., 2020). The organisers share the full reference after the event.
- Licence: Creative Commons Attribution 4.0 International (CC BY 4.0), per the dataset's licence file. You may share and adapt the data with attribution.
- This subset: 10 of the original intents. All three files were drawn from the original training data with a fixed random seed, keeping each intent's share as in the original file, with no exact or near-duplicate messages between or within the files. Texts are unchanged; ids are new.
