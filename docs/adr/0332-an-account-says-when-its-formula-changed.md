# ADR 0332 — An account says when its formula changed, and no number moves without a version

- Status: Accepted (2027-01-01)
- Round: AG11, item 4 of "Open" in [PHASE5_REVIEW.md](../PHASE5_REVIEW.md), on ADR 0086 (the agent), 0090 (live accounts) and 0331 (the recorded runs). No number of
  the app moves. `app.db` stays at version 21. No new library.

## Context
A paper account is frozen by a hash of its definition, its strategies and their files. What computes them is code of ChartLab: an indicator whose formula an update
changes decides the account's whole past again at the next run. It showed only as rows "gone" and "late", with no reason. Each indicator has a `version`, and four were
raised so far (`hurst`, `hv`, `opening_range`, `stoch_rsi`), but only a saved chart template compared it, and no test asked for a new one when the numbers moved.

## Decision (the user's four answers, 2027-01-01)
- **The account goes on.** The versions are not in the hash, and nothing refuses a run: a hash with them would have stopped every account at such an update. Every
  hash and every running account stays as it is.
- **A run writes the versions it was computed with**, in its journal row, where they are not the last run's: the engine's and each indicator's that was read, with
  those inside an expression and the ATR of a distance. One that changed is a row of its own first, kind `version`: `sma 1 → 2`.
- **The engine has one version**, `ENGINE_VERSION` in `app/backtest/engine.py`. It stands for the costs and sizes, an account's weights and limits and the trend
  portfolio too, which reads no indicator.
- **The mark is on the card only**: **Formula changed** on the profile's card, in Home's table and beside the account's name, with a line of what changed, when, and how
  many rows of the journal the new version does not give or gives beside them. No note in the notification centre, no message of Telegram, and no Claude tool reads it.
  The past orders and fills that the new version decides make no note either (they would have counted as decisions taken "While ChartLab was closed"); what is new since
  the last run does, and so does a kill switch, wherever it fired, since it stops the account
  (found at an earlier close, its note says that everything was sold then, not that it will be).
- **CI holds the versions.** Every indicator's numbers are recorded with its version (`tests/fixtures/indicators.json`), and the engine's with its own. Numbers that
  moved under the same version fail, and the message names the indicator and what to raise. `scripts/engine_snapshot.py --write` refuses to record them too.
- **Seven accounts join the recorded runs** of ADR 0331: two strategies in each of the six weightings, one of them under all five limits, and a trend portfolio of a
  week's and a month's rhythm. An indicator that moved moves the runs that read it (EMA, ATR): the command then says so, and leaves to the round whether the engine did too.

## What is recorded of an indicator
Each of the 87, read as an account reads it, on 800 daily and 800 5-minute bars of the test data: at its defaults, with shorter lengths, and with every other option of
each choice and switch. An output is kept as, for each block of 100 bars, how many values it has and their weighted sum. The tolerance is the golden tests' (1e-9 of the
block). The expression language is held by expressions that use each of its functions.

- **An addition is no move.** A new option, output or function fails only until the command records it, under the same version: no account's numbers changed.
- **An expression does not move with what it reads.** It gives other numbers when its RSI does, and the RSI's new version says so to the accounts that read it. Only a
  change of the language itself needs a version of `expr` and `expr_price`, so each of its functions is recorded on prices alone.

## Limits
- An account from before this round takes its versions from its next run, with no mark: what it was computed with until then is not known.
- Once marked, always marked: its record is of two formulas. A new account has one.
- The mark says that the code changed, not that a decision did. The counts say that, of the run that took the change: a bar made final, or a dividend that rescaled the history, in the same run is
  counted with it.
- Not held: one bar that moves by less than some millionths of itself, a combination of choices that no recording has, another benchmark symbol, and a strategy's own Python code (its file is in the
  hash). The other limits are ADR 0331's.
- A recorded expression that an indicator no longer accepts (a parameter removed, which the rules forbid) asks for a version of `expr` too.
- HRP's account is on two symbols. No two symbols of the test data are correlated, and the order of three in such a tie follows the processor's rounding: a diagonal that
  should be 0 is about 1e-8, far above the 1e-12 of a tie. That is how the app computes it today, found here and not changed (PHASE5_REVIEW, Open 11).
- `version` is raised by hand. CI says when; what moved is for the round's ADR.

## Tests
`tests/api/test_versions.py` (the journal's row once, the hash unmoved, the engine, an account from before, a retired one, no Claude tool), `tests/golden/test_indicator_versions.py`
(every indicator, every output with a value, one bar that moves, an average wherever it is chosen, an expression, an addition), `tests/api/test_engine_snapshot.py` (the accounts take every limit, weighting and rhythm),
`AccountDetail.test.tsx`, `AgentsHome.test.tsx`, `AgentsPage.test.tsx`. Checked by hand: MACD's formula and the engine's slippage changed without a version, and each
test failed with the name of what to raise. The recordings were read again under three other kernels of the matrix library (Prescott, Nehalem, Haswell): none moved, the
largest difference 1e-13. A weight or an amount 0.01% off in each of the spreads and in a limit, and one decision day less in the trend account, each fail their own recordings.
