# ADR 0154 — Ranking across stocks for the paper agent: rank-IC, the composite and a board shown only (QB8)

- Status: Accepted (2026-12-12). Round QB8 of `docs/QB_PLAN.md`; the user's answers are in "Answers (2026-12-12,
  before QB8)". Builds on the s-score (QB1, ADR 0142), Ledoit-Wolf (QB2a, ADR 0143), the family tests' FDR (QB3, ADR
  0147), the research universe (QB4, ADR 0148), the relationships lab's run (QB5, ADR 0149), the momentum and 52-week
  high (QB6, ADR 0152), DT11's odds (ADR 0132), DT4's size and DT5's check (ADR 0126). QB7 (SEC EDGAR) is deferred:
  nothing from it is read.

## Context
The paper agent picks its stocks by hand-chosen lists. QB8 asks which simple features have actually ranked the stocks'
next returns, tested honestly across the research universe (point in time, after costs, after counting the tests),
and a board of today's candidates ranked by calibrated expected R, without letting anything change a ticket or an
account. The run is heavy (16 tests over about 2,700 days by several hundred stocks, then DT11 per candidate) and a
screen must answer within 200 ms.

## Decision
- **The core** (`app.analysis.ranking`, numpy only): forward log returns with a one-bar lag
  ($\ln C_{t+1+h}/C_{t+1}$: a signal never trades at the close that made it), average ranks, the daily Spearman IC on
  days with at least `ic_min_stocks`, Newey-West with $L = \max(h-1, \lfloor 4(T/100)^{2/9}\rfloor)$ and a two-sided
  normal p, quantile means gross and net of a round trip, the top group's overlapping tranches as the trial's daily
  series and its annual Sharpe (NaN with no spread: no trial), the signed equal-weight z-score composite (a missing
  feature counts 0), the greedy correlation limit (a NaN correlation counts as above it) and the regime trend. A DUT:
  hand vectors, a golden scalar model (`tests/golden/ranking_models.py`, rtol 1e-9, atol 1e-12), hypothesis properties
  with `check_no_lookahead` on every series (the composite, the trend, the top groups, the tranches, the forward
  returns, the run's four features), a planted-IC simulation (found, p < 1e-10) and a noise simulation (the share of
  families with any BH discovery stays within q plus 3 standard errors).
- **The features** (the user's answer): the s-score against SPY and the sector ETF (Settings › Quant's window and
  half-life band), the 12-1 momentum and the 52-week high's nearness (QB6's defaults), and the 60-day beta against
  SPY (`beta_vs`), each computed along the stock's own adjusted bars (`stock_features`). Four features at the
  horizons 1, 5, 10 and 21 days: 16 hypotheses.
- **Point in time.** The panel's days are SPY's closed sessions from 283 sessions before research_from's January 1;
  the stocks are every S&P 500 member with a stay in the span plus the trading universe's US stocks. A member counts
  in a day's test only on its stays' days; a trading-only stock counts every day (survivorship, stated on screen);
  past members whose bars are not their own (QB4) are left out and counted.
- **The gate.** BH (or BY) at the family's q over the 16 IC p-values is the only gate; net quantiles are shown, not
  tested. A feature is used when it passes at the board's horizon, signed by its IC there. Each (feature, horizon)'s
  tranche Sharpe is a trial (`qb8:<feature>`, "research universe", `h<h>`).
- **The board.** The composite ranks the members that day and the trading stocks; the top `ranking_pool` trading
  stocks get DT11's odds in the worker (`app.agent.ranking_board`): a long plan at the last close, stop and target
  $k\sigma\sqrt h$ away (1 and 1.5: the user first chose ±1, then 1.5 for the target because DT5's least reward to
  risk is 1.5). DT11's six sources are read as `/api/odds` reads them; the four regime trends (TLT/IEF, HYG/LQD,
  UUP, RSP/SPY over `regime_days`) are appended for this stack only, each kept only when it beats the constant out of
  sample after the FDR over the stack's sources (else weight 0, said why), then the walk reruns without the rest.
  `/api/odds` and DT11's numbers do not change. E[R] counts the plays that hit neither side and the cost in R; its
  range reads p at the 95% Wilson interval of p's reliability bin. Sorted by E[R], the Ledoit-Wolf correlation over
  `cov_window` (fewer than DT16's 20 common days: not measured) limits the board to `ranking_candidates` under
  `ranking_max_rho`.
- **DT4 and DT5 at night.** Each board row is sized as a model's ticket (no Kelly, no ladder, cap 1) on Settings › Day
  trading's account and today's entries of its trading day, each row against those entries only (the correlation
  limit already spaces the board); DT5's closed/window/no_price/price_age reasons are dropped and the board says to
  recheck with a fresh price inside the entry window. Shown only: no ticket, account or store of the agent changes.
- **The run** (`app.api.ranking_run.Ranking`), as QB5's: a Planner job (`kind = "ranking"`) that reads the panel one
  symbol at a time in its thread (only each one's closes on the panel's days kept; a memory check against Settings ›
  Storage at 96 bytes a cell), then in one spawned worker the features in chunks of 100 stocks, each feature's tests,
  and each candidate's odds, with Cancel between stages. The summary is stored in `app.db` (`ranking/latest`) with
  `computed_at`, the panel's hash and the settings' key (Quant's ranking fields, probabilities, sizing, check); each
  night's board is kept (`ranking/board-<as_of>`) and the forward record reads its candidates' realised return net
  of costs once the horizon closes, beside the trading stocks' mean. A thread starts it after a close once most
  trading stocks have the session, or when the key moves. `GET /api/ranking` reads only the stored summary.
- **Settings › Quant** gains the horizons, the board's horizon, `ic_min_stocks`, quantiles, cost a side, pool,
  board size, most correlation, regime days and the plan's stop and target (validated: the board's horizon among
  the horizons, no repeat, pool at least the board).

## Consequences
- On the E2E data (four stocks) nothing is tested and the board is empty; the board's path is tested by forcing the
  q-values to 0 in an API test. The timing test bounds one feature's tests on 2,520 days by 500 stocks at 30 s.
- The trading universe's selection and the left-out past members flatter the past; the screen says both.
- The cost is a flat cost a side, not each stock's spread; the tranche cost turns the whole tranche over daily.
- `relations_run`'s `wait_for` and `closed_days`, and `trade_size`'s `verdict_out`, became public to be shared.
