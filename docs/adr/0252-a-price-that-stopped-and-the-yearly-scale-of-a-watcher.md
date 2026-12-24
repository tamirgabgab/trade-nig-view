# ADR 0252 — A price that stopped has no Stochastic RSI, and a watcher measures the year on 5,000 bars

- Status: Accepted (2026-12-24)
- Round: after Phase LK, by the user's decision: the two findings of `docs/LK_REVIEW.md` that LK16 left, because the first moves
  a golden model and the second an older indicator. Amends ADR 0246. No new dependency and no `app.db` change.

## Context
- **Stochastic RSI** divides by the range of the RSI over its window. When the price stops, the RSI stays where it was, but
  Wilder's two averages go on shrinking, and the rounding of their ratio moves the RSI by about 1e-14. `span > 0` took that for a
  range and stretched it to 0..100. The golden model did the same.
- **Historical Volatility** annualised multiplies by $\sqrt{N}$, the bars a year measured on the bars read. A watcher read 1,000 bars
  for the default length 21. ADR 0246 gave the Rolling Sharpe, which has the same scale, the longest tail; `hv` was left.

## Decisions
- **A range of the RSI of 1e-10 or less is none.** The value is empty, as Pine's `na`, and so are the averages over it.
  - The constant lies between two measurements: the rounding on a price that stopped, over windows of 2 to 5,000 bars after RSI
    lengths of 14 to 5,000, reached 3e-13; one tick (0.01) on a price of 100,000 at an RSI length of 5,000 moves the RSI by
    5e-9, and at the default length by 1e-5.
  - The golden model does not use the constant. It says the same from the definition: a window in which the source did not change has
    no value. The two agree on every bar of the fixtures.
  - **Numbers move:** no bar at the default lengths (14, 14, 3, 3) on any of the golden frames. At lengths 5 and 3, five bars of
    AAPL become empty (they read 0 or 100). At a Stochastic length of 2, every bar that closed where the one before it did, and
    the averages over it. The spec's version is 2, so a template that holds the indicator is refused until it is saved again
    (ADR 0156's rule for a changed computation).
  - A straight run so long that the RSI is within 1e-10 of 0 or 100 and stays there is empty too, as a run from the first bar was.
  - Rejected: comparing the source inside `compute` (a second window over another series, for the same bars); `core.FLAT`
    (1e-12), which is about returns and only three times the rounding measured.
  - Limit: a price that stands still for so long that the averages leave the range of a double (1,000 bars at an RSI length of 2,
    9,700 at 14) can show a value again.
- **An intraday watcher on `hv` reads 5,000 bars**, and 500 before them for the bars missed, as on `rolling_sharpe`. The error of
  $\sqrt{N}$ against a whole year, on every bar of New York's sessions of 2021 to 2024 (median / 99 of 100 / largest):

  | Bars | Before: 1,000 bars | Now: 5,500 bars |
  |---|---|---|
  | 1h | 0.36 % / 1.01 % / 1.31 % | 0 |
  | 30m | 0.48 % / 2.23 % / 2.39 % | 0 |
  | 15m | 0.70 % / 4.16 % / 4.99 % | 0.21 % / 0.71 % / 0.80 % |
  | 5m | 3.39 % / 7.21 % / 11.5 % | 0.76 % / 2.36 % / 3.03 % |
  | 1m | 13.6 % / 31.7 % / 32.0 % | 1.29 % / 7.59 % / 11.0 % |

  ADR 0246 gave a smaller largest error for 5,000 bars (7.37 % on 1m). Counted on every bar it is 11.5 %, and the two learn
  pages now say so.

- **Every way a watcher reads one of the two takes that tail.** ADR 0246 covered a row, an expression and a state machine. Three were
  left, for the Rolling Sharpe too: a follow-up's exit expression, an indicator on its own longer intraday interval, and the
  **Expression** indicator, whose formula reads others. The rule now lives in one place (`watch.yearly`). The one exception is a
  Python strategy that names its own look-back (`SPEC["lookback"]`): it reads what its author asked for.
  - A state machine's own look-back stays as it was: it also says how many of the bars read only warm the averages up, and bars that
    were not checked yet are not to be among them.
  - Rejected: taking the longest tail for every indicator that asks the chart for a year of history. VWAP, the Opening range and
    others ask for it for reasons of their own, and their numbers would move.
- **Numbers move only in intraday watchers and in the exits of their follow-ups.** The chart, the Volatility and Risk tabs, the
  screener, the backtests and the Logic analyzer read their own, longer history and do not change; daily and longer bars do not
  change (Stochastic RSI's empty bars are empty everywhere). `LK_REVIEW.md` said that this fix moves the Volatility tab. It does not: that tab reads the whole history.

## Consequences
- `backend/tests/unit/test_yearly_tail.py` runs a check of the alerts' service on 1h bars and holds the value it reads, in each of
  these ways, to the value on the whole history.
- A stored watcher is not touched, but one on an intraday `hv` may fire on another bar than before, and so may one that reads
  `rolling_sharpe` in one of the three ways that were missed.
- What is left: 5,500 bars are not a year of 15m, 5m or 1m bars, nor of 30m bars with extended hours, and the 9,000 that the chart loads before the first bar it shows are not
  a year of 5m or 1m (its largest error there is 1.5 % and 8 %). Reading a whole year of 1m on every check is not worth
  that; both pages state the error.
- The first bars of a check have few bars before them, so a year measured there is off by more. A symbol new to a watcher, and the bars
  missed in a long break, are judged on them; the newest bars, which a running watcher reads, are not. A state machine that
  starts in a wrong state leaves it at the state's time limit.
