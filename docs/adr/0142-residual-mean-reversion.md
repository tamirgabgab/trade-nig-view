# ADR 0142 — Beta, residuals and residual mean reversion against SPY and the sector ETF (QB1)

- Status: Accepted (2026-12-11). Round QB1 of `docs/QB_PLAN.md`; the user's answers are in "Answers (2026-12-11,
  before QB1)". Builds on ADR 0067 and 0068 (the Sectors view and its survivorship warning), 0130 (DT11's stacked
  odds), 0131 (the DEF settings document) and 0036 (rule strategies and the families).

## Context
ChartLab compared a stock with its sector only through relative strength (a price ratio) and correlation. Neither
says how much of a stock's move its market and its sector explain, nor whether the rest reverts. Avellaneda and Lee
(2010) regress a stock's returns on its sector ETF, model the running sum of the residual as an Ornstein-Uhlenbeck
process (an AR(1) on daily data) and trade its standardised distance from the mean, the s-score, where the reversion
is fast enough. An indicator here read only its own symbol's bars.

## Decision
- **The fit (`app.analysis.beta`).** Over a rolling window of `w` daily log returns (60 by default), the sector ETF's
  return with SPY taken out of it (s⊥ = s̃ − γm̃, every series centred in the window) and
  β_m = Σỹm̃/Σm̃², β_s = Σỹs⊥/Σs⊥²: β_m is the whole market beta and β_s the sector's own part, while the residual is
  the plain two-factor regression's (Frisch-Waugh-Lovell). R² = 1 − Σε²/Σỹ², σ_ε = √(Σε²/w). The running sum X of the
  residual within the window is fitted as X_{j+1} = a + bX_j + ζ; κ = −ln b · 252, half-life = −ln 2/ln b,
  m = a/(1−b), σ_eq = √(Var ζ/(1−b²)) and s = (X_w − m)/σ_eq. The s-score is NaN unless 0 < b < 1, the half-life
  is in a band (2 to 30 days by default), σ_eq > 0 and the residual is more than rounding noise
  (Σε² > 10⁻¹² Σỹ²: a stock that is its own benchmark scores nothing). Vectorised with numpy (`sliding_window_view`
  and `einsum`); 100 symbols × 2,500 bars in under a second.
- **Peers (`IndicatorSpec.peers`, `with_peers`).** An indicator may name the symbols it reads on its own interval;
  the compute endpoint, the backtester (`IndicatorSource`), the strategies API and the alerts load them with the
  chart's adjustment, `until` and transform. With a peer missing, the output is NaN: an indicator never guesses.
  This was planned for QB6 and brought forward.
- **The indicator `residual_mr`** (Residual Mean Reversion (s-score), an oscillator pane): the benchmark "auto" (the
  SPDR of the stock's GICS sector, `SECTOR_ETFS`, bound by `for_symbol`; a stock that is not a US stock with a sector
  has none) or a named sector ETF; `length`, `min_half_life`, `max_half_life`; levels ±1.25 and ±0.5. Its golden
  model fits each window with `np.linalg.lstsq` in a scalar loop; the hand vectors check the AR(1) and the s-score
  in exact fractions; hypothesis checks no lookahead with peers, invariance to price scale and to a drift the
  regressors explain, and the betas' shift. No `statsmodels` (numpy-only oracles, the user's answer).
- **The family "Residual mean reversion"** (Position profile): long below −1.25, out above −0.5, a 30-bar time stop;
  short mirrored. Its short side is for backtests only: a paper account refuses a rules strategy that goes short on
  the s-score (`InvalidAgentError`), and Save of its long side works.
- **DT11's sixth source "residual"** (column 8 of the stack): the s-score of the drawing's symbol on daily bars with
  Settings › Quant's window and band, left out (with why) for a symbol that is not a US stock with a sector ETF or
  whose SPY or ETF bars are not on disk. DT12's what-if recomputes it on the hypothetical last bar.
- **Sectors › Residuals:** `GET /api/sectors/residuals` (window, band, optional `symbol`) returns each US member's
  betas, R², annualised residual volatility, half-life, κ and s-score from adjusted closes (the newest 1,200 daily
  bars), and for `symbol` its s-score and cumulative residual (exp of the running sum, less 1) by day. The tab marks
  |s| ≥ the entry level and carries the survivorship warning.
- **Settings › Quant** (`AppSettings.quant`): window 20 to 500, half-life band 1 to 500 with min ≤ max, and the
  candidate level in (0, 10] (the family's exit stays its own axis). `SCHEMA_VERSION` stays 3: an older document reads with the defaults.

## Consequences
- Indicators that need other symbols (QB6's cross-sectional ones) use `peers` with no new plumbing.
- The members are today's leaders, so the tab's history is biased upwards; QB4's research universe and its industry
  ETFs (SMH, IGV, …) will widen the benchmarks and the set. (QB9's review: QB4 added the industry ETFs to the trading
  universe, but `auto` still maps the sector SPDRs only and the Sector ETF list offers the 11 SPDRs. QB10, the user's
  decision QB-D14: `auto` stays the sector SPDR and an industry ETF is not offered here; there is no industry map,
  ADR 0159.)
- DT11's residual source runs on daily bars on every plan (QB10, QB-D13, ADR 0159): an intraday plan's bar reads the
  s-score of the last day closed before its session, so Settings › Quant's window and half-life band are days there
  too. (Until QB10 it ran on the plan's own bars, QB9's review.)
- The s-score is a signal, not a recommendation: the leaderboard and DT11 judge it out of sample like every other
  source, and it adds a family to the Position leaderboard (7 families, 16 more grid points).
