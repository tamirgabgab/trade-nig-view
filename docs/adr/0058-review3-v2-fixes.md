# ADR 0058 — Review 3, V2 fixes: a year's intervals, a month of the chart's bars, an EMA after a gap, the regular open

- Status: Accepted (2026-11-30)

## Context
Review 3's V2 round (`docs/REVIEW3.md`) read the indicators and the analysis: `app/indicators`, `app/analysis`.

**Checked and clean:**
- The golden models are independent of the app.
- Every indicator's lookback covers its warm-up: largest error 2.3e-12 on daily bars, inside the e^-25 contract.
- The TradingView defaults and warm-ups follow `TRADINGVIEW_RESEARCH.md §5`.
- Every looser tolerance scales with its inputs.

**It found:**
- annualised volatility one bar a year high;
- a fixed 21-bar month in the regime map;
- an MACD signal lost after a gap;
- the opening range on extended hours;
- three memory or time traps;
- VWAP's lookback;
- the learn pages' two conventions for a rule's edge.

The user decided (2026-11-30), all four recommendations:
- **The year (V2-1) and the regime's month (V2-7):** fix both.
- **An EMA after a gap (V2-6):** restart it as Pine does.
- **The opening range (V2-8):** on extended hours, from the regular open.
- **The learn pages (V2-11):** one convention, the lab's.

## Decision
- **A year's bars are intervals, not opens (V2-1).**
  - **Before:** `hv.bars_per_year` counted the opens in (t − 1 y, t]. A weekly series has 53 opens there, 52 weeks apart, so N was 53, where the rate is 52.18. Monthly bars read 12.7 for 12. Annualised volatility was high by √(N_old/N): 0.2 % on daily bars, 0.8 % on weekly ones, about 3 % (up to 4.1 %) on monthly ones.
  - **Now:** N_t = (t − f_t) / ((τ_t − τ_{f_t}) / 1 y), where f_t is the first bar inside the year. This is the intervals over their span, the backtest's rate. Before a year of history, f_t = 0, so the old partial-year branch is the same formula.
  - **The golden model** (`golden_bars_per_year`) moved with the definition: an independent scalar loop of the new one.
  - **What moves:** the annualised HV, the cone, the trade plan's and risk's horizons, and the regime's window. A year of business days is 261 intervals where it was 262 bars.
  - **A bar alone in its year** (after a halt of over a year) takes its rate from the bar before it: one interval over its span. Without that it would be NaN, and the cone and the regime would fail on it (the code review's V2-R1).
  - **HV is version 2.**
- **The regime map's month is a month of the chart's bars (V2-7).**
  - **Before:** the "month" volatility behind `high_volatility` and the 3 × 2 map was 21 bars on every interval, three days of 24-hour hourly bars.
  - **Now:** it is `horizon_bars(N)["month"]`, as the cone's. That is 21 on daily bars, which do not change.
- **An EMA starts again after a gap (V2-6).**
  - **Before:** `core.ema_recursive` carried a NaN to the end of the series. A VWMA oscillator over bars without volume (Yahoo's intraday zero-volume bars) left MACD's signal and histogram empty for the rest of the chart.
  - **Now:** a NaN or infinite input is NaN out, and the recursion restarts on the values after it from the same SMA seed of n values. This is Pine's: an EMA whose last value is na restarts from an SMA. It runs in one pass.
  - **No version bump:** a series without a gap gives the same values, bit for bit, and validated bars have none.
- **On extended hours the opening range is the regular open's (V2-8).**
  - **The flag:** an indicator with `regular_session` (only `opening_range`) runs on extended-hours bars without the pre-market ones, the 5.5 hours before a regular open (`app.api.indicators.run_on_regular_hours`, from the `regular_hours` the bar service returns).
  - **The pre-market bars** get NaN: the range is not known yet.
  - **The opening range is version 3.**
  - **Unchanged:** VWAP keeps the session's first bar (04:00), as TradingView's does on extended hours.
- **Fixes that change no number:**
  - **VWAP's lookback is the whole history (V2-2).** It was 250 bars, under a minute session (390 bars, 960 with extended hours). A chart that starts inside a session cut that session's sums.
  - **Blocks (V2-3, V2-4).** `percent_rank` and the regime's wild bootstrap work in blocks of about 10^6 values: they built (n − m) × m and 999 × window arrays, gigabytes for a year of minute bars. The bootstrap's chunks draw the same signs as one draw, so its p-value is unchanged.
  - **The filter view (V2-5)** checks on the flat bars first which outputs follow the price. An indicator with none (the forecast, an oscillator) is no longer run eight times on 50,000 bars, over a minute for the forecast refitted every session.
  - **No RuntimeWarning (V2-9, V0-2).** The warnings came from intended inputs: the filter view's zero prices (gone with V2-5), and a price of 0, or near it, in a property test of the forecast (silenced in `forecast.design`, whose fit skips the rows that are not finite, and in `forecast.location_and_scale`, which gives NaN at such an origin). The VaR bands overflow after a steady trend, whose σ is rounding noise: that band is infinite, no value on the chart, as before, now without the warning. pytest now fails on any `RuntimeWarning`.
  - **Hurst DFA gives the same bits on a prefix (V2-10).** A matrix product rounds by its number of rows or columns, so H moved by up to 2e-12 when later bars arrived. That was the open tolerance question in `HANDOFF.md`. Row and column sums keep the no-lookahead tolerance at 1e-12.
- **The learn pages quote a rule's edge as the lab shows it (V2-11):** (e^r − 1) · 100. Stale counts and values were refreshed too: eight scenarios, not six or seven.

## Consequences
- **Mutations:** each fixed finding has a test that fails before its fix.
  - **V2-1:** weekly N = 365.25/7; monthly N within 1 % of 12.
  - **V2-2:** VWAP 950 bars into a 960-bar session.
  - **V2-3, V2-4:** memory peaks under 50 MB and 64 MB.
  - **V2-5:** the forecast's filter view under 5 s.
  - **V2-6:** a hand vector of the EMA after a gap, and MACD with a VWMA over bars without volume.
  - **V2-7:** a wild month that ended in a calm day.
  - **V2-8:** a minute session from 04:00.
  - **V2-10:** H bit for bit on prefixes.
- **The forecast's warm-up** stays a lower bound (`DATA_DEPENDENT_WARMUP`): its first value depends on the refit calendar.
