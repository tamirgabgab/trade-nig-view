# ADR 0331 — The backtest's numbers are recorded, and move only on purpose

- Status: Accepted (2027-01-01)
- Round: AG10, item 5 of "Open" in [PHASE5_REVIEW.md](../PHASE5_REVIEW.md), on ADR 0037 (the engine), 0070 (a coin's day) and 0174 (`near`). No file of the
  app changes, and no number of it. `app.db` stays at version 21. No new library.

## Context
The engine is held to a golden model, a second code of the same rules. A round that changes both by mistake passes. The model also takes as given what
`app.backtest.market` and `app.backtest.runs` hand to the engine: where a session ends, whether units are whole, how many bars a year has.

Recordings of `/api/backtest` from earlier rounds (`def6`, `lp8`, `lp10`, `xy1`) hold AAPL on 1h, daily and weekly bars, with four kinds of exit: a rule's, the
opposite signal, a stop and the last bar. Nothing held a Day run, a coin, any other exit, a priced order, a size other than the whole account or a typed cost.

## Decision
- **Six runs are recorded** (`backend/tests/engine_runs.py`), through `/api/backtest` on the test data, each compared at 1e-12 (`near`):

| Run | Bars | What it is there for |
|---|---|---|
| `day` | AAPL 5m | flat at the session's close, no entry in its last 15 minutes |
| `day_exits` | AAPL 5m | stop, target, trailing, break-even and time stop; slippage (by the price and by the range), a fee a unit and a fill |
| `day_orders` | AAPL 5m | a limit order that lives three bars, a position closed in two parts, a size by risk |
| `coin_day` | BTC-USD 5m | the session is the UTC day, weekends too; units are fractions |
| `coin_swing` | BTC-USD 1h | trailing stop, a short's borrow, interest on idle cash |
| `position_orders` | AAPL 1D from 2024 | a stop order, a size by the volatility forecast under a VaR cap, interest, borrow |

- **What is recorded is the numbers** (trades, equity, decisions and the metrics), not the whole response. A field that a round adds moves nothing here, and is
  recorded the next time the command writes.
- **The coin's 5m bars are a file of their own**, `tests/fixtures/engine/bars/BTC-USD.csv`: eight UTC days of a seeded random walk. The e2e data has no such
  bars, and adding them there would change what its screens and boards find.
- **The golden model runs too**, on the very arguments each run gave the engine. So a number is not recorded on the word of one code.
- **The recording moves only on purpose.** `scripts/engine_snapshot.py` prints which runs moved, before and after, and where first. It writes only with `--write`. A
  change that is meant is the user's decision, and its ADR holds that table. The test's failure prints the same table.
- **A run must take its path.** A test asserts each run's exits, both sides, orders that expire and are cancelled, a close in parts, sizes under the whole
  account, a Saturday's trade and the interest, so that a new recording cannot lose one of them silently.

## What was checked before recording
- The golden model gives the same twelve runs (six, and the hindsight of each): every trade, and the equity within 1e-13.
- By a separate reading of the CSV files: no Day trade crosses its day (New York's for AAPL, UTC for the coin), none opens in the last 15 minutes, and a
  session's exit is at its last bar's close. Where a part was sold before, the trade's exit price is the mean of the two parts by their units.
- The Sharpe ratio and the net profit of all six equal the same formulas written by hand, the Sharpe within 4e-12. **No error was found.**
- 26 small changes of the code, one at a time (a target 1% nearer, a fee 1% higher, a coin's day an hour shorter, a cap of 9 trades in place of 10). Each fails the
  recording. 12 of them do not fail the golden comparison on the same arguments, among them the session's close, the last 15 minutes, whole units and the bars of a year.

The last check changed the runs twice: the VaR cap never bound at 3%, and a risk of 1% always bought with all the cash. They are 2% and 0.1% now.

## Limits
- Not recorded: the measured bid-ask spread and the auction fills (both need downloaded tables), Python strategies, stop-limit and auction orders, sizes in units,
  in money and by HAR-RV, a half day, another exchange's hours, and ruin. The golden test covers the engine's part of most of them.
- An account is not recorded here: a test holds an agent to its backtest, and the recordings of `def7` and `lp10` hold an account.
- The bars are synthetic. The recording says that numbers did not move, not that a strategy is good.
- A change that is meant meets the earlier recordings as well. The command does not write those: each test says where its own came from.

## Tests
`tests/api/test_engine_snapshot.py`: `test_no_pinned_number_moved`, `test_the_smallest_move_is_a_row_of_its_run` (the comparison itself), `test_the_golden_model_gives_the_same_runs`, `test_each_run_takes_the_paths_it_is_there_for`. About two seconds.
