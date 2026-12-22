# ADR 0226 — The chart's backgrounds as tiles, four patterns, and Regime behind the bars

- Status: Accepted (2026-12-22)
- Round: ER2 (`docs/DESIGN_PLAN.md`, Phase ER); extends ADR 0015 (the backdrop beneath the transparent canvas) and ADR
  0223 (the backgrounds' strength). The settings document's `appearance.backdrop` takes five more values (no new
  field, no schema version). Two colour tokens. No new dependency.

## Context
Settings › Appearance › Chart background was a select of eight names: the user could not see a background before
choosing it, and the static ones were only Solid, Gradient and Topo lines (ER-F3). The Market Regime indicator already
tints the chart's background by its result, but only as an indicator with its line in the legend (Q6).

## Decision
- **A gallery of tiles, in groups by kind** (the user's layout B): Plain (Solid, Gradient), Patterns (Topo lines,
  Dots, Blueprint, Grain, Hatch), Picture (Ghost history, My image), Animated (Drifting candles, Ticker tape, Aurora)
  and Data, from the chart's own bars (Regime). A tile is the background's own CSS (or SVG) in a small box behind
  three candles; the animated ones and Regime are a still of what they draw; My image shows the user's picture,
  dimmed. Each tile is a radio of one group, so the arrows move between them, and a click applies it at once, as
  every setting of the dialog does. **No hover preview** (the user's choice): the dialog covers most of the chart.
- **Four patterns** with no files or licences, as CSS backgrounds of the backdrop, tinted by the theme at about the
  12 % of ADR 0223 (the user chose the strength of the mock-up): Dots (a dot every 18 px, muted text at 34 %),
  Blueprint (an accent grid every 96 px at 13 % with a finer one every 24 px at 5 %), Hatch (a 1 px diagonal every
  11 px at 16 %) and Grain (fractal noise from an SVG `feTurbulence` as a mask over the muted text colour at 20 %).
- **Regime as a background** (Q6): the indicator at its defaults, computed by the same `useChartIndicators` over the
  loaded bars and drawn by the chart's own background primitive, so it follows the time axis and stops at a replay's
  cursor. It is added to the lines the engine draws but not to the legend's. Every chart of a grid draws its own
  (the user's choice). It stands aside while a Regime on the chart draws its own tint (one tint, not two); a hidden
  one, one with its output off or one on an interval the chart cannot show leaves the background's.
- **Two tokens**, `--color-regime-trend` and `--color-regime-revert`, the indicator's own blue and orange, for the
  Regime tile: the correlation pair changes with Correlation colors, the indicator's tint does not.

## Consequences
- The select's one control in the guide becomes a control per tile (`docs/guide/controls.json`), and the guide has a
  picture of the gallery (`settings-backdrops.png`).
- `e2e/backdrop-gallery.spec.ts`: the arrows through the patterns, each drawn and kept after a reload; Regime's tint
  on the E2E bars' trend of mid-2023, none in the legend, the same alpha with the indicator on too, and back when the
  indicator is hidden. The walkthrough `e2e/demo-er.spec.ts` shows the gallery and the tint. The look matrix holds the
  thirteen backgrounds in every theme.

## Alternatives considered
- **A hover preview on the chart:** most of the chart is under the dialog, and a preview needs undoing on leave.
- **One flat grid, or a list with a big preview:** the user chose the groups.
- **Regime by adding the indicator:** its line in the legend and its settings for what is meant as a look.
- **Images for the patterns:** files and licences for what a few gradients draw.
