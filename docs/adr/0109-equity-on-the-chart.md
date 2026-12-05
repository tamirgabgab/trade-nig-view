# ADR 0109 — Employee equity on the chart: `espp_price` and the Equity compare panel (ES3a)

- Status: Accepted (2026-12-05).

## Context
ES3a puts "what if I had an ESPP, or RSUs, on this stock" on any chart (`docs/ES_PLAN.md`, "Employee equity on the
chart"). It needs an indicator whose history is a number of calendar months, not bars; an RSU reference value read
from daily bars on every interval; and a panel whose state is kept with the chart. The answers of 2026-12-05 (in
`ES_PLAN.md`) settled the history, the panel's state, "From my salary" and the panel's own fields.

## Decision
- **`espp_price`** (`backend/app/indicators/espp_price.py`): $P_t = (1-d)\min(S_{t-L}, S_t)$, $t-L$ the last bar at
  or before $L$ calendar months back (numpy `datetime64[M]`, the day clamped to the month's end, the time of day
  kept), on every interval. Outputs `price` (dashed, the band to `source` tinted), `effective` (legend only, as a
  %), `source` (not drawn: the band's edge) and `rsu` (dotted, with `rsu_line`).
- **The history is the chart's whole history** (`lookback=WHOLE_HISTORY`): an interval with fewer than $L$ months of
  bars shows `NaN` until it has them; the comparison refuses such a day (422, "try a longer interval").
- **The daily channel:** `IndicatorSpec.with_daily(daily) -> ComputeFn` and `IndicatorSpec.run(frame, params,
  daily)`. The indicators endpoint, on an interval other than 1D, loads the symbol's daily bars and passes them;
  without them (tests, the backtester, the alerts) the indicator groups the frame's own bars by session day, the
  same on daily and whole-session intraday bars but bar by bar on weekly ones (stated in its docstring). The RSU
  line is the mean of the 30 days strictly before the bar's day. `IndicatorSpec.needs_daily(params)` says whether
  the parameters read them (`espp_price`: only with `rsu_line`), so the default line loads no daily bars.
- **Generic output styles**, so the frontend needs no indicator-specific code: `line_style` (`dashed`, `dotted`),
  `display` (`none`: not drawn, kept for a fill; `legend`: in the legend only) and `format: 'fraction'` (the legend,
  the Data window and a pane's axis show 0.15 as 15.00%).
- **`equity_compare`** (`backend/app/planner/equity_compare.py`) is one pure function: the regular, the ESPP and the
  RSU buyer from bar $t_0$, gross and net under section 102 (every rule `verified=False` until ES7), per share or the
  same amount, the annual % from 30 days held, and the break-evens. `POST /api/planner/equity-compare` runs
  `espp_price` on the chart's real bars (its ADJ and extended hours, never Heikin Ashi) for $E_0$ and $A$ and
  returns every bar from $t_0$ on, with the bar and the source value that set $E_0$ (`min_time`, `min_price`). The
  request has no replay cut in the frontend: each bar's values read only the bars up to it, so a replay simply
  shows fewer of them (the card reads the chart's last shown bar).
- **The panel's state** is one object, `LayoutChart.equity_compare` (`EquityCompareSettings`, optional, no layout
  schema change), kept in `chartStore` (`equityCompare`) and saved with the layout. Its fields are its own (the
  indicator's are not read); "Add to chart" adds `espp_price` with them. "From my salary" writes the marginal rate
  of this year's salary (ES2's store, `POST /api/planner/income-tax`) into the field, still editable.
- **On the chart:** one series primitive (`chart/equityLayer.ts`) on the main series draws the Buy, Vest and
  Capital track lines, the lookback shaded with its min bar ringed, and the cost and break-even levels; a second one
  on the gain pane's first line repeats the dates. The gain pane is ordinary `IndicatorLine`s of group `equity`
  with its own legend. "Pick on chart" takes the next click on a bar (`uiStore.equityPick`; Esc cancels; drawing
  waits meanwhile).

## Consequences
- ES3b (many tickers) and ES3/ES4 reuse `equity_compare` and the endpoint; the daily channel is open to any
  indicator that needs daily values on an intraday chart.
- An intraday chart's indicator request also reads the daily bars (once, from the cache).
- The guide's analysis chapter has an Equity compare section and a screenshot; `controls.json` lists its controls.
