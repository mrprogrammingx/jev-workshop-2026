# SETUP-KEYS — account, billing, key

You need **exactly one key: for the decision model, Jev by TypeSafe**. You need **no LLM key**: the LLM in this workshop is your coding agent's own model, which runs on your Claude, ChatGPT, Cursor or similar subscription.

**Checked online**: 2026-11-30. Prices and sign-up rules change often. Anything marked `[NEEDS_VALIDATION]` could not be confirmed and should be checked on the provider's page at the time you sign up.

**Do this before the evening if you can.** Payment checks and card confirmations are the slowest part of setup.

---

## Which route?

| Route | Decision model | Accounts | Smallest top-up |
|---|---|---|---|
| **A: TypeSafe direct (main route)** | Jev (`jev-1.14.0`) | 1 | Not published `[NEEDS_VALIDATION]` |
| B: OpenRouter (fallback, only if you cannot sign up at TypeSafe) | Jev (`typesafe/jev-1.14`) | 1 | $5 + fee (about $5.80) |
| C: AIML API (fallback, only if you cannot sign up at TypeSafe) | Jev (`typesafe/jev-1.14`) | 1 | $20 `[NEEDS_VALIDATION]` |

Whichever route you take, it is only for Jev.

## Route A: TypeSafe direct (main route)

1. Go to **console.typesafe.ai** and sign in with Google or an email code. There is no password.
2. TypeSafe paused new sign-ups on 2026-09-22. A source dated 2026-09-29 says they reopened on 2026-09-28, but other pages still describe them as paused. If you can't sign up, use Route B or C. `[NEEDS_VALIDATION]`
3. New accounts get **no free credit** (as of late September 2026). Buy credit on the **Billing** page. One user bought $10, which expires one year after purchase. The minimum top-up is not published `[NEEDS_VALIDATION]`.
4. Create a key at **console.typesafe.ai/keys**. Copy it once, straight into your `.env` file as `TYPESAFE_API_KEY` (see "Where the key goes").
5. Price: $0.042 per 1M input tokens, output free.

## Route B: OpenRouter (fallback for Jev)

Use this only if you cannot sign up at TypeSafe.

1. Go to **openrouter.ai** and sign up.
2. Go to **Credits** and buy **$5**. OpenRouter adds a 5.5% fee with a $0.80 minimum, so $5 costs about $5.80. The $5 minimum comes from a third-party source `[NEEDS_VALIDATION]`. Credits may expire after one year.
3. Go to **Keys** and create a key. Copy it once into `.env` as `OPENROUTER_API_KEY`.
4. Jev on OpenRouter is $0.042 per 1M input tokens, output free, no OpenRouter markup. Every response reports the exact cost.

## Route C: AIML API (fallback for Jev)

Use this only if you cannot sign up at TypeSafe.

1. Sign up at **aimlapi.com** (sign-in page: aimlapi.com/app/sign-in).
2. Top up. The help centre lists a **$20 minimum** `[NEEDS_VALIDATION]`. Check that auto-renewal is off.
3. Create a key in the key dashboard. Copy it once into `.env` as `AIMLAPI_API_KEY`.
4. Jev: endpoint `https://api.aimlapi.com/v1/decisions`, model `typesafe/jev-1.14`. The AIML API price for Jev is not on its model page `[NEEDS_VALIDATION]`.

---

## Where the key goes: never in the chat

1. Your agent creates an empty `.env` file in the kit folder (Prompt 1).
2. Open `.env` in a text editor and paste your key after the matching name, for example `TYPESAFE_API_KEY=...`. Save the file.
3. Don't paste keys into the agent chat, Slack or screenshots, and don't commit them. `.env` must be listed in `.gitignore`.
4. After the evening, delete or rotate the key on the provider's Keys page if you shared your laptop screen.

---

## What the evening costs

The data is 600 short messages (200 train + 200 test + 200 final). One message is about 15 tokens.

**Real spend: Jev only.** The LLM side is covered by your coding agent's subscription, so it adds nothing to your bill.

| What | Tokens per message (input) | One run on 200 messages | Runs tonight | Subtotal |
|---|---|---|---|---|
| Jev (all 10 options described in each request) | ~600–1,000 | ~$0.005–0.008 | ~20–25 (baseline, tuning loop, test checks, final set) | **~$0.10–0.20** |
| **Total real spend** | | | | **~$0.10–0.20** |

Cost per 1,000 decisions (the Best value metric). The agent's labelling cannot be read from a bill, so everyone **estimates** it with the same rule (`AGENT-BRIEF.md` §5.3): characters ÷ 4 = tokens, times the public API list price of the model the agent runs (default $1 per 1M input and $5 per 1M output tokens if the price is unknown).

| Pipeline | Cost per 1,000 |
|---|---|
| Jev only | ~$0.03–0.04 (measured) |
| Agent only (LLM only) | Estimate. Roughly $0.05–0.10 at the default prices; several times more at a premium model's list price |
| Cascade | Jev + (share sent to the agent × the agent's estimated cost) |

Any top-up is far more than you will spend. Your agent stops and asks before a run over $1, or before passing $2 in total.

---

## No Jev key? Two fallbacks

1. **Pair up.** Work with a neighbour on their laptop and key. The rules allow pairs, so submit as one team.
2. **LLM-only track with your coding agent's own model.** Your agent labels every message itself through a blind subagent; no API key is needed. Use the "No-Jev-key prompt" in `PROMPTS.md`. Limits:
   - There are no confidence scores, so no cascade and no calibration.
   - The cost is an estimate. Enter it and say so in the note.
   - It is slower: 200 rows take several minutes of agent time.

---

## Sources (checked 2026-11-30)

- TypeSafe docs: [API (System One)](https://docs.typesafe.ai/api), [Quick start](https://docs.typesafe.ai/introduction/quickstart.md), [Models and prices](https://docs.typesafe.ai/models.md), [Errors and limits](https://docs.typesafe.ai/api/errors.md)
- TypeSafe sign-up and credit status (third party): [Qualiteg, 2026-09-29](https://journal.qualiteg.com/jev-typesafe-ai-pricing-python-hands-on/), [Flavio Copes, updated 2026-10-09](https://flaviocopes.com/jev-api-key/), [jev-ai.org, 2026-09-30](https://jev-ai.org/blog/is-jev-free/)
- OpenRouter: [Decisions guide](https://openrouter.ai/docs/guides/features/decisions), [Jev model page](https://openrouter.ai/typesafe/jev-1.13), [FAQ: fees, credits](https://openrouter.ai/docs/faq)
- AIML API: [Jev reference](https://docs.aimlapi.com/api-references/decision-models/typesafe/jev.md), [Plans / top-up](https://help.aimlapi.com/article/25-subscription-plans)
