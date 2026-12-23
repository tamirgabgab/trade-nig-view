# ADR 0191 — The real portfolio's value and returns

- Status: Accepted (2026-12-19)
- Round: XY13 (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-19, before XY13)". No number of a
  computation moved: the ledger's holdings and cost, the Planner, the paper accounts and the journal are as they
  were. `app.db` goes to schema version 7 (AB3, ADR 0176).

## Context
XY12 gave the ledger: units and cost. XY13 answers what it is worth each day and what it made. The user added a
request before the round: a study fund, an investment provident fund or a model portfolio may be described by a
basket of securities, so its value moves every day with their prices between the balances the fund reports.

## What was checked first
- **The bars.** `close` is split-adjusted (`Ticker.history(auto_adjust=False)`); `adj_close` adds the dividends.
  The ledger's units before a split it records are real units, so a holding is worth its units times the close
  times the account's later split ratios.
- **The money-weighted return.** `planner/xirr.py` (a year is 365.25 days, bisection, `None` with no root).
- **The dollar's part.** The paper accounts split a profit with `agent.accounts.parts`: the trading at the end rate
  and `E_0 (X_t - X_0)` for the dollar's move.
- **The fees.** The Planner takes a yearly management fee `μ` as `1 - (1 - μ)^(1/12)` a month and a deposit fee off
  each deposit; the funds' averages are 0.55% (study) and 0.64% (provident), 2024.
- **The benchmark.** `^SP500TR` (with dividends) and `^TA125.TA` (price only) are in the universe.
- **The page charts.** `EquityChart` is an SVG page chart (UT_PLAN), not `ChartEngine`; the user's option said
  `ChartEngine` and was corrected in the plan.

## Decisions
- **The engine** (`app/ledger/performance.py`, pure). Every calendar day from the first transaction to today has a
  value per account kept in two parts (shekels and dollars) and the day's external flows. `book.replay` gives the
  ledger at the end of each day (`run` is its last day), so there is one replay.
  - An account of securities and cash (a trade, or no balance and no basket): each holding's units at the close in
    the holding's currency (a dollar close at the day's rate for a holding recorded in shekels, and back), times
    the account's later split ratios for bars (a typed price is as it was), carried when the last close is older
    (flagged after 7 days), at its cost before its first bar (flagged); plus its cash per currency, so dollars held
    move with the dollar. Cash below 0 (trades with no deposit typed, as a broker's file of trades alone) is money
    put in from outside: the shortfall is a flow, flagged. A balance there is a check (answer 13).
  - An account of balances (a fund or a Model portfolio with no trade): each day the deposits and withdrawals at its
    start (as the time-weighted return takes them; since RM11 the withdrawals at its end, ADR 0247), the basket's return on that, the fees, taxes and dividends, and
    a balance last (the end of its day, whatever its id): it re-anchors the value, its gap measured in its own
    currency. Without a basket the value steps.
  - Flows: a deposit, a withdrawal, an opening lot at its cost, and the first balance of an account that held
    nothing. Buys, sells, dividends, fees, taxes and conversions are inside.
- **The basket** (answers 1 to 7, 14). Weights in percent and a cash share that add up to 100, fixed and
  rebalanced daily: a day's return is the weighted mean of the members' returns from their dividend-adjusted close
  (a fund reinvests), 0 on a day a member's exchange is closed or before its first bar (flagged). A foreign member's
  return includes `(1 - h)` of the currency's move, `h` the hedged share (0 by default). The yearly fee is taken by
  calendar day as `(1 - μ)^(1/365.25)` (the Planner's monthly rule by day), the deposit fee off each deposit (the
  flow stays the gross deposit). A Model portfolio is never in the real total.
- **Time-weighted return**, each day's flows at its start: `r_t = V_t / (V_{t-1} + F_t) - 1` (0 when nothing is
  invested), chained. (Since RM11, ADR 0247: money in at the start, money out at the end of the day.) **Money-weighted**: `xirr` of the value before the period, the flows and the value at its end.
  Periods: since the start, the year to date and the last year, each from the later of its own start and the
  portfolio's; cumulative, and yearly for a span of more than a year (answer 10).
- **The split** (in shekels only, as the paper accounts): each day the shekel part's profit and the dollar part's
  `(U_t - U_{t-1} - F^U_t) X_t` are the prices, `U_{t-1} (X_t - X_{t-1})` the dollar; they add up to the profit.
- **The benchmark**: its dividend-adjusted close in the view's currency; `^SP500TR` by default (answer 8).
- **Storage**: `ledger_baskets` (one a fund, in percent) and `ledger_prices` (a symbol and a day), migration 6 to 7,
  `app-v7.db`. Deleting an account deletes its basket.
- **The API** (`app/api/ledger_performance.py`): `GET /api/ledger/performance` (an account or every real one, the
  currency, the benchmark), `GET/PUT/DELETE /api/ledger/baskets/{account}` (a 422 off a fund, off 100% or for a
  symbol with no bars), `GET/PUT/DELETE /api/ledger/prices/{symbol}`. No Claude tool reads them (CLAUDE.md §10).
- **The screen**: Holdings and Performance tabs; Value (against the money put in, `EquityChart` with its drawdown
  strip off: a fall from a withdrawal is not a loss) or Growth against the benchmark; Returns by period; Balances;
  Set basket and Prices dialogs. The account kinds gain "Investment provident fund" and "Model portfolio".

## Consequences
- A split Yahoo knows and the ledger does not makes the days before it wrong; the tab says so and points at Check
  splits (reading Yahoo on every Performance request would make it slow and offline-dependent).
- A basket is an estimate: the gap at each balance shows how well it tracks the fund.
- The tax of realised gains and the income by year are XY15's; allocation and rebalancing XY14's.
