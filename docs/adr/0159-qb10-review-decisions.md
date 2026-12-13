# ADR 0159 — QB10: the review's decisions that change a number

- Status: Accepted (2026-12-13)
- Round: QB10 (`docs/QB_PLAN.md`); the user's answers are in "Answers (2026-12-13, before QB10)". Carries out the
  list ADR 0157 (QB9) left for QB10, item by item in `docs/QB_REVIEW.md` ("QB10's outcome"). Corrects ADR 0142 for
  QB-D13 and QB-D14. Builds on ADR 0152 (the benchmark indicators), 0155 (Ranking), 0153 (Relations), 0146 and 0148
  (the portfolio and ETF labs).

## Context
QB9's review found 27 places where the code and the method disagree in a way that changes a number on screen. The
user decided each one before QB10: fix or keep (four, asked after a context summary, decided in QB10c).

## Decision
- **Ranking (QB-D1, D2, D5, D25).** Each stock's round trip is the median of its measured spread profile over its
  days (B3), the flat **Cost a side** only for a stock without one; the tests, the quantiles and the candidates pay it,
  and it is in the run's results key (the trials are keyed by the settings only: the spreads are data, as the bars). The quantile spread shows **gross** and **net**, its sign the feature's (1 for the
  composite). A board stores the average round trip of its candidates, and the forward record pays each board's own
  cost (an older board: today's flat cost). The panel's frames end at its last finished day, so a candidate is
  never priced on a forming daily bar.
- **Relations (QB-D6, D7, D8, D9).** The residual matrix fits on Settings › Quant's regression window (in the run's
  key, so the stale flag sees it). The 95% rule counts bars present, not finite returns, over the window and, for
  residuals, the regression's days before it (a stock listed inside them is short of residuals). The index's
  research members are read again after each close (keyed by the last NYSE close; a series fetched before that close
  is not fresh), not once per run; a past member once, its bars before it left being final. A research-only stock's
  factor card
  resolves through the research universe.
- **Skills (QB-D4).** `/chartlab-odds` and `/chartlab-why` send Settings › Quant as the Odds tab does.
- **Residuals and strategies (QB-D12, D15, D16, D24).** The cumulative residual is `exp(Σε) − 1` with a missing day a
  gap the sum carries on after. The residual family's short side mirrors the long's levels at every grid point.
  The axes say so ("Entry: s-score under (short: over minus it)"). A Strategy-tab short on the s-score pays 1% a year to borrow until a cost is typed (as the leaderboard). A NaN
  Sharpe beats nothing and fails nothing: "Not enough data".
- **The labs (QB-D18, D19, D21).** Both labs pay Settings › Backtests' commission plus slippage on each trade and a
  fixed 1% a year on the short legs (`LAB_BORROW`, in the trial keys). A book whose value reaches zero is ruined:
  −100% that day, flat after, marked **Ruined**. The screen's deflated Sharpe reads the variance of a matching Every
  setting run's Sharpe ratios over the screen's own span (the last 756 days, `screen_sharpe` per grid row; a
  setting flat there, as a ruined one, has none and is left out), and shows a note instead of a number until there
  is one. The labs' trial keys carry the cost and the borrow: a grid run after QB10 or after a change of Settings ›
  Backtests is a new set of trials, as its numbers are. `held_returns` has its own golden loop; the walk's is
  unchanged.
- **Common bars (QB-D11).** `IndicatorSpec.run(..., interval=)`: given a daily or longer interval, an indicator that
  reads peers runs on the periods every symbol has (`registry.on_common_bars`: the date, the ISO week, the month),
  each peer's bar retimed onto the chart's, then put back with NaN on the chart's other bars, never carried. A crypto
  against SPY reads SPY's trading days, its return from one to the next; TA35 against SPY the days both trade, each
  at its own close (about six hours apart, the user's choice); a Monday-holiday week is the same week. Without the
  interval, and on intraday bars, nothing changes: the indicators' compute and their golden models are as they were.
  The stage has its own golden model (`tests/golden/common_bars_models.py`, the calendar from `datetime`), hand
  vectors and a peer-aware no-lookahead property (both symbols cut at the same day). The chart, the lab, DT11's
  source and the backtester pass the interval; the chart computes these indicators on the whole history, as their
  window counts common bars (more than `lookback` chart bars). `beta.align`, Ranking's board and the Residuals tab
  are unchanged (US symbols on one calendar). The registry versions stay 1: a value changes only where the calendars
  differ, where it was missing before.
- **DT11's residual source (QB-D13).** Always on daily bars: an intraday plan's bar reads the s-score of the last day
  closed before its session, a weekly or monthly bar the last day of its period, so Settings › Quant's window and
  band are days on every plan.
- **Kept as they are:** QB-D3 (past members' share over every member since 2016), QB-D10 (members being retried
  counted as missing), QB-D14 (`auto` stays the sector SPDR, an industry ETF is not offered; no industry map),
  QB-D20 (the screen's walks are not trials), QB-D23 (the Marchenko-Pastur bound with a small N).
- **Asked after QB10 closed (QB10c, 2026-12-13):**
  - **QB-D17, drop the price-only index.** Portfolio's set of a group whose benchmark is an index (TA35) is its
    members alone, and the ETF lab lists no lab whose yardstick is one (TA35 against Tel Aviv 35 goes): the shares
    earn their dividends on adjusted closes and the index does not. The Correlation tab, which shares
    `correlation_set`, is unchanged.
  - **QB-D22, in dollars.** With "Add the other markets' indexes", a set that mixes currencies puts each shekel bar
    in dollars at the app's one rate (DEF5) last published before its day, through LP7's `in_dollars`; the rate's
    bars are read from the cache only (`cache_only()`, as Settings › Data's rate), and none there reads as the
    tab's note. TA35 stays its price only beside the ETFs' adjusted closes in that set.
  - **QB-D26, split the rows.** The regime sources are chosen on the rows of the first walk's out-of-sample half
    whose labels are known before the later half starts (purged, as the walk's training rows); the stack's skill,
    "beats the base rate" and the count the board shows beside it are judged on the later half alone. The run's
    key carries the rule, so an older run reads as changed and runs again. `/api/odds` is unchanged.
  - **QB-D27, kept.** The plan enters at the as-of close, the IC tests and the forward record at the next close;
    the board says so beside its table.
  - QB-26 (a Residuals cache) was not asked and stays open.

## Consequences
- Numbers change only where the review found them wrong; a reader comparing with QB9 sees the reason in
  `docs/QB_REVIEW.md`.
- A BTC-USD or TA35.TA chart now has beta, correlation and RS slope against SPY on daily and weekly bars (0 → 512 of
  800 BTC bars on the E2E data), and empty bars on the days SPY does not trade.
- The labs' numbers fall by the costs and the borrow; a levered book can be ruined instead of printing nonsense.
- Fewer Ranking candidates show **Beats** or **Does not beat** (half the rows judge); the Tel Aviv ETF lab is gone,
  and Portfolio's Tel Aviv 35 group needs two shares with bars.
