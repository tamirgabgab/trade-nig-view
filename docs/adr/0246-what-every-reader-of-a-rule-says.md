# ADR 0246 — What every reader of a rule says: age, scale, distance and region

- Status: Accepted (2026-12-23)
- Round: LK16 (`docs/LK_PLAN.md`), the close of Phase LK; the findings are in `docs/LK_REVIEW.md`. Amends ADR 0213 (the
  rolling Sharpe), 0219 (the distance), 0227 (the Phase plane), 0233 (the Schematic) and 0240 (state machines). No new
  dependency and no `app.db` change.

## Context
Five screens read one rule: the check, the Watch board, the Logic analyzer, the Phase plane and the Schematic. Each round
tested its own against a reference. The review asked what no round could: whether they agree with each other, on random
rules, bar by bar. Where they did not, one of them was wrong, and some of the fixes move a number.

## Decisions
- **A bar is as old as it was when it closed.** `Age (days)` counted every bar's age to now, so a past bar was never
  fresh and `Age < 3` was false over the whole history of the lanes, while the check that ran on that bar had found it
  true. Now each past bar's age is 0 and the newest closed bar is counted to now, as the check does. The number on the
  newest bar, which is all that a screen, a check and the Watch board read, does not move. A row that looks back
  (`ago`, a cross, held for) reads the ages of its past bars, which are 0.
  - Rejected: refusing `Age` in a watcher (it was the first fix, and it would have dropped stored alerts at load); the age
    of a past bar at the next one's close, which is a fact about the calendar and not about the data.
- **A rolling Sharpe is read on 5,000 bars in an intraday watcher.** Its scale is the number of bars in a year, measured on
  what was read. A check read twenty times the look-back, 1,280 bars at the default, and got another year than the chart.
  The error of the scale, median and largest, against the scale on all the bars so far, on New York's sessions of 2021 to 2024:

  | Bars | On 1,280 bars | On 5,000 bars |
  |---|---|---|
  | 1h | 0.19 % / 0.85 % | 0 |
  | 30m | 0.54 % / 1.32 % | 0 |
  | 15m | 0.93 % / 2.93 % | 0.21 % / 0.74 % |
  | 5m | 2.46 % / 7.4 % | 0.78 % / 2.35 % |
  | 1m | 9.29 % / 24.7 % | 3.27 % / 7.37 % |

  **A number moves:** an intraday watcher on `rolling_sharpe` may fire on another bar than before. Daily and longer bars do not
  move: there the year is not measured. Historical Volatility annualised has the same limit; it is older than this phase and was
  left as it is here (ADR 0252 gives it the same 5,000 bars).
- **A σ only where the gap moves on every bar.** The Watch board's σ is the size of a typical one-bar change. An indicator on a longer
  interval changes once in many bars, and a flag (the Squeeze's `on`, `sign`, an `if` between two numbers) jumps between a few
  values, so a σ of theirs was a number about something else. They have none, like a clock or a counter. The price against a weekly average
  keeps its σ: that gap moves with the price. A flag of an indicator that is drawn on the price is no price, so it has no distance in
  ATR.
- **A sum with an undecided part is undecided.** A score's line showed the sum of the parts that were known, which can be
  above the threshold while the score is not true.
- **A machine's rows are not counted on the bar that moved it.** They are read from the next bar on (ADR 0240), and the board said
  "the rule holds" of a row that did not lead anywhere yet. Their values are shown, with nothing counted.
- **A mark is not a number a new watcher is offered.** An indicator's marks (the Chandelier Exit's Buy / Sell, a cross) have a value
  on their own bar only: between two of them a row is undecided and never false, so a watcher on one fired once and did not re-arm.
  A stored rule keeps its row, and the screener and a strategy, which do not re-arm, still offer them.
- **A machine that is new here takes its state from the whole history when its tail does not tell it.** A machine that goes from one
  state to the other without Idle, and whose conditions read a value from the state's start (a stop and reverse), may not come
  together on a check's bars. With no state to go on from, each check asked the same bars again: it stayed "Not known yet" and never
  rang (299 of 299 daily checks), while the Logic analyzer, on all the bars, knew it on each of them. The first check of a symbol, one
  after Resume and one after a long gap now read once more, up to 20,000 bars, when their bars do not tell; so does a machine that is
  still not known, once after ChartLab starts, which mends the ones saved before. Daily bars are then whole.
  What happened on them is history and fires nothing, and from then on the kept state is enough.
  - Rejected: reading more on every check of a machine that is never known.
  - Limit: on intraday bars 20,000 is a year of 5m. A machine that even this does not tell stays not known.
- **5,000 ways are followed, not 1,000.** A machine with limits of 250 was not known on any bar of 26 years, while the Watch board, on
  its tail, knew it: the count is of all the ways over the bars, not of those open together. At 3,000 and more the
  same machine is known from bar 700 on; the walk over 6,500 bars costs up to a second, once.
- **The symbols paused or muted on the Watch board are part of the watcher's settings.** They now go with a copy and come back with an
  undone delete; both lost them, and a symbol that was paused began to ring.
- **The region of the Phase plane is the rule itself.** The plane is now held to a reference: move the last bar to each
  place and evaluate the rule. Three things differed. Inside its band a Schmitt trigger gives what it gave before, and is undecided
  when nothing is known before; the plane held the whole trigger. `rose` and `fell` have a region like a crossing's: only when the
  bar before was on the other side. A threshold written with arithmetic (`close > sma(20) * 1.5`) has its line where the
  arithmetic puts it.

## Consequences
- `backend/tests/api/test_rule_readers.py` draws random watchers and checks, bar by bar, that the five readers agree and that
  the log holds exactly the firings the Logic analyzer marks. It runs six rules in CI, and as many as asked by hand; the round
  ran about 400.
- A stored watcher is not touched. One on an intraday rolling Sharpe, or one that looks back over `Age (days)`, may from now on fire on
  other bars. A stored machine that was "Not known yet" may be known, and ring, from the next bar on.
