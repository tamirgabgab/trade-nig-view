# ADR 0048 — A strategy over the watchlist: the symbols, a portfolio on one capital and a screener (B5)

- Status: Accepted (2026-11-29)

## Context
B5 of `docs/PHASE4_PLAN.md`: run a strategy over a watchlist (a sortable table of each symbol's results), a portfolio
of the symbols' runs in equal weight and in risk parity with a risk level the user chooses (the user, 2026-11-28),
and a screener of which symbols' rules fire on the last bar, filtered by regime, volatility percentile and the
forecast's P(up), a click opening the chart with the strategy's markers; cache-first and rate-limit aware. The user's
answers before B5 (2026-11-29) are in the plan: a Watchlist section in the Strategy tab with its results as panel
tabs; the watchlist open in the app; cached bars with only the stale ones refreshed; one shared capital, each entry
taking its weight of the portfolio's equity at that moment; the risk level an annual target volatility; risk parity
by the HAR forecast; the benchmark buy-and-hold in equal weight; results not kept; the screener's entries and exits
on the last closed bar with the bars since the last entry; regime and volatility always, P(up) on request; each
symbol's run counted in its trials.

## Decision
- **Each instrument once:** an alias of a symbol already run or screened (its display name) is skipped.
- **Each symbol** runs as `/api/backtest` runs it (`api.backtest.run_on`, shared with C2's watchlist rows), on the
  strategy's decision interval, from the backtest's dates; the bars come through the normal `BarService` (the cache,
  a stale series refreshed through the providers' rate limiter and circuit breaker). A symbol that cannot run is a
  row with its reason. Each run is recorded among its rules' trials on that symbol (B4), with its Deflated Sharpe.
- **The portfolio** (`app/backtest/portfolio.py`, pure): the symbols' runs (sleeves, each from the same capital) are
  put on the union grid of their bar times. When a sleeve that was flat at the close before trades on a bar, the
  portfolio allocates :math:`A = \min(w E_{t^-}, \text{cash})` of its equity at the last close: no leverage. The
  allocation follows the sleeve's equity, :math:`A S_t / S_{e-1}`, through its trades (costs and reversals
  included), and returns to cash at the first close the sleeve is flat. Idle cash earns nothing, and nothing trades
  between entries. Equal weight: :math:`w = 1/N`. Risk parity: :math:`w = \tau/(N\sigma)`, where :math:`\sigma` is
  the sleeve's HAR forecast a year at the close before the entry and :math:`\tau` the target volatility. Full
  correlation is assumed, so the portfolio's volatility stays at most :math:`\tau` (conservative). An entry with no
  cash left or no forecast yet is skipped for its whole episode and counted. An entry is sized before the bar's
  exits return their cash (an exit's price may come later in the bar): cash freed on a bar funds the next bar's. The portfolio's trades are its
  allocations. The benchmark is buy-and-hold of the symbols, :math:`C/N` each from its first bar traded (cash
  before), at the same costs. Both weightings come in one answer.
- **The screener** (`/api/watchlist/screen`): on each symbol's last **closed** bar, a bar still forming is left out.
  An intraday bar closes at its end, or at its session's close if that comes first. A daily bar dated today in the
  exchange's time zone closes at the session's close (the Friday hours on a Friday, else `cash_hours`, else 16:00;
  a session spanning midnight, futures and forex, at the next session's start). A weekly or monthly bar that holds today is still forming (a shortcut: until the
  period ends). For each symbol it gives:
  - the strategy's four signals there;
  - the side of the last entry and how many bars ago it was;
  - the market regime (`regime`);
  - the volatility percentile (`hv_percentile`);
  - on request, the forecast's P(up) for the next bar (model C tuned on the closed bars; cached).
- **The frontend**: a Watchlist section under Evaluate (the open watchlist's name and size, the target volatility,
  Run on watchlist, Screen with or without P(up)). Its results open as three panel tabs:
  - **Symbols:** sortable by any column (the best annual return first; undefined values last), with the skipped
    symbols under them.
  - **Portfolio:** equal weight or risk parity, the equity against buy-and-hold, the metrics.
  - **Screener:** filters by regime, volatility percentile range, the least P(up) and signals only; a symbol's button
    sets the chart's symbol and interval and turns on the strategy's signals.
  - **Shared:** one hook (`usePosted`) posts the Evaluate and Watchlist runs once per query for the session; a
    Watchlist click drops its query's result first, so each click runs again (bars may have closed since).
    Intraday times show in the display time zone.

## Consequences
- One symbol at full weight reproduces its own run exactly (a test on random walks, `rtol=1e-12`), and hand vectors
  check sharing, skipping without cash, reversals keeping their allocation and sizing on the last close; mutations
  (sizing on the capital, leverage, releasing early, entering mid-episode) fail them. Each row and a one-symbol
  portfolio equal `/api/backtest`.
- A commission a fill or a unit scales with the allocation, as the sleeve's whole path does: exact only for a % of
  the value (the default). A sleeve's whole units leave cash in it that the portfolio scales too.
- Symbols that start later hold their share of buy-and-hold in cash until their first bar; symbols on other
  calendars (crypto, other exchanges) mark their last value on the grid's other times.
