# ADR 0262 — A robustness check of a row, and a warning before an account

- Status: Accepted (2026-12-25)
- Round: BT3 (`docs/BT_PLAN.md`). Builds on ADR [0050](0050-leaderboard-final-models.md),
  [0147](0147-tests-on-a-family-fdr-spa-stepm.md) (shuffled copies) and [0259](0259-a-fair-yardstick-for-a-model.md) (the account
  judged). No `app.db` migration (a field of documents that exist), no new dependency.

## Context
A row that passes its role says what happened once. It does not say how easily that breaks: a rule that lives on one
number, one lucky year or on trading at the exact bar looks the same in the table as a sound one. In the code the check is a
**passport**: it is made once and goes with the model.

## Decision
**Six tests of the row's own account,** out of sample and before the holdout (`backtest/passport.py`), one thing changed at a
time and nothing chosen again (except **Start** on a profile's board, whose moved windows choose their own numbers, as a run
that began on another day would have):

| Test | What changes | Passes when |
|---|---|---|
| Costs | every cost doubled | the share of the Sharpe is left |
| Late | every order a bar later | the same |
| Numbers | each number the row chose, by 10, 25 and 50% down and up | the middle run has it left |
| Start | three later starts: of the windows, or of the days the portfolio trades on in each period | the middle run has it left |
| Best part | the best of four equal parts of the days taken out | the share is left |
| Shuffled | the days in another order, in blocks of 21, one order for all the symbols, 50 times | above 95% of the copies |

- **The share** is Settings › Calculations' **Robustness check: Sharpe left**, 50% at first, kept in each check. Beside it, how
  many of the runs still do what the row's role asks; that is shown and does not decide.
- **A test that cannot run says why and is not counted:** intraday boards, symbols on different calendars and a symbol that
  stopped trading before the holdout have no shuffled copies, and a portfolio that trades every day has no later start.
- **It replays the windows the board walked.** Older bars that were added since move them, so the check asks for a new run.
- **It is not a part of the model.** A model's record and meta-label filter are kept by its fingerprint, which leaves the
  check out: checking a model does not make them stale.
- **It is not a search.** The moved numbers are not named, so none can be picked, and no run is counted as a try.
- **It never reads the holdout,** so it can be asked for any row, not only the top one.
- **It runs when its button is pressed,** in the boards' one background runner, and is kept with the row and with the
  models saved from that run, before it or after it.

**Before an account** (the user's answer): a model with no check, or with a failed test, is told in the start panel, and **I
have seen this** has to be ticked. Nothing is blocked. The server does not refuse such a start: it is a reminder to a
person, not a rule of the data, and an account that exists is not touched. The check shows beside the account's name.

## What it measured, before the holdout
The portfolio's rows (ADR 0261) on the 20 ETFs, at 50%: **Fixed** and **Average** passed all six. **Search** passed five and
was above 72% of the shuffled copies only.

## Consequences
- Passing is weak evidence and failing is strong: six passes on one history are not six histories.
- The share of 50% is a choice, not a statistic. A row with a Sharpe of 0.2 that keeps 0.1 passes; its Deflated Sharpe is what
  says that 0.2 was nothing.
- The numbers move one at a time. Two that fail only together are not found.
- The shuffled copies are not chosen on again. Out of sample the numbers were chosen before the days they trade, so on days
  without a pattern any numbers are as good.
- Models saved before this round have no check, so their next account asks for the tick once.
