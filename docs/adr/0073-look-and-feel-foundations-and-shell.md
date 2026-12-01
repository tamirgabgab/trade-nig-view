# ADR 0073 — Look and feel I: the foundations and the shell (G0, G1)

- Status: Accepted (2026-12-01)

## Context
The UX/UI review of 2026-12-01 (`docs/DESIGN_PLAN.md`, findings F1 to F10) found the chart workspace strong and
what surrounds it behind: no identity, the view switch among the chart's tools, 15 rail icons in one column, panel
titles at body size, plain browser controls (47 `<select>`, 7 date inputs), one-line empty states, and a learn drawer
that covers the price scale. Phase G answers it in rounds; G0 (foundations) and G1 (the shell) ran in one session,
as the user asked. The user's answers (2026-12-01), recorded in the plan: the chart stays as it is and the rest is
modernised (Q1); Markets is a fourth view (Q2); two mock-ups for each new element before code (Q5); a headline tier
of 16 and 20 px at weight 600 (Q6); then, from the mock-ups, filled controls with the unit on the right, a 16 px
panel title, separators in the number fields of both shared components, sector colours only where a sector is
already drawn, the learn drawer over the chart below 1100 px, Markets shown disabled in the switch, Alerts and
Calendar as their own last rail group, and every chart control off the bar on the other views.

## Decision
**G0, the foundations** (no logic touched; every value from `styles/tokens.css`):
- **A headline tier:** `--font-size-xl` 16 px and `--font-size-2xl` 20 px, weight 600, both scaled by the text-size
  setting. Panel, dialog and page titles take 16 px; the one key number of a card takes 20 px (the planner's summary
  figures). `.ux-profile.md` records the tier (approved with Q6).
- **The native controls, styled once** in `styles/global.css`: `<select>`, number, date and text inputs are filled
  (`--color-field`, a translucent tint of the surface, so they show on every theme's panel), 28 px high, a border only
  on hover and focus, and a Lucide chevron (`--select-chevron`) on a select. They stay native: the keyboard, the
  screen readers and the tests' `selectOption` keep working. A disabled control dims; checkboxes, radios, ranges,
  colour and file inputs keep the browser's own disabled look.
- **Number fields** (`NumberInput`, used by `NumberField` and the planner's fields): thousands separators while the
  field is not being edited, drawn as an `aria-hidden` layer over the native input, which keeps its spinbutton role
  and its raw value; the raw number while editing, and also when the grouped one would not fit the field. A label
  that ends in a unit ("Price ₪", "Risk %", "Capital $") shows the unit inside the field, on the right; the
  accessible name stays the whole label.
- **A sector palette:** `--color-sector-1..12`, the eleven GICS sectors in the universe's order and the Tel Aviv
  group, defined for every theme. `tokens.test.ts` checks each colour for 3:1 on every panel surface, and each
  neighbouring pair for a distance of at least 15 in OKLab with full colour vision and 8 under protan and deutan
  simulation. `sectorColour()` maps a sector to its token (no sector: the muted text colour). Used where a sector
  was already drawn: the sector returns and the rotation map in Research. A colour never names a sector alone.
- **`EmptyState`** (an icon, one line, and always an action button: an empty state without a way out is what G0
  replaces) in Statistics and Trade plan, whose button picks the tool; **`Skeleton`** (grey rows with a label for
  screen readers, shown only after 300 ms through `data-late`, so a fast load shows nothing) while the forecast
  computes.

**G1, the shell:**
- **Identity:** an original ChartLab mark (three candles in a rising line, Lucide-style strokes, the accent colour)
  and the name at the start of the top bar; the favicon is the same mark. Nothing from TradingView.
- **A view switch** right after it: Chart, Markets, Research, Planner, as icon buttons with words in a segmented
  `<nav aria-label="Views">`, `aria-current="page"` on the open view. Markets is disabled with "coming in G5". The
  command palette gains "Go to research" and "Go to planner" (it opens on the chart).
- **The bar follows the view:** off the chart only the theme, shortcuts, settings and fullscreen stay; every chart
  control (symbol, compare, intervals, chart type, Indicators, Structure, Alert, Replay, undo and redo, layouts,
  snapshot) is on the chart only. The bar is named "App toolbar".
- **The bar folds in measured steps.** The full chart bar needs 1606 px, so it cannot wait for the profile's
  breakpoints: the words of the chart's buttons go below 1680 px, the switch's words below 1440, the name, the
  symbol's width and the layout's state below 1280, the mark and the later-round buttons (Alert, Markets) below
  1100, and the symbol narrows again below 1000. No step leaves the bar overflowing from 960 to 1920 px on any view
  (measured). Every folded button keeps its name and its tooltip.
- **The rail in labelled groups:** Market (watchlist, data window, object tree), Analysis (statistics, forecast,
  volatility, regime, risk, trade plan), Strategy, Data (quality, gaps), Learn, and last the later-phase Alerts and
  Calendar. Each group is a `role="group"` with its name, a line between groups (dropped on windows under 700 px
  high), and the group in each tooltip ("Analysis · Risk").
- **The learn drawer narrows the chart** on the chart view of a window 1100 px or wider: the shell's grid gains a
  column at the right edge (`--learn-column`, the drawer's width clamped so the chart keeps 400 px beside the left
  toolbar, the rail and a docked side panel, down to the drawer's own minimum), and the drawer fills it. The chart and its price scale end where the drawer begins and redraw to the new
  width; the column follows the drawer's exit animation. Below 1100 px, and over Research and Planner, the drawer
  lies over the page as before.

## Verified
- Unit tests for every new behaviour: the tokens (contrast and separation on every theme and accent), the number
  fields (grouping, the plain fall-back, the unit, the accessible name), `EmptyState` and `Skeleton`, the switch
  (current view, Markets disabled, chart controls off the chart), the rail's groups, the palette's view commands.
- E2E: `e2e/shell.spec.ts` walks the switch through every view and back, and measures the learn column at 1440 px
  (the chart and its canvas end at the drawer) and the overlay at 1000 px (the chart keeps its width). The axe scan
  (`e2e/a11y.spec.ts`) stays green.
- `ux-audit` at 1280 and 960 px passed (no overflow on the eight screens, 28 px targets, verb-first tooltips);
  screenshots at 1440 × 900 in Dark and Light were looked at before the demo.
- No numeric result changed: no backend file and no golden model is in the diff.

## Consequences
- Every `<select>` and field in the app changed look at once, with no per-module code; a module keeps only its size.
- The folding steps are wider than the profile's three breakpoints (375, 960, 1280); they come from the bar's
  measured width and are listed here and in the CSS modules that own them.
- Over Research and Planner the bar is short; G5 fills the Markets slot.
- Known and not changed in G1: at 960 px the floating side panel can draw over an open learn drawer (both are
  overlays there, as before G1).

## Alternatives considered
- **Custom select and date widgets:** rejected; the native ones keep the keyboard, the screen readers and every
  test, and styling them was enough.
- **The switch as `role="tablist"`:** rejected; the views are places, not panels of one widget, so `nav` with
  `aria-current` fits, and the existing shortcuts stay.
- **Grouping the number in the input's own value** (a text input): rejected; it loses the spinbutton role, the
  browser's numeric keyboard and every test's `toHaveValue(number)`.
- **The learn drawer always beside the chart:** rejected below 1100 px, where the chart would be left too narrow
  (the user's answer).
