# ADR 0152 — QB6's indicators: trend, range and volume, the anchored VWAP, and three against a benchmark

- Status: Accepted (2026-12-12). Round QB6 of `docs/QB_PLAN.md`; the user's answers are in "Answers (2026-12-12,
  before QB6)". Builds on the indicator registry (R3, ADR 0004), peers (`IndicatorSpec.peers`/`with_peers`, QB1,
  ADR 0142), the sector ETFs (`app.data.sectors.SECTOR_ETFS`, `benchmark_of`) and the Sectors view's
  `rolling_correlation` and `trend`.

## Context
The registry had moving averages, bands, oscillators and volume, and the residual and sector indicators of QB1.
QB6 asks for the indicators QB8's ranking and DT11's stack will read as features: trend strength (ADX/DMI), a
trailing stop line (Supertrend), Keltner channels with the Bollinger squeeze, the 12-1 momentum and the nearness to
the 52-week high (the two with published evidence: Jegadeesh & Titman 1993; George & Hwang 2004), relative volume
by time of day, the anchored VWAP placed on the chart, and beta, correlation and relative strength against a chosen
symbol. Rule (CLAUDE.md §6): one Python implementation, no per-indicator frontend code.

## Decision
- **Ten indicators**, one module each in `app/indicators/`, pure numpy with the formulas in the docstrings, NaN in the
  warm-up, no lookahead:
  - `adx`: Pine's `ta.dmi` (up and down moves, RMA of the DMs and the true range, the DIs' last value kept over a bar
    with no range, DX with a zero sum as 1, ADX as the RMA of DX); levels 20 and 25; Oscillators.
  - `supertrend`: Pine's `ta.supertrend` (ATR 10 RMA, factor 3, hl2; the bands ratchet; nz 0 before the first band;
    the first ATR bar starts down). A recursion, so a scalar loop like `core.ema_recursive`. Two series (`up`
    green, `down` red), each NaN where the other is drawn: a two-colour line, no flip markers (the user's answer).
    Bands.
  - `keltner`: TradingView's script (EMA or SMA basis of 20, bands by ATR 10, the true range or the RMA of H − L,
    × 2). The squeeze (the user's answer): the whole Bollinger Bands (20, 2, population σ) strictly inside the
    channel on screen; 1 marked, 0 not, NaN unknown; drawn as a background plot, switched by "Mark squeeze" (on).
    Bands.
  - `momentum_12_1`: $P_{t-s}/P_{t-n} - 1$, lengths in bars as params (252 and 21, the user's answer); format
    fraction, level 0. Oscillators.
  - `high_52w`: $P_t / \max(X_{t-n+1..t})$ with $X$ the closes (default) or the highs (a param, the user's answer);
    level 1. Oscillators.
  - `rvol`: the bar's volume over the mean of the previous $N$ (20) bars at the same time of day, today excluded; the
    slot is the bar's exchange-local wall time (`calendar.local_wall_seconds`, the exchange's zone bound by
    `for_symbol`, so daylight saving keeps 09:30 one slot); on daily bars every bar is one slot, the previous $N$
    bars (the user's answer). A zero usual volume is NaN. Histogram, level 1. Volume.
  - `avwap`: $\sum p v / \sum v$ from the anchor's bar. The anchor is resolved "at or after", so a value never
    changes when bars arrive: on daily bars the first bar on or after the anchor's day; on intraday bars a
    midnight-UTC anchor (a day) starts at that day's session, any other at the first bar at or after it; an anchor
    before the first bar or after the last is NaN (its sums cannot be known); 0 is unset (nothing drawn). The whole
    history is loaded (`lookback = WHOLE_HISTORY`). Volume.
  - `beta_vs`, `corr_vs`, `rel_strength`: against a benchmark, see below. A new category, "Versus a benchmark".
- **A time param type** (`ParamType "time"`, the user's answer): whole UTC seconds, coerced like an int (no
  fractions, booleans or text), bounded `0..7_258_118_400`. The frontend parses it, shows it as a day in the legend,
  edits it as a day (`TimeParamField`, Settings › Dates & time's form; the day's 00:00 UTC) in every place that
  renders params (the settings panel, My indicators, the strategy builder's operands, the learn page's lab), and
  picks a bar's exact time on the chart: the drawing toolbar's **Anchored VWAP** tool adds one at the clicked bar;
  the settings panel's **Pick on chart** moves the one being edited (`uiStore.anchorPick`, `useAnchorPick`; drawing
  waits, Esc cancels). This is the one generic frontend change; it serves any later time param.
- **The benchmark param** (`app/indicators/benchmark.py`): an enum of `"auto"` plus every trading-universe symbol,
  labelled "display · name" (the user's answer). `auto` resolves in `for_symbol` (ADR 0142): `benchmark_of` (a US
  stock's sector ETF), else SPY for any other USD symbol that is not crypto, else nothing (shekel symbols and
  crypto stay `auto`, all NaN; so does SPY itself, never measured against itself). `peers` asks the API, the
  learn lab, the odds and the backtester's signals to load
  the benchmark's bars (the existing `load_peers`); `aligned` matches them on exact bar times (`beta.align`). No
  benchmark bars, or a bar with none on its time, give NaN: never a guess. Since 2026-12-26 (the user's decision) a
  line with nothing to compare with says why in its legend: `note` without a benchmark, `benchmark_note` for a reason that can pass.
  - `beta_vs`: OLS slope of the symbol's log returns on the benchmark's over 60 (the user's answer), centred sums,
    NaN with a missing return in the window or where the benchmark did not move (`NO_SPREAD`). Levels 0 and 1.
  - `corr_vs`: `sectors.rolling_correlation` of the log returns over 60. Levels −1, 0, 1.
  - `rel_strength`: the plain ratio $P_t/B_t$ (the user's answer); `show = slope` switches to its change over 63
    bars (`sectors.trend` of $\ln RS$, $e^{b(w-1)} - 1$), format fraction.
- **Features** (QB6's item 3): every output above is a registry indicator, so DT11's stack and QB8's ranking read
  them by id through the same `compute` as the chart, the backtester and the agents. The hookup itself (adding them
  to `odds.SOURCES` or a ranking) is QB8's, not this round's.
- **Tests** (each indicator a DUT): hand vectors (`tests/unit/indicators/test_qb6.py`), independent scalar golden
  models (`tests/golden/qb6_models.py`, all bars at rtol 1e-9, atol 1e-12, on the golden daily frames, the hourly
  fixtures and five symbol-benchmark pairs, on the scoreboard), TA-Lib's ADX, +DI, −DI after 650 bars and its EMA
  for the Keltner basis (`tests/golden/test_talib_qb6.py`), and hypothesis properties
  (`tests/property/test_qb6_properties.py`: no lookahead for all ten, the benchmark's later bars never reaching back,
  DIs and ADX in [0, 100], Keltner ordered, the 52-week ratio ≤ 1, Supertrend one line on the close's correct side,
  RVOL free of the volume's unit, the AVWAP inside the price range since its anchor, beta of $B^k$ equal to $k$).

## Consequences
- The registry has 55 indicators; the frontend needed no per-indicator code. The new category's label comes from
  the backend (`CATEGORY_LABELS`).
- A pane's axis shows at most 2 decimals (ADR 0105), so a small ratio (a $5 stock against SPY, 0.0083) reads 0.01;
  the value itself, the Data window and exports keep full precision.
- A saved layout whose benchmark has left the universe fails its params (`InvalidParamsError`), as any enum value
  removed from the registry.
- Supertrend with ATR length 1 shows 0 on bar 0, as Pine does (its nz).
- An AVWAP anchor between two bars lands on the next one (a weekly chart, or an intraday anchor on a coarser
  interval); on daily bars the anchor's day is its UTC day, so an anchor on a US evening bar after 00:00 UTC (later
  than the midnight bar itself) starts at the next day's bar, and the date field shows that day.
- RVOL needs N sessions of the interval's history: its lookback asks for (N + 1) × 1440 bars (a day of minute bars
  round the clock), so its first values match a whole-history computation on every market.
- 00:00 UTC on intraday bars means a day (from the date field or a daily pick), so the chart's pick stores an
  intraday bar opening exactly at 00:00 UTC (a US evening bar in winter, a 24-hour market's midnight bar) a second
  earlier, which the "at or after" rule resolves to that bar (on 1s bars, the bar a second before).
- The Benchmark's choices are the committed universe file's (the registry is built at import); a custom
  `UNIVERSE_FILE`'s other symbols are not offered.
