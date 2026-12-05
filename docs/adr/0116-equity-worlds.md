# ADR 0116 — Equity worlds: hold against diversify, the concentration, and the proceeds into the Market plan (ES5)

- Status: Accepted (2026-12-05).

## Context
ES3 and ES4 run the ESPP and the RSU over one history. A single history says little about the risk of keeping a
large part of one's wealth in the employer's stock. ES5 asks the plans many times: every start of history and
simulated worlds of the stock, the index, the dollar and the CPI. In each it compares keeping every lot with selling
each one by its rule into the index, tracks how concentrated the wealth is over time, and hands the plans' money on
to the Market plan and to Withdraw. The user's answers are in `docs/ES_PLAN.md` (ES5).

## Decision
- **One evaluation over a realization** (`app.planner.equity_worlds`): a realization is one history of the bars of
  each stock, the index's bars, the CPI and the plans' shift in months. `evaluate` runs the lot engine (`espp_lots`,
  `rsu_lots`, `sale_bars`, `split`, `join`, `tax_lots`) at each anniversary $t_k$ of the plans' start on the bars up
  to it. It runs two ways:
  - **Hold** values every lot as sold on $t_k$.
  - **Diversify** puts each lot sold by its rule into the index and values it after 25% on its gain.
  Both add the ESPP's cash not yet spent and the other savings $S_0 I_t/I_a$. The concentration is the unsold
  shares over everything, gross of tax. There is no second tax engine.
- **The bars are not cut at the horizon.** An offering running at $t_Y$ needs the bars after it to exist and count
  its contributions. Every start and every world therefore needs the plans' years plus the longest lookback
  (`Terms.tail`). Every start also needs a bar on its last purchase day. Without this, the no-lookahead property
  failed.
- **Every start**: the plans move by whole months over the shared history, each start in its own real years (that
  year's salary and tax tables). The savings' anchor sits as far into the plan as today is.
- **Simulated worlds**: history until the splice, the last bar every price series has. After it come drawn months
  of every series together, interpolated over the weekdays (`paths.daily`).
  - **Block bootstrap** draws blocks of the shared months (the default).
  - **A model** draws correlated lognormals: the root of the covariance from `eigh`, with a typed yearly mean and
    volatility for the stocks if given.
  The stock's expected growth is moved to the index's, so a stock that won does not keep winning by construction. A
  typed volatility alone keeps that growth.
  World $i$ draws from `default_rng([seed, i, stream])` on streams of its own (10 and 11, apart from M3's), always
  `MAX_MONTHS` long. A longer horizon or more worlds therefore leave the earlier worlds unchanged.
- **Each world's CPI moves the tax tables** of the years after the known ones (`Salary.index`, ES1's `assumed_index`
  by default). It also deflates the real values to the anchor's day, so they are in today's shekels.
- **API**:
  - `/api/planner/equity-worlds` and a background job (M8) take the Equity plan request plus the settings: `mode`,
    `method`, `runs`, `seed`, `block_months`, `years`, `stock_mean_pct`, `stock_sd_pct` and `savings`.
  - They return each way's bands (P10 to P90) of wealth (nominal and real) and of concentration, the end values,
    the share of realizations where diversify won, and the model's yearly table.
- **Into the Market plan**:
  - `MarketRequest.equity` (the Equity plan request, or null) turns `proceeds` into deposits before `end`.
  - A lot's net lands on its sale day. A lot still held is sold on the last bar before `end`. An ESPP refund is a
    deposit, and so are the contributions of an offering still running at `end` (`put_aside`). All of them are
    taxed together a year at a time.
  - `with_equity` applies this in the Market run, in Withdraw's `handed_over` and in Retire's setup, so Withdraw
    starts from the plan with them. The response lists them (`equity_deposits`).
  - The amounts come from history.
- **Frontend**:
  - A **Worlds** tab under Equity, with its settings kept in `chartlab.equity` and its last result in
    `chartlab.equity-worlds` (marked stale once a field changes).
  - A Real / Nominal switch.
  - A checkbox on the Market tab's deposits, "Add the Equity tab's sales as deposits". The Market and Withdraw
    requests add the plans as the Equity tab has them.

## Consequences
- The result is a spread, not one number, and no world reads beyond its own bars (properties: no lookahead, more
  savings means more wealth and less concentration, the golden scalar model at `rtol=1e-9`).
- Choices made here, not asked:
  - The savings follow the index.
  - The index leg is taxed at 25% on its gain in the index's currency at $t$'s rate.
  - The concentration ignores tax.
  - A drawn month's levels grow evenly between month dates.
  - Dividends are not modelled.
- Every rule stays `verified=False` (ES7).
