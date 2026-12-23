# ADR 0158 — Pair symbols (a ratio or a spread of two market symbols), the indexed scale and Baseline (LP7)

- Status: Accepted (2026-12-12); amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md) (a pair's name)
- Round: LP7 (`docs/LP_PLAN.md`); the user's answers are in "Answers (2026-12-12, before LP7)", question 8 among
  them. Builds on ADR 0031 to 0034 (synthetic symbols), ADR 0129 (one dollar rate), ADR 0105 and 0120 (numbers on
  screen) and ADR 0015 (the chart engine).

## Context
A ratio or a spread of two symbols (AAPL/SPY, XLK/XLU) is the usual way to see one against another, and Phase K's
synthetic symbols already make any invented series a symbol for the chart, the indicators, Compare and the
backtester. Two things make a pair unlike Phase K's kinds: it is built from live market data (two legs, adjusted or
not as the chart asks, on any interval they have), and a spread can be zero or negative.

## Decision
- **The formulas (question 8).** `A / B` (`ratio`) and `A − B` (`spread`) only. No `A − k·B`: a hedge ratio fitted
  on the whole history (QB1's β) knows the future.
- **The bars** (`app.data.pairs`, pure): an inner join on time (a bar missing in one leg is missing in the pair,
  never filled); `O = f(O_A, O_B)`, `C = f(C_A, C_B)`, `H = max(O, C)`, `L = min(O, C)` (no true range inside the
  bar: the legs' highs need not come at the same moment), `adj_close = f(adj_A, adj_B)`, no volume, leg A's sessions.
  A pair opens as a line (the search and the dialog switch a candle-like chart to Line), and the legend says
  **Pair: drawn as a line**; candles can still be picked.
- **Built from the legs' bars, not adjusted afterwards.** `dividend_adjust` scales O/H/L by `adj_close / close`:
  exact for a ratio, wrong for a spread (and a division by zero when it is 0). So `BarService.get_bars` builds a
  pair from its legs' `get_bars` with the request's `adjusted` and `until` (the replay cursor cuts both legs before
  anything else); daily and longer from the daily pair, resampled; intraday from the legs at the interval asked.
  `history()` (the quotes, the watchlist) joins the legs' cached series, with `adj_close` the pair of their adjusted
  closes. Nothing of a pair is cached: it is built on every call, so a leg's refresh shows at once.
- **Currencies (question 4, the user's choice against the proposal).** Legs in the same currency stay in it; a
  shekel leg against a dollar leg is put in dollars **for both formulas**, divided by the app's one dollar rate
  (Settings › Market data, DEF5) published **before** the bar's day (`Rate.before`: the Bank of Israel publishes in
  the afternoon and Yahoo's close comes after both exchanges close, so the day's own rate would be lookahead on an
  intraday bar). A bar with no earlier rate is left out. Other currency pairs are refused.
- **A spread at or below zero** (raised by the code, answered by the user): `get_bars(positive=True)` (the default)
  refuses a pair with a bar at or below zero in the window asked (`PairNotPositiveError`, 422,
  `pair_not_positive`), so every feature that takes a log or a return (the backtester, volatility, risk, the Trade
  plan, the odds and the rest) says so instead of drawing NaN. The chart's `/api/bars`, `/api/indicators/compute`
  (a log there is NaN, without a warning) and the alerts pass `positive=False`. The frontend turns the log, % and
  indexed scales off on such a spread, with the reason as the tooltip (the bottom bar, the chart menu and the
  palette), refuses Compare there with a toast, and computes a drawing alert on the linear scale drawn whatever
  the stored mode.
- **The symbol.** `SYN:` plus `A_B` (ratio) or `A-B` (spread), derived, never chosen: `/` cannot be in a URL path
  segment (`/api/drawings/{symbol}`); the display is `A/B` or `A-B` as typed in the search. A symbol stays within the
  20 characters every API field allows (longer legs are refused, with the reason). The stored definition holds what
  the API sets when it is saved: the legs as the universe names them, the currency, the leg put in dollars, the
  digits (4 for a ratio; the finer of the legs' for a spread: the price shows its tick, ADR 0105's exception) and
  leg A's clock (time zone, hours), which the alerts and the backtester read. `SymbolInfo.legs` (null for every other
  symbol) marks a pair.
- **Where a pair is made (question 3):** `POST /api/synthetic/pairs` opens the saved pair or saves it (a retyped
  pair is never a 409; a name held by another kind is). The symbol search parses `A/B` and `A-B` (an exact ticker
  wins first: `BRK-B`, `BTC-USD`) and lists **(a new pair)** at the top until it is saved; the synthetic dialog has
  the kind **Pair of two symbols (ratio or spread)**; a saved pair is read only, with Delete (Phase K's cascade).
- **Where it works (question 7):** as any synthetic symbol, with minute intervals (its legs'; no seconds, no
  extended hours). The Planner and the paper accounts refuse a pair.
- **Indexed to 100** is a fourth scale mode, `indexed` (`PriceScaleMode.IndexedTo100` of Lightweight Charts 5.3,
  checked in the installed typings): the first visible bar is 100 (question 5). The bottom bar's **100**, the chart
  menu, the palette and Settings › Chart's default chart; Compare keeps it (it switches a normal scale to %).
- **Baseline** is a chart type, `baseline` (`BaselineSeries`): the line source in the up colour above and the down
  colour below a level, the first visible bar's value (question 6), set by `ChartEngine` on every range change and
  every redraw, only when it changes. No new setting.
- **Unchanged.** `chart_type` and `scale_mode` gain a value each; a layout or a default chart saved before reads as
  before (`tests/api/test_lp7_unchanged.py`, recorded on `65abb523`, and the frontend's reading of that layout). No
  existing number changes: market and synthetic bars, layouts and the default chart are byte-identical, the new
  `legs: null` aside.

## Consequences
- A pair is as fresh as its legs and costs two bar requests per call; nothing new on the chart's render path per bar.
- A pair of two exchanges' intraday bars may share few bars (TASE and NYSE hours overlap little): honest, not filled.
- The rate's source can move a pair of a shekel and a dollar leg (Settings › Market data), as it moves every other
  shekel figure.
