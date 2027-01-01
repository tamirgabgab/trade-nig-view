# ADR 0330 — An agent's bars start where its first run read them

- Status: Accepted (2027-01-01)
- Round: AG9, item 3 of "Open" in [PHASE5_REVIEW.md](../PHASE5_REVIEW.md), on ADR 0086 (the agent's frame). Amends one sentence of ADR 0129: "accounts
  keep 250,000". Items 4 (indicator versions in the hash) and 5 (snapshots of Day and coin backtests) stay open. `app.db` stays at version 21. No new library.

## Context
Each run of an agent computes everything again from its bars, and compares with its journal. It read the **newest 250,000 bars by count**, so the first
bar it read was not fixed. Two things moved it:

- **Forward:** once a series holds more than 250,000 bars, each new bar drops the oldest. That is 2.4 years of a coin on 5 minutes, 7.1 years on
  15 minutes, 12.7 years of a stock on 5 minutes.
- **Backward:** a first download of 5-minute bars is one year. Older ones come later, by a backfill or by scrolling a chart back.

What a moved first bar does, measured:

- Of the 86 indicators only `obv` and `accdist` keep their first bar for good (they are sums from it). A rule that compares their level with a number
  decides differently. The other 84 agree after their warm-up, to about 1e-9.
- Once the window passes the account's first session, its first trades are gone with the bars. On a test account of 1,535 sessions and 148 trades, a window
  100 bars short left 131 trades and an equity of 180,888.90 in place of 215,684.49.

## Decision
- **A run that writes records the time of the first bar of each series it reads for the first time**, as `frozen.firsts` in the agent's document: `{"BTC-USD 5m": 1735689600}`. Each
  series has its own: the decision bars, a longer interval's, another symbol's (a benchmark). Every later run, view, report and reconciliation reads
  from that bar on, whatever the count. It is the agent's first run, but for a symbol that had no bar by then. A look at an account never writes, and a run at an
  earlier cursor neither.
- **The first run reads what it read before:** the newest 250,000. So an agent's first run still equals its backtest.
- **An agent started before this round** has no `firsts`, and its hash stays as it was. Its next run records them, if all its symbols have bars and every series it reads reaches the agent's start day
  (a finished replay's next run is one to the same moment). If one does not, the agent is read by count as before, until a run where all do. So no bar it may have traded
  is cut for good: a bars cache cleared just before the update would otherwise have done that. A live account's series reach its start, as it was opened on them.
- **A look back is the agent as it ran,** from its first bar to an earlier day. A replay longer than 250,000 bars trades from its first run's first bar, not from its start date,
  and a look at a day before that bar now says so (`too_few_bars`). It used to compute another run there, by count back from that day, with trades the journal does not have.
- **By count as before:** `/backtest`, signals, Ideas, the leaderboard, the recommendations board, the calibration. They have no journal to keep.
- **A trend portfolio** (BT4) reads daily bars, which never come near 250,000: nothing changed.

Two other ways were turned down. *The account's start minus the warm-up* (the review's words) reads fewer bars than the backtest, so a new account would
stop being equal to it, and `obv` would count from another bar. *250,000 bars before the start and all since* needs nothing saved, but older bars that arrive after the
first run still move it.

## What moves
- **No number of an account whose series hold up to 250,000 bars**, and none at the update itself: the first bar recorded is the one that run would have read anyway.
- From then on the decisions of the past stay, where before they could change.
- A view of an account opened a long time ago no longer equals a new `/backtest` of the same dates once the series is longer than 250,000 bars: the backtest is
  by count. Their difference is the bars the backtest dropped.

## Limits
- **An agent from before, with a series already longer than 250,000 bars since its start:** the series begins after its start day, which looks the same as a cleared cache. Nothing is recorded, and it is read by
  count as before. No live account is that old (the first ones are of December 2026); a long 5-minute replay from before can be. So it is for one with
  a symbol younger than its start day, all its symbols together. A new agent on the same strategy is not touched by it.
- **An agent from before, with its cache cleared between the update and its next run,** can still have the history *before* its start day shortened for good, when what is downloaded again reaches that day. Every bar traded is
  there; `obv` and `accdist` count from a later bar, and a start close to that bar has less warm-up.
- **An account retired before this round** runs no more, so it has no first bars and is still shown by count. It would lose its first trades from view after 250,000 more bars.
- **A bars cache that was cleared** downloads the first year again, and not what was before it. Until a backfill brings the older bars back, the run starts at the oldest bar
  there is. If that changes a decision, the run says so, by its late and gone rows, as it does for any bar that changed.
- **Time and memory grow with the account's age**, by the bars since its start alone. On 355,000 bars of 5 minutes (a year after an account that began at 250,000) a run's bars with
  three indicators took 1.4 times as long, and 76 MB at the peak in place of 64. Settings' memory limit (`memory_gb`) covers the long jobs and the requests that estimate their
  size. It has never covered the runs of the agents, and does not now.

## Tests
- `test_agents.py::test_an_agents_bars_start_where_its_first_run_read_them`: the window moves on, and older bars arrive, both with a rule on the level of `obv`. Both fail without the change.
- `::test_a_look_back_is_the_agent_as_it_ran_from_its_first_bar` and `::test_a_finished_agent_from_before_gets_its_first_bars_when_run_again`, with the cleared cache.
- `::test_every_series_an_agent_reads_keeps_its_own_first_bar`: the decision bars, a longer interval's and a benchmark's; a read by count is as before.
- `test_accounts.py::test_an_account_from_before_keeps_its_first_bars_from_its_next_run_on`: a view writes nothing, the hash stays, and the view, the book and the reconciliation agree.
- The tests of before pass unedited: an agent equals its backtest (rtol 1e-12), the snapshots of LP10 and DEF7, and the hash of a definition from before.
