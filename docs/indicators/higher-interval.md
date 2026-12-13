# An indicator from a longer interval: a daily EMA on an hourly chart

An indicator's settings have an **Interval** field (LP8, ADR 0160): *Chart's* (the default) or one of 1h, 4h, 1D, 1W
and 1M, drawn when it is longer than the chart's. The indicator is then computed on that interval's own bars and drawn on
the chart's bars as steps, and its legend says so: **EMA 20 (1D)**. The chart, the rule editor and the backtester,
the indicator alerts and the screener all read the same series, through one mapping.

## What it answers

*"Where is the daily trend while I trade the hourly chart? And when my hourly strategy reads `EMA 20 (1D)`, which
day's value does it see on each bar?"*

## Formula

The indicator runs on the longer bars $k = 0, 1, \dots$ as it would on any chart, giving $y_k$. Each chart bar $t$
then shows the value of the last longer bar that had **closed** by the end of bar $t$:

$$
v_t = y_{k(t)}, \qquad k(t) = \max\{\,k : k \text{ closed by the end of chart bar } t\,\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $y_k$ | the indicator's value on longer bar $k$ (its own bars, its own warm-up) | the indicator's units |
| $k(t)$ | the last longer bar closed by the end of chart bar $t$; none: no value | an index |
| $v_t$ | what chart bar $t$ shows, and what a rule or an alert reads there | the indicator's units |

"Closed by then" is the strategies' existing rule (`align_context`, since B0), so no backtest changed:

- **1D, 1W, 1M:** a day, week or month counts as closed from the **first chart bar of the next one**: a daily
  value appears on the next session's first bar, a weekly one on the next ISO week's, a monthly one on the next
  month's. It changes once a period, on that bar.
- **1h, 4h:** a longer bar counts as closed once its nominal end, its open plus 1h or 4h, is at or before the chart
  bar's end. With $s$ the longer bar's open, $L$ its length, $\tau_t$ and $\ell$ the chart bar's open and length:

$$
k(t) = \max\{\,k : s_k + L \le \tau_t + \ell\,\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $s_k$ | longer bar $k$'s open | UTC seconds |
| $L$ | the longer interval's length | 3600 or 14 400 s |
| $\tau_t$, $\ell$ | chart bar $t$'s open and the chart interval's length | UTC seconds, seconds |

A longer bar that has not closed by the server's clock is left out (the live 4h block, today's daily bar), so the
newest chart bar keeps the last closed one. In a replay nothing more is needed: no chart bar reads a longer bar that
closed after it.

## Defaults

| Setting | Default | Why |
|---|---|---|
| Interval | Chart's | an indicator reads the chart's bars unless asked |
| Intervals offered | 1h, 4h, 1D, 1W, 1M; drawn only when longer than the chart's | a shorter one has no honest value on a longer bar |
| Drawn as | steps (every line output); a histogram stays a histogram | the value holds for the whole longer bar |
| Markers | once, on the first chart bar that receives the longer bar | not repeated every hour of the day |
| A strategy's context | every one of the five longer than its decision interval | a superset of each profile's earlier list |

Not every indicator can take another interval; a blocked one has no Interval field: `vwap`, `order_flow` and
`opening_range` (anchored to a session), `avwap` (anchored to a time), `news` and `auction_volume` (data attached
to a bar), `calendar` and `espp_price` (they read days already), `pivots` (drawn to the left of its bar) and
`prev_hlc` (it reads the period before already). `GET /api/indicators` lists the flag, so the panel needs no list
of its own. The compute endpoint, an alert and my defaults refuse one on another interval with the reason, and a
template lists it as a problem (a stored strategy still loads as it did).

## Worked example

A 3-day SMA of the close, set to **1D**, on an hourly chart of a New York stock. The daily closes Monday to Friday,
7 to 11 December 2026, are 100, 102, 104, 106 and 108, so the daily SMA is empty on Monday and Tuesday (warm-up),
then 102 on Wednesday, 104 on Thursday and 106 on Friday.

| Hourly bars of | Monday 7 | Tuesday 8 | Wednesday 9 | Thursday 10 | Friday 11 | Monday 14 |
|---|---|---|---|---|---|---|
| The day they read | none | Monday | Tuesday | Wednesday | Thursday | Friday |
| SMA 3 (1D) shown | none | none | none | 102 | 104 | 106 |

All of Thursday's hours show 102, Wednesday's value, though Thursday's own close will make it 104: that number does
not exist until Thursday closes. Friday's 106 waits through the weekend for Monday's first bar.

The same chart with an indicator on **4h**. New York's 4h bars open at 09:30 and 13:30; the second is cut short by
the 16:00 close, but its nominal end is 17:30.

| Thursday's hourly bar | 09:30 | 10:30 | 11:30 | 12:30 | 13:30 | 14:30 | 15:30 | Friday 09:30 |
|---|---|---|---|---|---|---|---|---|
| The 4h bar it shows | none | none | none | 09:30 | 09:30 | 09:30 | 09:30 | 13:30 |

The 12:30 bar ends at 13:30, when the 09:30 block ends, so it already shows that block. The 13:30 block reaches the
chart only on Friday's first bar (its nominal end, 17:30, is after Thursday's last hourly bar ends).

## How to read it

- **A step is a closed period.** The line is flat for a day (or a week, a month, a block) and moves on the first bar
  after it closes. The flat stretch is the honest part: it is all that was known.
- **It lags by design.** A daily EMA on an hourly chart is one session behind "the EMA of today so far". That is the
  value the backtester sees on the same bar, so a rule tested on it reads what the chart shows.
- **A chart at the indicator's interval** draws it as an ordinary indicator. **A longer chart** draws nothing, and
  the legend says "Needs a chart shorter than 1D"; the setting is kept for when the chart is shorter again.
- **In a rule or an alert**, `EMA 20 (1D)` is the same series: an alert on it fires after the daily bar closes, on
  the next session's first check.

## Limits

- **A shortened last block** ends at its nominal end, not the session's close: on a regular-hours chart New York's
  13:30 4h block (and the 15:30 hour) reaches the next session's first bar. With extended hours on, the
  post-market's first bars still show the block before until 17:30. Changing it would move existing backtests.
- **One session late on purpose.** A strategy that wants "today's daily bar so far" cannot have it here: that bar is
  not closed, and reading it would look ahead.
- **Warm-up counts longer bars:** an EMA 200 (1D) needs 200 days of history before its first value, whatever the
  chart's interval.
- **Cumulative indicators** (OBV and the like) depend on where their history starts; the alerts read the same whole
  history as the chart to match it.

Not investment advice.

## Where it comes from

- The rule is the backtester's since B0: `app.backtest.signals.align_context` and `take_aligned`, read through
  `IndicatorSource`; the intervals and the blocked indicators in `app.indicators.registry` (`longer`,
  `check_higher`, `IndicatorSpec.higher_interval`); the compute endpoint in `app/api/indicators.py`.
- ADR 0036 (the strategies' context intervals) and ADR 0160 (LP8); `docs/LP_PLAN.md`, "Answers (2026-12-13, before
  LP8)".
- The worked example's numbers are checked by `backend/tests/unit/test_lp_learn_examples.py`.
- Where it is on the screen: the guide's [Indicators](learn:guide-chart#indicators-and-market-structure); the
  lookahead behind it: [Lookahead and replay](learn:lookahead-and-replay).
