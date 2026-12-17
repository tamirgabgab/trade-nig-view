# ADR 0176 — Seven classic indicators, outputs drawn ahead or back, and the no-volume note

- Status: Accepted (2026-12-17)
- Rounds: XY5 and XY6 in one session (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-17, before XY5
  and XY6)". Builds on ADR 0015 (primitives over the canvas), the registry's `display_shift` (pivots) and ADR 0166
  (the expression language's `pct`).

## Context
The plan asked for Ichimoku, Parabolic SAR, Aroon, CCI, MFI, Williams %R and ROC, each with the full harness. Three
of them did not fit what the registry and the chart could say:
- Ichimoku draws its leading spans 25 bars **ahead**, past the last bar, and its lagging span 25 bars **back**.
  `display_shift` moved a whole indicator, left only, markers only, and any value above 0 refused the whole indicator
  in every rule (screener, watchers, expressions), while the user wanted Tenkan, Kijun and the cloud readable.
- Its cloud changes colour where the spans cross, and `BandFill` had one colour and stopped at the last bar.
- Parabolic SAR is drawn as small marks at a price; a marker sits above or below a bar, not at a price.
- MFI reads volume; on an index or a currency pair the values must be empty with a reason, never zeros.

## Decision
- **Per-output drawing offsets.** `IndicatorSpec.offsets(params)` maps an output to the bars it is DRAWN from its
  own bar: right (> 0) or left (< 0). Values stay causal: the value at bar t uses bars up to t. The compute response
  carries them (`offsets`); the frontend moves each output's values by its offset (`offsetValues`), so the legend, the
  data window and the CSV read what is drawn, and the values that land past the last bar go to the chart as `ahead`.
  Ichimoku's spans are drawn `displacement - 1` bars right, its lagging span as many bars left (TradingView's
  `offset = displacement - 1`). `display_shift` stays as it was, for pivots.
- **What rules may read.** `OutputSpec.readable` (default true). A line drawn to the left of its bar shows a price
  the bar under it did not know, so Ichimoku's lagging span is not readable: `IndicatorSpec.rule_outputs()` is the one
  list every rule check reads (strategies, the screener, watchers, alerts, the learn labs, expressions with their own
  reason), and the frontend's `OperandPicker` leaves it out. The leading spans are readable as computed on their bar;
  `cloud_a` and `cloud_b` (not drawn) are the spans of `displacement - 1` bars before, the cloud under the bar, so a
  simple rule can say "close above the cloud" (the user's answer 1).
- **The cloud ahead** (answer 2). `LeadTail`, a series primitive on the line's own series, draws the `ahead` values by
  bar slot (logical index) from the last bar on, and gives their range to the price scale (`autoscaleInfo`).
  `BandFill` takes arrays past the last bar and a second colour (`style.fill_down`) where the lower line is above,
  split at the exact crossing (`bandRuns`, linear between two bars). Green and red at 10%, as TradingView.
- **Dots** (answer 3). A line style `dots` (`style.line_style`): `lineVisible: false`, `pointMarkersVisible: true`,
  radius 1.5 px. Any indicator can use it; Parabolic SAR does.
- **Cut first, move after.** A replay shows the outputs up to its cursor: `useChartIndicators` cuts each output at
  the cursor BEFORE moving it by its offset, so a line drawn back never shows a close after the cursor and the cloud
  ahead ends on the cursor's own spans. The chart's alert form offers the outputs a rule reads at their own bar
  (`ruleOutputs`: readable, offset 0, Cloud A and B included), never the spans' drawn values.
- **The no-volume note** (answer 8). `IndicatorSpec.needs_volume(params)`: true for MFI, OBV, VWMA, Volume SMA, VWAP,
  Anchored VWAP and RVOL, and for any indicator with a volume-weighted average picked in an enum (RSI's or CCI's
  smoothing). On a symbol whose `has_volume` is false the compute response's `note` says "No volume on <symbol>:
  <indicator> reads volume", and the legend shows it (the view's existing `note`). No number changes: MFI is NaN
  there by its formula; the others keep their values as before.
- **ROC** (answer 4) is its own indicator, in percent; `core.pct_change` is the expressions' `pct` moved from
  `expr_eval` unchanged, so `roc(9)` and `pct(close, 9)` are the same numbers bit for bit (tested).
- **CCI** (answers 5, 6): the mean absolute deviation and 0.015, on hlc3; NaN on a flat window (deviation at or below
  1e-12 of the mean); its average on by default (SMA 5), as TradingView. Minimum length 2.
- **Parabolic SAR** follows Pine's `ta.sar` line by line: the first trend from `close[1] > close[0]`, the penetration
  tested before the clamp to the two previous extremes, extreme and factor not moved on a trend's first bar. A scalar
  loop: a recursion with branches cannot be vectorised.
- **Levels** (answer 7): CCI +100/0/−100, MFI 80/50/20, %R −20/−50/−80, each with its band shaded; ROC 0; Aroon none.
- **Categories:** Ichimoku and SAR in Bands & channels (with Supertrend), MFI in Volume, the others in Oscillators.
  Ichimoku cannot be computed on a longer interval (`higher_interval = False`: it is drawn off its bars).

## The tests, and the tolerances
Hand vectors, scalar golden models on every bar of every golden data set (`rtol = 1e-9`, `atol = 1e-12`), TA-Lib,
and hypothesis properties with `check_no_lookahead` for all seven. Looser, each with its written reason:
- CCI against TA-Lib at `atol = 1e-9`: where the price sits on its mean the numerator cancels to a few ulps, divided by
  0.015 MD; TA-Lib sums in another order and gets 0. Flat windows: TA-Lib 0, ours NaN (excluded and checked to be 0).
- CCI's McGinley smoothing against its golden model at `rtol = 1e-7`: on an oscillator that crosses 0 the McGinley
  step divides by $(x/M)^4$ with $M$ near 0, which grows a 1-ulp difference in the EMA seed to about 4e-9.
- MFI against TA-Lib, windows without a rounding tie only: a typical price that moved by one ulp counts as a rise in
  Pine's double arithmetic and ours, as no change in TA-Lib's build.
- Parabolic SAR against TA-Lib, at least 85% of bars equal and every stretch apart shorter than 150 bars: TA-Lib sets
  the first trend from the first bars' moves and clamps before testing the cross. A hand vector pins Pine's order.

`tests/api/test_xy5_unchanged.py` recorded every existing indicator's values and listing before the change (commit
`cb245ac4`); they read the same after it.

## Consequences
- The chart can draw any output ahead of the last bar; the time axis does not grow, so the cloud ahead shows in the
  empty space to the right (scroll right to see all of it).
- The 25 bars at the left edge of the loaded history have no spans over them (their values come from bars before).
- The listing gains `readable` on each output and the compute response `offsets` and `note`; `schema.ts` regenerated.
