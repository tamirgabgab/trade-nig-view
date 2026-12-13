# ADR 0160 — An indicator from another interval: the chart, strategies and alerts on one mapping (LP8)

- Status: Accepted (2026-12-13)
- Round: LP8 (`docs/LP_PLAN.md`); the user's answers are in "Answers (2026-12-13, before LP8)", question 9.
  Builds on ADR 0036 (the strategies' context intervals, `align_context`), ADR 0037 (the backtester), ADR 0139
  (my defaults), ADR 0154 (alerts) and ADR 0156 (templates).

## Context
A daily EMA on an hourly chart is one of the most common chart setups, and the strategies have read an indicator
on a longer "context" interval since B0: `IndicatorSource` computes it on that interval's bars and
`align_context` gives each decision bar the last context bar closed by then (a day, week or month from the next
one's first bar; an intraday bar once its nominal end has passed). The chart and the alerts had no such option,
and an alert refused an indicator interval outright.

LP_PLAN's first wording mapped by `close_times` (a day's bar already on the day's last hour). That would have
given the chart and the alerts a value the backtester does not see on the same bar, and needed a second mapping
and a live "has it closed yet" check for the hour that closes with the day.

## Decision
- **One mapping, the existing one (answer 1).** The chart, the rule editor, the backtester and the alerts read the
  same series: `IndicatorSource` + `align_context` + `take_aligned`. A daily bar reaches the chart bars of the next
  session, a weekly one the next ISO week, a monthly one the next month; a 4h or 1h bar once its nominal end has
  passed the chart bar's end (a session's shortened last block: the next session). No existing number changes.
  Half days need nothing (answer 3): the daily branch goes by period keys, never by `_session_minutes`.
- **The intervals (answer 2).** `HIGHER_INTERVALS = 1h, 4h, 1D, 1W, 1M` (`app.models.bars`), each only when longer
  than the chart's (`registry.longer`, a month as 31 days; the enum is not ordered by length: 90m > 1h).
- **Which indicators (answer 4).** A flag of `IndicatorSpec`, `higher_interval` (default true), listed by
  `GET /api/indicators`, so the frontend needs no list. False for `vwap`, `order_flow` and `opening_range`
  (session-anchored), `avwap` (a time anchor), `news` and `auction_volume` (data attached to the bar), `calendar`,
  `espp_price` (reads days already), `pivots` (drawn to the left of its bar) and, found by the round's review,
  `prev_hlc` (it reads the period before already: on a longer interval it would show the period before that). The indicators that read other
  symbols stay open: `IndicatorSource` already loads their peers on the context interval. `check_higher` refuses
  the rest (422 `invalid_params`) in the compute endpoint, an alert and my defaults; a template lists it as a
  problem. A rules strategy keeps accepting what it accepted (a stored strategy must still load).
- **The compute endpoint.** `ComputeRequest.indicator_interval` (`interval` already names the chart's): the spec
  runs on that interval's whole history (cut at the chart's last bar and at `until`) through `IndicatorSource`, and
  the response sits on the chart's bars from `start`. A higher bar that has not closed by the server's clock
  (`close_times(...) <= now`) is left out, so the newest chart bar keeps the last closed one while the live 4h
  block runs; a replay's cut needs nothing more, as no chart bar reads a longer bar that closed after it. A marker
  output keeps its value on the first chart bar of its longer bar only (drawn once, not every hour of its day).
  `lookback` is 0 and `warmup` counts bars of the longer interval; `display_shift` is 0.
- **Strategies (answer 5).** Each profile's `context_intervals` is every one of `HIGHER_INTERVALS` longer than its
  decision intervals (Day 1h to 1M, Swing 4h to 1M, Position 1W and 1M, Long-term 1M): a superset of the earlier
  lists, so every saved strategy still validates and runs as before.
- **Alerts.** An indicator alert's indicator may carry an interval longer than the alert's (`check_higher`); its
  bars are read on that interval, closed by now, regular hours (only 1m to 30m have extended ones), its whole
  history as the chart reads it (a cumulative indicator, OBV, would differ on less). A symbol without bars of that
  interval is refused at creation, as one without the alert's own. The alert form
  passes the chart indicator's interval when the chart draws it on one.
- **The chart (answers 6 and 7).** `IndicatorInstance.interval` (unset: the chart's), an **Interval** field in the
  indicator's settings (absent for a blocked indicator), the legend "EMA 20 (1D)". Longer than the chart's: the
  request carries `indicator_interval` and every line output is drawn as steps (`style.line_type = 'step'`, which
  `ChartEngine` already maps to `LineType.WithSteps`; a memoised style object). Equal: drawn on the chart's bars.
  Shorter (the chart moved to a longer interval): nothing is drawn, no request is sent, and the legend says
  "Needs a chart shorter than 1D"; the setting is kept.
- **Saved.** `interval` on `LayoutIndicator` (layouts and the default chart), `TemplateItem` and
  `IndicatorDefaults` (my defaults), one of `HIGHER_INTERVALS`, and **left out of the JSON when null**
  (`exclude_if`): a document saved before LP8 reads byte for byte as before (LP6's, LP7's and DEF10's snapshots
  untouched). A template's duplicate check on Add compares the interval too.

## Consequences
- The snapshot `test_lp8_unchanged.py`, recorded on `b57e8804`: a layout, the default chart and my defaults, a
  template, an indicator's values, a Swing backtest with a daily context and the Position example with a weekly
  one, and an indicator alert read as before (computed floats to 1e-12, LP7's libm lesson).
- A daily value appears one bar later than "on the day's closing hour" would. It is the honest choice for the
  backtester (which bar closes a week is only known once the next exists) and now the chart shows the same.
- Known limit, kept from `align_context` (changing it would move existing backtests): an intraday longer bar ends
  at its nominal end, not its session's close. On regular hours that only puts a session's shortened last block on
  the next session; with extended hours on, the post-market's first bars still show the block before until the
  nominal end (a 13:30 block at 17:30).
- The research and assistant texts list the wider context intervals; no research run changes, as none enumerates
  them.
