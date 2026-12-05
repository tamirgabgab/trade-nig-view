# ADR 0111 — The Equity compare sweep: many purchase days, holdings and rates at once (ES3c)

- Status: Accepted (2026-12-05).

## Context
ES3a compares a regular buyer, an ESPP buyer and an RSU holder from one day (ADR 0109). One day can be lucky; ES3c
asks the same question over many: every purchase day of the last years, every holding from 1 to 48 months, a range
of marginal rates or vesting periods, and summarises the cases. ES3b (many tickers) was dropped by the user and its
purchase-day engine moved here (`docs/ES_PLAN.md`). The answers of 2026-12-05 ("before ES3c") settled the scope:
one session, the results under the chart in the backtest's row, the count of cases with a line on how many do not
overlap, always the daily bars, a default of $t_0$ over 5 years every 5 trading days held 24 months on the ESPP's
net lead, $H$ from 1 to 48 months, the settings saved in the layout, and a Run button for a background job with
progress and Cancel whose result is marked stale when a field changes.

## Decision
- **One engine on arrays** (`backend/app/planner/equity_sweep.py`): `espp_price` runs once on the symbol's daily
  bars (its $S$, $P$ and $A$); every case reads them by index, with `equity_compare`'s own `espp_net`, `rsu_net`
  and `annual` (their type hints widened to arrays), so a case equals the comparison read at its sale bar (a
  scoreboard test against a loop over `equity_compare`, `rtol=1e-9`, for every metric). Up to two axes of
  `t0`, `holding`, `sale`, `marginal`, `vesting`; dates step by trading days, calendar days or months (the first bar
  at or after); a sale is the first bar at or after $t_0 + H$ months or the one sale day. A case without a sale bar,
  without $E_0$, or (an RSU metric) not vested by the sale or without $A$ is `NaN`, counted as skipped. At most
  20,000 cases.
- **Eleven metrics**, all net: the ESPP's lead in %, the RSU's lead in money on the same amount (10,000 when per
  share), each person's net %, annual net % and net money, and the winner (1 the ESPP, 0 the regular buyer).
- **Statistics**: count, skipped, median, mean, P10, P90, best, worst, the share above 0, 40 histogram bins (the
  winner: its two counts), and with $t_0$ swept and $H$ fixed, $\lfloor \text{span} / H \rfloor + 1$ purchases
  whose holding periods do not overlap, shown as "about K of them", since 500 purchases a week apart are not 500
  independent results.
- **API**: `POST /api/planner/equity-sweep` and, through the Planner's jobs (M8, ADR 0102),
  `/api/planner/equity-sweep/job` with its result under `/planner/equity-sweep/jobs/{id}`. Both share
  `EquityTermsRequest` with `/api/planner/equity-compare`. A date axis left open is the 60 months before the last
  bar to it.
- **The layout**: `EquityCompareSettings` gains `sweep` (`EquitySweepSettings`: `x`, `y`, `holding_months`, `sale`,
  `metric`, `symbol`) and `sale_time`, the case shown on the chart.
- **The frontend**: the panel's **Compare** and **Sweep** tabs; the sweep's store (`equitySweepStore`) runs the job
  with the top bar's chip; the results share the backtest's row under the chart, each one opening closes the
  other. The histogram is SVG, a bar a button that lists its cases; one parameter draws a line, two a canvas
  heatmap (one pixel a case, scaled up), diverging blue above 0 and orange below (the validated series pair), the
  winner in the buyers' own colours; the arrow keys and Enter work on both. A case sets the Compare tab's purchase
  day, `sale_time` (a **Sale** line, the card read there while nothing is hovered), the swept rate or vesting, and
  moves the chart to the sweep's symbol and daily bars at the sale.
- **Stale results**: the request body is the key. The body leaves a term a swept parameter replaces at a constant
  (no `time` with $t_0$ swept, no `sale` with the holding or the sale swept, the default marginal rate, no vesting),
  so showing a case does not mark its own results stale, and a field the sweep reads does.

## Consequences
- A sweep is a few hundred milliseconds to seconds on 30 years of daily bars; the job keeps the panel responsive.
- The sweep reads one stock's past: a stock that rose for years makes every purchase look good (the guide says so).
- Every rule stays `verified=False` until ES7, as in ES3a.
