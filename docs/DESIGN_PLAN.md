# Look and feel: Phase G and Phase ER (plans)

This file holds two phases: **Phase G**, look and feel (from here to its rounds, done), and **Phase ER**,
appearance and backgrounds (planned 2026-12-22), at the
[end of the file](#phase-er--appearance-and-backgrounds-planned-2026-12-22).

- Status of Phase G: **done.** G0 to G9 done (2026-12-01 to 2026-12-02, ADR 0073 to 0085); the date round awaits
  its demo (`docs/ROADMAP.md`). G0 and G1 ran in one session, G2, G3 and G7 in another (with the date field,
  ADR 0079). Asked for by the user on 2026-12-01, after Review 3: a broad UX/UI review of the whole app, to
  upgrade how it looks and to add interesting elements. The review is below; the user asked for the rounds G0–G9 to
  be written down and for G0 and G1 to run first, in one session.
- Rounds: G0 to G9; sizes and models in the table under [Rounds](#rounds). One round per session unless the user
  decides otherwise. G0 comes first (the others build on it); G1 to G7 in any order after it; G5 after G4; G8 and G9
  stand alone.
- The open questions are under [Open questions](#open-questions-for-the-user). Each round's session asks the ones it
  depends on before implementing.

## Goal

The chart workspace already reads well: a dense, consistent, TradingView-like terminal with design tokens, six theme
presets and WCAG AA checked by axe (Review 3, V6). What surrounds it does not keep up. The side panels are walls of
text and tables with no headline. The forms are plain browser controls. The Research and Planner views use half the
window. Phase G gives every area a clear hierarchy (the answer first, the detail on demand), consistent controls, and
a few new views and elements worth having (a market overview, a sector treemap, an animated rotation graph, alerts,
several charts at once).

## Constraints (every round)

- **`.ux-profile.md` stays the contract**: dense (13 px controls, 12 px meta), Lucide icons only, one accent, flat
  chrome, motion only in answer to a user action or a price change, nothing on the banned list (no glassmorphism,
  gradients on controls, glow, cartoon illustrations, emoji icons). A round that needs to change the profile (G0's type
  tier for headline numbers) says so in its plan and changes it only with the user's approval.
- **The chart stays the hero** and keeps its look; `CLAUDE.md` §7 holds (only `frontend/src/chart/` imports
  `lightweight-charts`, `attributionLogo` stays on, no TradingView branding or assets).
- **Colours only from `styles/tokens.css`**, checked by `styles/tokens.test.ts` on every theme and accent; the axe E2E
  (`e2e/a11y.spec.ts`) stays green and covers every new screen.
- **No numeric result changes.** Phase G changes how numbers are shown, never how they are computed.
- **Prefer styling the native controls** (a `<select>` with `appearance: none` and a Lucide chevron, the number and
  date inputs) over replacing them: they keep the keyboard, the screen readers and the tests' `selectOption`. A custom
  widget only where the native one cannot do the job, with the ARIA pattern it needs.
- Before a round ends: `ux-audit` at 1280 and 960 (profile rule 2), screenshots of the changed screens at 1440 × 900 in
  Dark and Light, looked at before the demo.

## The review (2026-12-01)

The app was run offline on the E2E fixtures and every screen captured at 1440 × 900 (Dark and Light) and 1024 wide:
the chart, each of the 11 sidebar tabs, the dialogs, the learn drawer, the four planner tabs, the five research tabs,
a backtest with its results and a replay. Review 3's V6 covered accessibility and contrast. This review covers the
look and what is missing.

| # | Area | What was seen |
|---|---|---|
| F1 | Shell | No identity: no logo or name anywhere. The view switch (Research, Planner) sits among the chart tools, and on the Planner and Research views the chart's own tools (intervals, Indicators, Structure, Replay) stay in the bar although they do nothing there. |
| F2 | Right rail | 15 icon-only buttons in one column with no groups; what each holds is found only by hovering. |
| F3 | Side panels | Regime, Forecast, Risk, Volatility and Trade plan open on paragraphs and tables; no headline answer (Regime: two paragraphs and four tables before any verdict). |
| F4 | Empty and loading states | Statistics: one line "Draw a range with the Statistics tool…", no button that picks the tool. Forecast: "Computing the forecast…" as text, no skeleton. The planner's result side is blank before a run; an error ("SPY has no data before 2021-02-22: start the plan later") sits far from the field it concerns, with no one-click fix. |
| F5 | Forms | 47 files use a plain `<select>`, 7 a native date input. Amounts show no thousands separator (`1000000`) and no unit inside the field. The existing `DatePicker` is a calendar of trading days (Go to date), not a general date field. |
| F6 | Backtest results | The strategy's equity line is nearly flat against buy and hold's scale; the red drawdown block dominates the panel; the headline numbers (net profit, Sharpe, max drawdown) are a plain table in the sidebar, away from the chart. |
| F7 | Research | Every tab uses about half the window. Rotation is drawn in grey only: no colour per sector, no tint per quadrant. The correlation matrix is tiny. |
| F8 | Learn drawer | Opens over the chart and hides its price scale; the chart does not narrow. |
| F9 | Indicators dialog | One long flat list: no categories column, favourites, recently used, one-line description or preview. |
| F10 | Typography | Nearly everything is 12–14 px and panel titles are body size: no headline tier for the numbers that matter. |

Strong already, to keep: the chart shell and its toolbars, the watchlist with sparklines and the day's-change heatmap,
the returns-by-sector heat table, the price flash, the six themes and accents, the command palette.

## Ideas (from the review)

1. **Market overview**: index tiles, a sector treemap (size by weight, colour by return) on the E0 universe, top
   movers, a breadth gauge, the Bank of Israel macro values (exist), upcoming dividends and splits from the corporate
   actions (exist); later the news count (E9).
2. **Verdict cards**: each analysis panel opens on one headline (a badge such as "Random · calm", a percentile gauge
   for volatility), the detail folded under it.
3. **A KPI strip over the backtest results**: large numbers set against buy and hold; a log scale chosen by itself
   when the two lines are far apart; a calendar heatmap of daily returns.
4. **An animated rotation graph**: a time slider that plays each sector's trail through the quadrants; one fixed
   colour per sector across the whole app.
5. **Alerts**: the button exists and is disabled ("coming in a later phase"); price and indicator alerts with a toast
   and a browser notification. A step toward the agent (P5).
6. **Several charts at once**: 2 or 4 charts with a synchronised crosshair and time range.
7. **What's new**: a small note after each update (the shortcut's `update.ps1` pulls new rounds often) naming what the
   last rounds added.
8. **Identity and small touches**: a logo and favicon; a compact or comfortable density switch.

## Open questions for the user

The answers go in a table here, as in the other plans. Until answered, the recommendation is the working default.

| # | Question | Recommendation | Asked before |
|---|---|---|---|
| Q1 | Keep the chart dense and TradingView-like and modernise the panels, Research and Planner; or a "dashboard" look across the app? | Keep the chart as it is, modernise the rest (fits `.ux-profile.md`) | G0 |
| Q2 | Build the market overview; as the opening screen or a fourth view? | A fourth view, "Markets"; the opening screen stays the chart | G1 (the switch leaves room for it), G5 |
| Q3 | Alerts and several charts (G8, G9): in Phase G, or after P5? | In Phase G, last | G8 |
| Q4 | Phase G against Phase E's remaining rounds (E5–E10): before, after, or alternating? | The user's call; G0 and G1 first was asked for on 2026-12-01 | — |
| Q5 | Mock-ups to choose from before code, per round? | Screenshots of two options for each new element in the round's plan | each round |
| Q6 | G0: a headline tier in the type scale (e.g. 16 and 20 px, weight 600) for panel titles and key numbers: a change to `.ux-profile.md` | Yes | G0 |

### The user's answers (2026-12-01, before G0 and G1)

| Question | Answer |
|---|---|
| Q1: the look | The chart stays as it is; the panels, Research and Planner are modernised |
| Q2: the market overview | A fourth view, "Markets"; the opening screen stays the chart |
| Q5: mock-ups | Yes: two options for each new element, before code |
| Q6: a headline tier | 16 and 20 px, weight 600 (`.ux-profile.md` updated) |
| The controls (mock-up 4) | A: filled, no border until hover or focus; with a unit, the number right-aligned and the unit after it |
| The panel title (mock-up 3) | A: the panel's title 16 px / 600; the key number 20 px, the secondary ones 16 px |
| The shell (mock-ups 1 and 2) | 1A + 2A: the mark with the name ChartLab and a segmented switch; the rail keeps its 46 px with a line between groups and the group's name in the tooltip |
| Empty states and sectors (mock-ups 5 and 6) | 5A + 6A: a centred empty state with a skeleton of rows; a coloured dot beside a sector's name |
| Number fields with separators | In both shared components (`NumberField` and the planner's fields) |
| Keyboard shortcuts for the views | None of their own: commands in the `Ctrl+K` palette ("Go to research", "Go to planner") |
| The learn drawer below 1100 px | It stays over the chart, as before |
| The sector palette | Only where a sector is already drawn (Research's returns and rotation); G4 extends it |
| Markets in the switch before G5 | Shown, disabled ("coming in G5") |
| Alerts and Calendar in the rail | Their own last group |
| The top bar off the chart | Every chart control leaves it (recommended) |

One deviation from the plan, from measurement: the switch's words fold below 1440 px, not 1280 (the full chart bar
needs 1606 px; ADR 0073 lists every step).

## Rounds

| Round | What | Size | Needs | Recommended model (effort) | Economical model (effort) | What the economical one risks |
|---|---|---|---|---|---|---|
| G0 | Foundations: type tier, styled native controls, a date field, number fields with separators and units, a sector colour palette, empty-state and skeleton components | M | — | Opus 5.5 (high) | Sonnet 5.5 (high) | Touches many files at once; missed tests that depend on a control's markup |
| G1 | The shell: identity, a view switch, the chart's tools only on the chart, the right rail in labelled groups, the learn drawer narrows the chart | M | G0 | Opus 5.5 (high) | Sonnet 5.5 (high) | Layout and focus order across every view; E2E selectors |
| G2 | Verdict cards for Regime, Forecast, Risk, Volatility and Trade plan | M | G0 | Opus 5.5 (high) | Sonnet 5.5 (high) | A headline that says more than the statistics allow |
| G3 | Backtest results: KPI strip, equity and drawdown redrawn, a calendar heatmap of returns | M | G0 | Opus 5.5 (high) | Sonnet 5.5 (high) | Numbers shown with the wrong base or sign; must not change a result |
| G4 | Research at full width: colour per sector, quadrant tints, an animated rotation trail, a larger correlation heatmap, a sector treemap | M | G0 | Opus 5.5 (xhigh) | Opus 5.5 (high) | The treemap layout (squarified) and the animation's reduced-motion fallback |
| G5 | Market overview, a fourth view | L | G4 | Opus 5.5 (xhigh) | Opus 5.5 (high) | A new endpoint that gathers data already served; offline and cache behaviour |
| G6 | Planner: result cards, an error beside its field with a one-click fix, the result side never blank | M | G0 | Opus 5.5 (high) | Sonnet 5.5 (high) | The planner's many forms; its numbers must stay as they are |
| G7 | Indicators dialog: categories, favourites, recently used, a one-line description, a small preview | S | G0 | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | Little: the list and the registry exist |
| G8 | Alerts: price and indicator conditions, a toast and a browser notification, a list to manage them | L | — | Opus 5.5 (xhigh) | Opus 5.5 (high) | Checking conditions on live and cached bars without lookahead or duplicate firing |
| G9 | Several charts at once (2 or 4), synchronised crosshair and range | L | G1 | Opus 5.5 (xhigh) | Opus 5.5 (high) | Several `ChartEngine` instances, their stores and the layout file |

G0 and G1 in one session (the user's request, 2026-12-01): Opus 5.5 at high effort.

### G0 — Foundations (done 2026-12-01, ADR 0073)

- A headline tier in `tokens.css` (after Q6) and its use for panel titles and key numbers; `.ux-profile.md` updated.
- The native `<select>`, number and date inputs styled from tokens in one place (`global.css` or a shared CSS module),
  so all 47 selects and 7 date inputs change without touching their logic.
- `NumberField`: thousands separators while not editing, an optional unit inside the field (₪, %, $).
- A sector colour palette (11 sectors, Tel Aviv, the market) as tokens, checked for contrast on every theme and for
  colour-vision separation (the way `--color-series-*` were); used wherever a sector is drawn.
- `EmptyState` (icon, one line, an action button) and `Skeleton` (rows or a block), with the loader rules of
  `.ux-profile.md` (none under 100 ms; `[data-late]` exists from V6-9).
- Out of scope: new views, the panels' content (G2), the shell (G1).

### G1 — The shell (done 2026-12-01, ADR 0073)

- A small ChartLab wordmark and icon (original, Lucide-style; no TradingView look) and a favicon.
- A view switch (Chart, Research, Planner; room for Markets in G5) at the start of the top bar, as a segmented control
  with `role="tablist"` or buttons with `aria-pressed`, keyboard shortcuts kept.
- On Research and Planner the chart-only controls leave the bar (intervals, chart type, Indicators, Structure,
  Alert, Replay, undo and redo of the chart).
- The right rail in labelled groups with separators (e.g. Market: watchlist, data window, object tree; Analysis:
  statistics, forecast, volatility, regime, risk, trade plan; Strategy; Data: quality, gaps; Learn), tooltips with
  their shortcut.
- The learn drawer narrows the chart instead of covering its price scale (F8).
- Out of scope: Markets itself (G5), multi-chart (G9).

### G2 to G9

Scope as in the table and the ideas above; each round's session writes its detailed scope here first, with the
user's answers.

G2, G3 and G7 ran in one session (2026-12-01), in that order, at the user's request. The questions were asked
together before any code, with two mock-ups at 1440 × 900 for each new element (built on the real components and
tokens, on the E2E fixtures); the answers are below.

#### The user's answers (2026-12-01, before G2, G3 and G7)

| Question | Answer |
|---|---|
| G2-1: the verdict card | A: a status badge naming the verdict (bordered, no fill), the key number at 20 px, a caption and two or three secondary numbers; `.ux-profile.md` gains a line allowing a status badge at the head of a card |
| G2-2: the volatility gauge | A: a horizontal 0–100 bar with a mark at the rank and the squeeze zone shaded |
| G2: the fold | Closed at first; each panel remembers whether its details are open |
| G2: the headline rules | Approved as written below |
| G3-1: the KPI strip | B: one strip, net profit at 20 px, the other four at 16 px, each with buy-and-hold under it |
| G3-2: the equity | A: one chart, a log scale chosen by a stated rule, with an Auto / Linear / Log selector |
| G3-3: the drawdown | A: a thin strip (about 18 % of the height), the strategy's drawdown lightly filled, buy-and-hold's as a line |
| G3-4: the calendar | A: a row of weeks per year (a column a week, a row a weekday), for runs of up to two years |
| G3: the Strategy tab's metrics table | Stays as it is |
| G7-1: the dialog | A: three columns (categories with counts, the list, a preview with the description, inputs, Add and Learn) |
| G7-2: the preview | A: a small live chart of the indicator on the chart's last 120 bars, default inputs, SVG |
| G7: the registry | Both: a `category_label` field in the API, and `opening_range` marked intraday only |

#### G2 — Verdict cards (ADR 0074)

- Regime, Forecast, Risk, Volatility and Trade plan each open on a card; everything shown before is folded under
  it (`<details>`), nothing removed. The card lives in the `*Panel` component (the `*Details` components are also
  the learn pages' widgets and stay as they are).
- **The headline rules** (one pure function per panel, from the response to the card; one test per branch):
  - **Regime:** the first word from `label` (the bootstrap test at 5 %): Trending, Random, Mean-reverting; the
    second from `highVolatility`: calm or wild, none when it is null. The key number is the bootstrap p with the
    window's bars. Random reads "No evidence of memory at 5 %", never "no memory". When `tint` (the 2.49 test of
    the chart's tint) differs from `label`, a line says so.
  - **Forecast:** the key number is the median close at the horizon picked, with its 80 % range and P(up). The
    badge is the pinball loss against the naive forecast at that horizon, out of sample, with n, always "not
    tested" (the response holds no significance test); nothing says "edge".
  - **Risk:** the key number is the VaR of filtered historical simulation (the row highlighted before) for the
    side, horizon and level picked; ES second, and in money with a position. The badge reads "Backtest:
    rejected" when any of the three p-values is below 0.05, else "not rejected" (never "passes"); the backtests
    are of the next bar only, so on a week or a month it reads "Backtested on the next bar only".
  - **Volatility:** the key number is the main horizon's volatility with its 95 % interval, and a gauge of its
    rank with the squeeze threshold. The badge is "In a squeeze" or the rank; the expansion's evidence (more
    likely, less likely, no evidence either way) as it was. `realized_unavailable`: the message, no number and no
    gauge.
  - **Trade plan:** the key number is the expected R, with the count of past paths and "no interval on the
    mean"; target first with the range of the order inside a bar (not a confidence interval); "no edge" when
    Kelly is not positive.
- **Replay:** the card is built from the response at the cursor; no placeholder may show a later origin.
- Loading uses G0's `Skeleton`; E6's selectors and its message without a number stay.

#### G3 — Backtest results (ADR 0075)

- A KPI strip over every run tab (Overview, Performance, Trades, Calendar): net profit, net annual return,
  Sharpe, max drawdown, trades, each against buy-and-hold, formatted by `MetricsTable`'s own functions (a test
  checks the strings are equal). No new number (no "strategy minus buy-and-hold").
- The equity: one chart; **log when both curves are positive and, on a linear axis, the strategy's own range
  would fill less than a quarter of the plot's height**; an Auto / Linear / Log selector says which and why.
- The drawdown: a thin strip under it, the strategy's filled lightly, buy-and-hold's as a line.
- The Monthly tab becomes Calendar: the months as before, and the days when the run has at most 504 sessions (two
  years). A day's return is its last equity against the day before's last (the capital for the first), the rule
  of the engine's `_by_period`; an intraday bar's day is the exchange's date, as `row_days`. A test checks that the
  days compound to the engine's month.
- Proof: the backtest responses and the panel's text on every run tab and the Strategy tab were captured before
  the change and compared after.
- A replay's cut keeps only an earlier cut while the next loads (it kept any).
- Kept: the Symbols, Portfolio, Sectors and Screener tabs, the measured-spread note, E6's note, the sidebar table.

#### The date field (ADR 0079, added mid-session at the user's request, before G7)

The user asked (2026-12-01) for every date in day / month / year order and for a date field that can be typed or
picked from a small calendar. Answers:

| Question | Answer |
|---|---|
| When | Now, before G7 |
| The field | Typing (DD/MM/YYYY) plus a calendar button |
| Moving between years | A month select and a year select in the calendar |
| Which dates | Trading days on the fields that read data; every day on the Planner's; dates shown as text too |

- **One field** (`DateField`) for every date input: a text box in DD/MM/YYYY (the slashes added while typing; D/M,
  dots and dashes accepted, and a pasted ISO date) and a button that opens the app's `DatePicker` with its month and year
  selects. The calendar offers only the possible days between the field's minimum and maximum: the symbol's trading
  days (its daily bars) on the Strategy tab's From / To and the shuffle's range, weekdays on the synthetic symbol's
  first date (its generator's days), every day on the Planner. A typed date that is not a date, is out of range or
  is not offered is an error beside the field, on blur or Enter, and is not taken.
- **Shown dates** written as `YYYY-MM-DD` (tables, tooltips, titles, the backend's sentences and error messages)
  become DD/MM/YYYY where they are shown (`datesIn`); dates written in words ("Mon 24 Dec 2001") stay. What is sent to
  the backend, and what the frontend compares, stays ISO; no number changes.
- This replaces the native `<input type="date">`, whose order follows the browser's locale (MM/DD/YYYY here): an
  exception to "native controls are styled, not replaced", made by the user.

#### G7 — The indicators dialog (ADR 0076)

- Three columns: All, Favourites, Recently used and the registry's categories with their counts; the list (name,
  short name, the one-line description, an "Intraday only" tag, a star); the preview of the highlighted
  indicator (a small live chart on the chart's last 120 bars with default inputs, the description, the inputs,
  Add and Learn).
- The keyboard as before: "/" opens, typing filters, the arrows move, Enter adds; F marks a favourite.
  Favourites and the last six added are kept between visits.
- The categories come from the registry (`category_label`, a new API field; no list in the frontend); all 41
  indicators appear; `opening_range` is marked intraday only (no number changes).

#### The user's answers (2026-12-01, before G6 and G4)

G6 and G4 run in one session, G6 first and closed in full before G4. The questions were asked together before any
code, with two static mock-ups at 1440 × 900 for each new element (on `tokens.css`, illustrative data).

| Question | Answer |
|---|---|
| G6-1: the result side before a run | B: a short guide to the tab (what it answers, three steps) with a Run button |
| G6-2: an input error | A: under its field (the field framed in the down colour), the fix button beside the message; the result side keeps a short line with a link to the field |
| G6-3: the result cards (Market, Apartment) | A: one headline (the net value on the sell day) with three secondary numbers, then three groups: Money, Costs, Returns. Compare stays factual |
| G6-4: which errors get a fix button | Only the date errors with one answer (no data before or after a date; a series published until a date): the button moves the date there and does not run |
| G4-1: the rotation tab | A: the graph large on the left, the table on the right, the player under the graph; a click on a row or a dot follows one sector |
| G4-2: the correlation matrix | A: the full matrix in large cells with a diverging scale and its legend; the picked pair over time beside it |
| G4-3: where the sector treemap lives | A: a new Research tab, "Map", at full width |
| G4-4: the treemap's tile size | Equal tiles (the universe has no weights); the colour is the return |
| G7 (open): the "Intraday only" tag | Muted text, no border (fits `.ux-profile.md` as it is) |

#### The user's answers (2026-12-01, before G5)

The user asked for most of the plan's seven elements, not all, and for every question to be asked before any code.

| Question | Answer |
|---|---|
| G5-1: the elements | The index tiles, the sector map and the movers always; with them breadth, today's news and the Bank of Israel's macro values. Upcoming dividends and splits are left out |
| G5-2: the index tiles | The US and Israeli indexes: SPX, NDX, DJI, VIX, TA35, TA125 |
| G5-3: the map's tiles | Equal tiles, as in G4 |
| G5-4: refresh | Live in market hours: US stocks and ETFs from the IEX stream (as the watchlist), the rest from the cache every minute |
| G5-5: the layout | The index tiles on top; the map large on the left, a column beside it (movers, breadth, news, macro); stacked below 1100 px |
| G5-6: the period | The day by default; one Period select (1D, then 1W to 3Y) that the map and the movers follow |
| G5-7: the movers | Up, down and unusual volume, five each |
| G5-8: the US index tiles | The index (from the cache, delayed), with its ETF live on a small line under it (SPY, QQQ, DIA) |
| G5-9: the movers' markets | A US / Tel Aviv switch (US first): each market ranked on its own, so a part day is never set against a full one |
| G5-10: the macro values | The Bank of Israel rate, the yearly inflation (the CPI over 12 months) and the official dollar rate, each with its date and its change from the value before |
| G5-11: a market-status line | No |
| G5-12: a click on a tile, a mover or a news row | Opens the chart (a news row with its News tab; a sector title opens Research) |

#### G6 — Planner results

- The fix comes from the backend as data, not from the message's text: a date error carries `field` (the input) and
  `fix` (an ISO date, when there is one) in its problem body (ADR 0081); the frontend maps the field to the input and
  shows the date as DD/MM/YYYY.
- No number changes: each tab's response and result text with AAPL from 2015 are kept before the round and compared
  after it.
- The "Recurring from" date field's calendar button no longer wraps onto its own line.

#### G4 — Research at full width (ADR 0083)

- Every tab uses the full width. Rotation: a tint per quadrant (tokens), each sector's colour, a player (a slider
  over the trail's positions and a Play button) that starts only on a click, never loops, moves only by transform
  and opacity and jumps without animation under reduced motion; the existing endpoint serves it (no backend change).
- Correlation: larger cells, a diverging scale on the up and down colours, its legend.
- Map: a squarified treemap (in-house, tested, no new dependency) of the sectors, coloured by the return over a
  chosen period, with the survivorship note; reusable for G5's market overview.

#### G5 — Market overview (ADR 0084)

- A fourth view of what is already served: `/api/markets/overview` reads the cache with `/sectors`' reader and
  functions (no new number but the volume ratio), `/api/markets/macro` stands apart (it may refresh from the
  network). The live prices are merged by the page, by the watchlist's rule.
- Each market (US, Tel Aviv) is ranked and counted on its own day, the day most of its stocks have; one stock ahead
  does not move it. A bar's date and a live trade's session are kept apart.
- The shared treemap moved to `research/SectorTreemap.tsx`; Research's Map is unchanged (compared before and after).
- With four views the chart's fullscreen button leaves the top bar below 1100 px (F11 remains).

#### G8 — Alerts (ADR 0082)

The user asked (2026-12-01) to take the recommended option for every open question; the answers taken:

| Question | Answer taken |
|---|---|
| Where the conditions are checked | On the server, by one thread while ChartLab runs (any tab, or none); not in the browser |
| What can be watched | The price crossing a level (crossing, up, down), or one of the chart's indicators against a value, the close or another indicator (crosses above or below, greater or less than) |
| When an indicator alert is checked | At each closed bar of the chart's interval and series; never a forming bar, never history |
| How often it fires | Only once (then paused) or Every time (a price alert at most once a minute) |
| How the page learns of a firing | A poll every 5 s (no SSE); a toast, and a browser notification while the page is hidden, asked for by a button |
| Where they are managed | An Alerts tab in the rail's Market group: pause, resume, delete with undo, the log of firings |
| Price source | A US stock's or ETF's live trades (A3) only; anything else its newest 1m close |

- **Create alert** opens from the top bar's Alert button, Alt+A and the command palette, prefilled with the last
  close or the indicator's last value; a chart under a minute offers price alerts only.
- At most 100 alerts and two indicators an alert; the last 200 firings are kept.

#### The user's answers (2026-12-02, before G9)

Asked before any code, with two mock-ups at 1440 × 900 for each new element (on the real components and tokens,
on the E2E fixtures). The two questions left unanswered took the recommended option, as the user asked.

| Question | Answer |
|---|---|
| G9-1: the layout picker | 1A: one button in the top bar, next to the Layout menu; its menu holds the four grids and the four sync toggles. The view switch's words fold one step earlier, and below 1000 px the Shortcuts button leaves the bar (`?` remains). Commands in Ctrl+K too |
| G9: the grids | 1, 2 side by side, 2 stacked, 4 (2 × 2) |
| G9: the sync toggles | Crosshair and Time range on, Symbol and Interval off. Time range covers scrolling, zoom, the range buttons and Go to date. Drawings follow the symbol as today (every chart of a symbol shows its drawings), no toggle |
| G9-2: the active chart | 2A: a 1 px accent frame around it, 1 px border lines between the charts. Picked by a click or the keyboard focus inside a chart, or Alt+1 to Alt+4. The top bar, the rail's panels, Create alert, replay, undo/redo, hotkeys and the palette act on it |
| G9: what each chart has | Symbol, interval, chart type, scale (% / log / auto), ADJ / ETH / SPR, Compare, indicators with their settings and pane heights, the visible range. Global: settings, theme, drawings (by symbol), the Structure toggles. Gaps and news marks on every chart; the forecast, signals and Strategy trades on the active chart only (their tabs read it) |
| G9: replay | All charts on one cursor: the active chart drives it, every chart shows only the bars closed by then (a daily bar appears once the hourly chart passed the end of its day). The active chart and the grid are locked meanwhile, as the interval is today |
| G9: the crosshair across intervals and sessions | The first bar of the other chart overlapping the time span of the bar under the pointer (a daily bar → that day's first hour); when that market was closed, the last bar before it (as of). The other charts show the vertical line only, and their legends that bar |
| G9: the time range across intervals | The same time span: every chart shows from the same date to the same date. A chart that cannot hold that many bars keeps its right edge at the same time and zooms out as far as it can |
| G9: switching grids | Hidden charts are kept in the layout file and come back as they were. A chart opened for the first time copies the active chart's symbol, interval and chart type, without indicators |
| G9: a narrow window (960 px) | 3A (recommended, unanswered): the grid stays as picked; each legend keeps to its pane's width |
| G9: performance and the live feed | Recommended, unanswered: every chart is live; the shown charts' symbols come first in the stream (the active one at its head), then the watchlist |

#### G9 — Several charts (ADR 0085)

- The active chart stays in the chart and indicator stores, so everything that acts on "the chart" acts on it
  unchanged; the workspace store keeps the grid, the syncs and the other charts, and a click swaps one in, with its
  own undo history. One chart is the old DOM and behaviour.
- The crosshair is led by the chart under the pointer, the time span by the active chart (another one only while a
  wheel or a drag moves it); a chart shares its span only once its new bars took the shared one, so switching one
  chart's interval moves none of the others.
- The time mapping is `chart/syncTime.ts`: a bar covers [start, end), a daily bar from its exchange's midnight; the
  room right of the last bar is kept in bars, not time.
- Replay: the other charts show their bars closed by the end of the active chart's cursor bar.
- Layouts are schema v2 (every chart, the grid, the active chart, the syncs); a v1 file opens as one chart. A hidden
  chart keeps its view, and one whose symbol was deleted is dropped from the file.
- The top bar: below 1120 px (not 1000 px as first planned: measured, the grid button's 34 px overflow the chart's
  bar from 960 to 1112 px) the Shortcuts button leaves it (`?` and the palette remain). The view switch's words fold
  as before (not needed).

---

## Phase ER — Appearance and backgrounds (planned 2026-12-22)

- Status: **done (2026-12-23), the demo waiting for the user.** ER0 done (2026-12-22, ADR 0220); ER1 done (2026-12-22, ADR 0223); ER2 done (2026-12-22, ADR 0226); ER3 done (2026-12-22, ADR 0229); ER4 done (2026-12-22, ADR 0231); ER5 done (2026-12-22, ADR 0235); ER6 done (2026-12-23, ADR 0239); ER7 done (2026-12-23, ADR 0241): the review, with the look matrix before and after, is [ER_REVIEW.md](ER_REVIEW.md). Asked for by the user on 2026-12-22: a broad UX/UI review of
  how the app looks and of its backgrounds, with fixes and additions. The user named the phase ER and asked for its
  rounds and a model for each to be written here.
- Rounds: ER0 to ER7; sizes and models in [ER: rounds](#er-rounds). One round per session unless the user decides
  otherwise. ER0 comes first (the profile it fixes is what every UI skill reads); ER1, ER3 and ER4 in any order
  after it; ER2 and ER5 after ER1; ER6 only if Q1 or Q3 is answered yes; ER7 last.
- The open questions are under [ER: open questions](#er-open-questions-for-the-user). Each round asks its own before
  implementing; until answered, the recommendation is the working default.

### ER: goal

Phase G modernised the chrome. Since then the look has grown (ten views, eight chart backgrounds, six themes, a grid
of four charts) with no pass over it as a whole. Phase ER fixes what the review found wrong in the backgrounds and
the themes, makes the choice of a background visible before it is made, tells the user where they are on the pages
outside the view switch, and adds a few looks worth having. The chart stays the hero.

### ER: constraints (every round)

- **`.ux-profile.md` stays the contract**, once ER0 brings it up to date. A round that needs to change it (ER6) does
  so only after the user's answer.
- **Backgrounds stay behind the chart canvas** (ADR 0015), dimmed or under about 12 % opacity, nothing from the banned
  list. `CLAUDE.md` §7 holds: what follows the time axis is a primitive, what lies beneath is the DOM
  `ChartBackdrop`; only `frontend/src/chart/` imports `lightweight-charts`.
- **Colours only from `styles/tokens.css`.** `styles/tokens.test.ts` checks every new preset and accent (text 4.5:1,
  marks 3:1, the colour-vision separation of the sector palette and of the gain/loss pairs); `e2e/a11y.spec.ts` stays
  green.
- **No numeric result changes:** no indicator, golden model or backend calculation is touched.
- **The settings document:** a new value (a background, a theme, an accent) goes into `backend/app/models/settings.py`
  and `frontend/src/api/schema.ts` (`scripts/gen-api`) and every saved document still reads; `SCHEMA_VERSION` moves
  only if a field is renamed or changes meaning. A layout field (ER5) keeps old layout files opening.
- **Two mock-ups for each new visible element** (the gallery, the page chip, Today's fold, each new preset) in the
  round's plan, before code, as in Phase G (its Q5).
- **The guide follows the UI** (`docs/guide`, `controls.json`, `scripts/guide-shots`). The demo goes into
  `frontend/e2e/demo-er.spec.ts` (OP3, ADR 0210); at most five steps for the eye in `HANDOFF.md`.
- Before a round ends: `ux-audit` at 1280 and 960 px, and ER0's look matrix (every theme and background at
  1440 × 900) looked at before and after the round.

### ER: the review (2026-12-22)

**How:** the app run offline on the E2E fixtures at 1440 × 900: every view (10); every theme on the chart and on
Markets (6); every background on Dark and on Light, Paper or Amber (8, the image with a test picture); the grid of
four charts; the Market pulse on a 5 % fall. **Not judged:** the motion of the three animated backgrounds (stills
only), and how full the pages look on real data (the fixtures hold about six symbols and an empty ledger).

**Strong, to keep:** the tokens hold on every theme and page; the Market pulse (clear on a 5 % fall, quiet on a
small move, pink on Light); Topo and Image on the dark and light themes (Dim 0.85 keeps the bars readable); the 1 px
accent frame of the active chart in a grid.

| # | Severity | What was seen | Where |
|---|---|---|---|
| ER-F1 | medium | The Ticker background is drawn at 86 % of the chart's height: it runs over the volume bars and on under the price scale's labels (its text crosses "560.00"). In a grid each chart draws its own tape | `components/AnimatedBackdrop.tsx:117` |
| ER-F2 | medium | Gradient (the accent at 9 %) and Candles (alpha 0.1) are barely visible on the dark themes: picking them looks as if nothing happened. Ghost is the strongest and reads as an area series, but it is the whole weekly history stretched to the chart's width (`preserveAspectRatio="none"`), not on its time axis | `components/ChartBackdrop.module.css:14`, `components/AnimatedBackdrop.tsx:90`, `components/ChartBackdrop.tsx` |
| ER-F3 | low–medium | Settings › Appearance › Chart background is a `<select>` of eight words, while themes and accents have swatches: Topo, Ghost and Aurora cannot be told apart before one is picked | `components/AppearanceSettings.tsx:272` |
| ER-F4 | medium | Today, Calendar, Screener, Watch board and Portfolio open from the rail, which is inert under a page, and their rail buttons have no pressed state. On these pages nothing in the top bar is current: only the page's title says where the user is, and another page is reached through the chart or `Ctrl+K` | `components/ViewSwitch.tsx:6`, `components/Rail.tsx:130`, `App.tsx` (the rail under `inert`) |
| ER-F5 | low | Amber terminal and Paper keep the blue accent: links, the selected tab and the current view are blue on amber, and the selected watchlist row is blue on cream. A theme has no accent of its own | `styles/tokens.css` (`[data-accent]`) |
| ER-F6 | medium | Today shows eight cards of equal weight whatever they hold (six said "Nothing new" on the fixtures), so what is new does not stand out. The empty states of Watch board and Portfolio sit at the top of an empty page, while G0 chose a centred state with a skeleton of rows (5A). Sectors looked half empty: to check on real data | `frontend/src/today`, `frontend/src/board`, `frontend/src/portfolio` |
| ER-F7 | low (high value) | `.ux-profile.md` lags `tokens.css`: "nothing below 12 px" (the caption is 11 px), `--font-size-xl` (now `--text-title`, ADR 0112), fields filled with `--color-surface-raised` (now `--color-field`), text sizes "110 or 125 %" (now 90 to 140 %), the font fixed (a setting since ADR 0123) | `.ux-profile.md:21-26`, `styles/tokens.css:112,120` |
| ER-F8 | low | The selected state has two looks: the segmented control adds a 1 px accent frame (Markets' Movers, Sectors' Total return); the view switch, the intervals, Settings' sections and the watchlist row are filled only | `components/SegmentedControl.module.css` |

The ideas the review proposed (A1 to A7) are placed in the rounds below: A1 procedural backgrounds and A2 Regime as
a background (ER2), A4 Follow Windows and A5 two more presets (ER3), A3 the replay watermark, A6 a background per
chart and A7 a snapshot with its background (ER5).

### ER: rounds

Models: Opus 5.6 and Sonnet 5.6 are the newest; if 5.6 is not offered, 5.5 at the same effort.

| Round | What | Size | Needs | Recommended model (effort) | Economical model (effort) | What the economical one risks |
|---|---|---|---|---|---|---|
| ER0 | Groundwork: `.ux-profile.md` up to date, one selected state, the look matrix spec | S | — | Sonnet 5.6 (high) | Sonnet 5.6 (medium) | A module's own rule left with the old selected look; a profile line that still holds an old value |
| ER1 | The chart's backgrounds fixed: the ticker's band and clip and one tape per grid; Gradient and Candles to the cap; Ghost softened | M | ER0 | Opus 5.6 (high) | Sonnet 5.6 (high) | The tape's geometry when panes, the price scale or the grid change; today's quotes shown in a replay |
| ER2 | A gallery of thumbnails with a preview; dots, blueprint, grain and hatch; Regime as a background | M | ER1 | Opus 5.6 (high) | Sonnet 5.6 (high) | A preview that is saved into the settings document; the Regime tint drawn twice when the indicator is on the chart too |
| ER3 | Themes: the theme's own accent, Follow Windows, High contrast, True black | M | ER0 | Opus 5.6 (high) | Sonnet 5.6 (high) | A preset failing a contrast or colour-vision pair in a corner (the sector palette, the breakeven map, a heatmap tile); the chart not repainted on a system switch |
| ER4 | Where am I: the pressed rail page and a page chip; Today's fold; the pages' empty states; the check on real data | M | ER0 | Opus 5.6 (high) | Sonnet 5.6 (high) | The top bar's measured folding steps (1606 px in full) and the shell's E2E; the new chip's guide entry |
| ER5 | The replay watermark, a background per chart in the layout, a snapshot with its background | M | ER1 | Opus 5.6 (high) | Sonnet 5.6 (high) | Old layout files without the field; a blurred DOM image composited under the canvas into the PNG |
| ER6 | Only if Q1 or Q3 is yes: a background behind Today and Markets; Amber terminal's own mode | S–M | Q1 or Q3 | Opus 5.6 (high) | Sonnet 5.6 (high) | A background leaking behind a table or a form; gain and loss colours that stop reading as up and down |
| ER7 | The close: the guide checked, the demo complete, a review of the phase with the matrix before and after | S | all | Sonnet 5.6 (high) | Sonnet 5.6 (medium) | A guide line that lags its screen |

#### ER0 — Groundwork (ER-F7, ER-F8)

- `.ux-profile.md` brought up to date with `tokens.css` and ADRs 0112 and 0123: the type roles, the caption's 11 px,
  the field fill, the text sizes, the fonts, the density and focus settings; the backgrounds' rule restated.
- One selected state across the app, from two mock-ups (Q7).
- A spec run by hand, like `guide-shots`: every theme with every background on the chart, and every view in Dark and
  Light, at 1440 × 900, into `data/look-matrix/` (not in git), for each later round's before and after.

#### ER1 — The chart's backgrounds fixed (ER-F1, ER-F2)

- **Ticker:** clipped to the plot area (the price scale's width from `ChartEngine`), drawn in a band with no bars or
  volume, one tape on the active chart of a grid; still hidden in a replay.
- **Gradient and Candles** brought up to the 12 % cap; the candles larger rather than stronger (Q2).
- **Ghost** softened (lower contrast, a slight blur) and described in Settings as decorative: the whole history, not
  on the time axis (Q8).
- E2E: the tape never enters the price scale or the volume band, at 960 and 1440 px, with one chart and with four.

#### ER2 — A gallery of backgrounds, and new ones (ER-F3; A1, A2)

- **Chart background as a grid of thumbnails**, drawn by the same CSS and SVG as the backdrop; the image's Dim, Blur
  and picture beside its tile. A click applies it (no hover preview: the user's answer before ER2).
- **Four static backgrounds**, with no files or licences: dots, a blueprint grid, a fine grain and a diagonal hatch,
  tinted by the theme.
- **Regime:** the regime indicator's background tint (the existing `chart/backgroundLayer.ts`), in one click from
  Settings (Q6).

#### ER3 — Themes (ER-F5; A4, A5)

- **Accent "Theme's own":** amber on Amber terminal, a warm accent on Paper, blue on the others (Q5).
- **Follow Windows:** the light or the dark family by the system's `prefers-color-scheme`, each with the preset the
  user picks for it (e.g. Midnight at night, Paper by day); the sun/moon button still switches by hand.
- **Two presets:** High contrast (text at 7:1) and True black (`#000`, for OLED screens).

#### ER4 — Where am I, and the pages (ER-F4, ER-F6)

- **The open page shown:** a rail page's button pressed while its page is open, and a chip after the view switch
  with the open page's name and a menu of the five pages. The pages stay out of the switch (ADR 0192, Q4); the chip
  folds with the bar's measured steps (ADR 0073, 0115).
- **Today:** the cards with something new first; the empty ones folded into one line ("Nothing new in: …") that
  opens them.
- **The pages' empty states** as G0's 5A: centred in the free area, with a skeleton of rows showing what will appear.
- **On real data** (the user's eye, a step in `HANDOFF.md`): the Sectors and Markets pages at 1440 × 900; a page
  still half empty becomes a finding for ER7.

#### ER5 — The chart's extras (A3, A6, A7)

- In a replay the watermark reads "REPLAY · <the cursor's date>" instead of the symbol and interval.
- A background per chart in a grid, kept in the layout file; a layout without one uses Settings' background.
- A snapshot with its background: an option of the snapshot menu, off by default (ADR 0015 keeps the backdrop out
  of the image).

#### ER6 — Only if Q1 or Q3 is answered yes

- **Q1:** a background behind Today and Markets, under the cards, at most 6 %, never behind a table or a form;
  `.ux-profile.md` amended.
- **Q3:** Amber terminal's own mode: the numbers' font mono everywhere and amber candles (up amber, down dim), a
  switch of its own, off by default.

#### ER7 — The close

- The guide's Appearance and Settings sections read against the screens; `demo-er.spec.ts` complete.
- A short review of the phase: the look matrix before ER0 and after ER6, ER4's real-data findings, what is left.
- **Done (2026-12-23):** [ER_REVIEW.md](ER_REVIEW.md). The answers before ER7: no eye step was done yet, so the
  real-data findings wait for the demo (step 1831); the unticked toggle of ER5 fixed with a column for the tick on
  every row of a menu with a toggle or a choice (of three: record it, that column, an empty box); the before and
  after as small contact sheets in git; the eye steps merged and trimmed (the three look-matrix steps into one, the
  halves a test checks cut, 1782 and 1821 closed by tests).

### ER: open questions for the user

| # | Question | Recommendation | Asked before |
|---|---|---|---|
| Q1 | A background behind pages (Today, Markets)? The profile allows backgrounds only behind the chart | Only Today and Markets, under the cards, at most 6 %; never behind a table or a form | ER6 |
| Q2 | The 12 % cap of the backgrounds: keep it, or raise it for Candles? | Keep it; larger candles instead | ER1 |
| Q3 | An Amber terminal mode: mono numbers everywhere and amber candles (changes how up and down look)? | A switch of its own, off by default | ER6 |
| Q4 | The five rail pages in the view switch? The full bar already needs 1606 px, and ADR 0192 kept Today out | No: a chip with the open page and a menu of the five | ER4 |
| Q5 | "Theme's own" accent as the default (changes Amber terminal and Paper for a user who never picked an accent)? | Yes, the default; an accent picked by hand still wins | ER3 |
| Q6 | Regime as a background: its tint without the indicator in the legend, or by adding the indicator? | Without: the same indicator output and `BackgroundLayer` at its defaults, not in the legend, and skipped while the indicator is on the chart | ER2 |
| Q7 | The selected state: fill only, or fill and a 1 px frame? | Fill only: the frame looks like the focus ring | ER0 |
| Q8 | Ghost: keep it (softened, described as decorative) or drop it from the list? | Keep it, softened | ER1 |

### ER: the user's answers

- **Before ER0 (2026-12-22).** Q7: fill only (option A, the recommendation), chosen from two mock-ups of Markets and
  the top bar in Dark and Light. The look matrix: a spec and its own scripts, `scripts/look-matrix.ps1` / `.sh`
  (the recommendation), so the user can run it on Windows too.
- **Before ER1 (2026-12-22), all four the recommendation.** The tape's band: at the bottom, under the volume. A grid:
  the tape on the active chart only. Q2: keep the 12 % cap, and make the candles larger rather than stronger. Q8: keep
  Ghost, softened and described as decorative.
- **Before ER2 (2026-12-22), all four the recommendation.** The gallery: tiles in groups by kind (layout B, chosen
  from three mock-ups). The preview: the tiles only, a click applies at once, no hover preview (the dialog covers most
  of the chart). Q6: Regime without the legend, on every chart of a grid, skipped while the indicator is on the chart.
  The four patterns at the strength of the mock-up.
- **Before ER3 (2026-12-22), all five the recommendation.** High contrast: dark grey (`#121212`, white text, bright
  borders). True black: all black, the panels too. Paper's own accent: terracotta `#b5532a`. Q5: "Theme's own" the
  default, a saved blue moved to it (schema version 4). Follow Windows: a checkbox and two selects (By day, At night)
  under the swatches, off at first; a swatch or the sun/moon button turns it off.
- **Before ER4 (2026-12-22), all five the recommendation.** The chip: a bordered chip of its own after the view
  switch, with the page's icon and a menu of the five (B), its icon and name at every width. Today: the cards with
  something new, then one line "Nothing new in: …" (A). The rail's pressed state dropped: the rail lies under an open
  page, and the chip does the job. The empty states as G0's 5A on Watch board and Portfolio only (Today's "nothing
  changed" is a caught-up message, not a first step).
- **Before ER5 (2026-12-22), all four the recommendation.** The replay's watermark: one line "REPLAY · <date>" on
  every chart showing the past, also with the watermark off and on small charts (A). A chart's own background: the
  right-click menu's "Background of this chart…" opens a dialog with the gallery and "As in Settings" first (A), in
  the menu with one chart alone too. The snapshot: a checkbox "With the background" in the camera menu, off at first
  and remembered, for Alt+S and the chart's Copy chart image too (A).
- **Before ER6 (2026-12-23), all six the recommendation.** Q1 yes: a checkbox "Behind Today and Markets too" under
  the chart background, off at first, showing Settings' background at half strength (at most 6 %), the still kinds
  only, on Today and Markets only. Q3 yes: a "Terminal mode" checkbox shown under the theme only while Amber terminal
  is the preset (or Follow Windows' At night), off at first, the saved Numbers font and candle colours untouched; in
  the Candles type a rising candle is a bright outline with no fill and a falling one filled dim, the other types by
  brightness only; only the chart goes amber (gains and losses written as numbers keep green and red); and the
  numbers monospace, as Numbers font → Monospace.
