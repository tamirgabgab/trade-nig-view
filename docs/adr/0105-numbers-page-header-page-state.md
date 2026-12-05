# ADR 0105 — One number formatter and the 2-digit rule, the PageHeader, and pages that keep their state

- Status: Accepted (2026-12-05). Rounds UX4 and UX5 of `docs/UX_PLAN.md`. The 2-digit rule is the user's decision of
  2026-12-05 (`docs/UX_PLAN.md`, "Answers (before UX4 and UX5)").

## Context
The review (`docs/UX_PLAN.md`, V-7, V-9 to V-14, V-18, V-19, V-21, V-22, U-3, U-9, U-14, U-17) found about 195
`toFixed` calls and 20 local helpers writing numbers each its own way: 0 to 4 decimals for one kind, "12.3 %" next to
"12.30%", "-" and "−", ISO dates beside DD/MM/YYYY. Gains and losses were coloured on some cards only; correlation used
the gain/loss colours; the watchlist heatmap painted saturated blocks and was cut at 1280×800; indicator legend values
took their line colour as text. The views had no title, the view switch was five bare icons below 1560 px, leaving a
page lost its tab and results, Ctrl+K and `?` worked on the chart only, and a render error left a blank page.

## Decision
**Numbers (UX4).**
- `format(value, kind, opts)` in `frontend/src/components/formatNumber.ts` is the one way a number reaches the screen.
  Kinds: `price`, `percent`, `fraction` (×100 to a percent), `money`, `ratio`, `number`, `bps`, `stat`, `fx`,
  `quantity`, `count`, `volume`. `DIGITS` is the one table of decimals; DEF1 turns it into a setting.
- The rule (the user's, standing): at most 2 decimals, exactly 2 for every decimal kind, none for counts.
  Exceptions: a price (with the chart's axis, crosshair and a legend value on the price scale) shows its symbol's
  tick; a crypto quantity up to 4 significant digits; statistics (p, Brier, R², QLIKE) and the ₪/$ rate 3. An
  oscillator's pane and its legend show 2. Ranks and percentiles of 0 to 100 are counts.
- Display only: stored, sent and computed values, exports and golden tests keep full precision; input fields show
  what was typed.
- Rounding halfExpand (Intl rounds the shortest decimal form: 1.005 is "1.01"); the minus is U+2212; `signed`
  adds "+" and a value that rounds to zero has no sign; `%` with no space; the currency before the number.
- The backend's own text (warnings, notes, summaries, the journal) goes through `app.display.fmt` with the same
  table. Notes already stored stay as written; Claude's free text is not rewritten.
- ESLint fails on `toFixed`, `toPrecision`, `toLocaleString`, `new Intl.NumberFormat` and fraction or significant
  digit options outside the module (a geometry or float-noise use carries a one-line disable with its reason);
  `e2e/digits.spec.ts` fails on a visible value with more than 2 decimals on the main screens, outside
  `[data-digits]` (the exceptions above).
- Dates are `formatDay` (DD/MM/YYYY); the weekday only in the crosshair's data window.
- A gain or a loss takes the up/down text colour with its sign, on `Kpi` (`tone`) and on table cells
  (`data-dir={direction(x)}`, a global rule); zero keeps the text colour. Correlation is blue/orange
  (`--color-corr-pos`, `--color-corr-neg`), its strongest cell checked at 4.5:1 with the text. The heatmap's tint is
  10% to 40%. A legend value is in the text colour, its series colour on a swatch.

**Pages (UX5).**
- `PageHeader` (title · tabs · actions · `?`) opens every view but the chart. The view switch shows the views' names
  at every width (no icons); Research is named **Sectors** (its id `research` stays). Below 1440 px the chart's
  Indicators and Replay fold to their icons and Undo, Redo and the theme button leave the bar.
- A visited page stays mounted under React 19's `<Activity mode="hidden">`: its state (tab, profile, results) stays,
  its effects stop (React Query's observers and `refetchInterval` with them) and on show what is stale refetches.
  `activityPolling.test.tsx` checks the three. The chart stays as it was (always mounted).
- Ctrl+K, `?` and Alt+Shift+1–5 (the views in order; Alt+1–4 already picks a chart of the grid) work on every view;
  the palette's empty query lists the featured commands, the views first; its icon is a search glass, not ⌘.
- The settings button is **Settings** (it opens the app's settings); a theme shows a small preview of its
  background, text and candles, its name on one line. The backend's state is a dot in the top bar on every view,
  with its words only when it is down. `RootErrorBoundary` around the app shows the error with **Try again** and
  **Reload page**.

## Consequences
- A new number needs no helper: `format(value, kind)`. DEF1 adds the setting on the same table.
- Some values show less than before (a dividend of 0.2375 is 0.24, a 0.618 ratio 0.62): the user's rule; the full
  value is where it is computed and exported.
- Hidden pages stay in memory; their polling stops, so a page left open costs no requests.
