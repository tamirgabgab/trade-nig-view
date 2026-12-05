# Phase UX — Usability and look (plan)

- Status: **planned** (2026-12-04). Asked for by the user on 2026-12-04 after Phase 5 closed: "a UX/UI review so the
  app is comfortable to use; uniform data entry, every field showing its whole value (1,000,000 seen in full, no
  scrolling); visual elements that make it look more beautiful and professional; remove the TradingView logo at the
  chart's bottom left; a broad scan for fixes and improvements, split into rounds, with a model for each."
- Sources: three read-only reviews on the running app (offline E2E data, 1440/1280/1024/800/390 px, dark and light):
  data entry (every field measured with 1,000,000 and 10,000,000 typed), visual design (150 screenshots, a token
  audit) and usability (navigation, the five main tasks, feedback, keyboard, widths). Their notes and screenshots
  stayed in the session's scratchpad; every finding below names its code.
- Rules for every round: no number moves (presentation only); each control added, renamed or removed updates
  `docs/guide` and `controls.json`; the guide's screenshots retaken (`scripts/guide-shots`); the E2E specs of the
  touched screens; the cleanup pipeline (CLAUDE.md §9).

## What already works (keep it)
Opening a symbol and adding an indicator (about 3 actions); undo on chart removals; confirmations that name the
object; the chart's load error with Try again; the Planner Market tab's "Go to the field"; a global focus ring, axe
checks in E2E, reduced motion; colours fully tokenised (0 hex literals in 77 CSS modules); border-first elevation.

## Findings (by area; severity H/M/L, size S/M/L)

### Data entry
- **F-1 H** Every `NumberField` money input is 72 px (`ForecastPanel.module.css:23`): 1,000,000 does not fit and, with
  the commas dropped, a left-aligned field shows "10000" (Risk Position, Trade plan Account, Backtest Capital,
  Sizing, Commission, Agents Capital ×2). Agents' "Amount ₪" escapes only by a local 120 px override.
- **F-2 H** `NumberInput` falls back silently to plain digits when the grouped text does not fit
  (`NumberInput.tsx:30-50`), and is right-aligned only with a unit (`NumberInput.module.css:41-44`).
- **F-3 H** The drawing dialog's Price 1/2 is a raw number input with an unrounded float ("22.42252201…",
  `DrawingSettingsPanel.tsx:301`).
- **F-4 H** Agents' date fields have no visible label (New paper agent Start/End, Recommendations As of).
- **F-5 M** A unit shows inside a field only when its label ends with ₪, $ or % (`formatNumber.ts:63` parses labels):
  about 30 Planner fields ("Rent ₪ a month", "Growth % a year", the tax brackets) and bps never show one; the chart's
  and Agents' money fields show no currency.
- **F-6 M** Alignment and spinners depend on the unit: neighbours in one grid are left and right aligned.
- **F-7 M** Five validation patterns (silent revert ×2, beside the field, under the field, at the form's bottom); the
  best is DateField's.
- **F-8 M** Labels above (Planner), beside (sidebar, Agents bar), in a grid (dialogs), none (Planner tables); the New
  paper agent form mixes three.
- **F-9 M** 12 raw `<input type="number">` bypass `NumberInput` (synthetic form, shuffle, fib levels, window…).
- **F-10 M** Text fields at 72 px ("File name", "Looking for") or inline widths.
- **F-11 M** Agents forms style inputs and selects as buttons (`research.choice`).
- **F-12 L** `NumberField`'s `min` is exclusive, `PlannerNumber`'s inclusive (14 `min={-1e-9}` workarounds).
- **F-13 L** Native `type="time"` (12-hour "--:-- --") and `type="month"` beside DateField.
- **F-14 L** DateField at 13ch inside 205 px columns: a ragged edge.

### Look
- **V-1 H** An indicator pane's legend stays where it was when the chart shrinks: drawn over the backtest results
  (its ✕ over another panel) (`ChartArea.tsx:1200`, `.area` not clipped).
- **V-2 H** Guide screenshots in the Learn drawer show at 2560 px, cropped (`LearnPage.tsx:53`, no `img` rule).
- **V-3 H** Agents › Reviews: notes outside the page padding, touching the window's edge (`Reviews.tsx:92`).
- **V-4 H** Planner under 900 px: the results pane paints over the form (`Planner.module.css:610-620`); a window
  snapped to half a 1536 px screen is 768 px.
- **V-5 H** The 2×2 chart grid: a three-line legend over the candles, the symbol watermark and the TradingView logo
  four times.
- **V-6 M** No shared Button: the primary action is filled in some places, outlined in others; two filled primaries
  on one screen (Planner Run and "Run with these inputs").
- **V-7 M** Gain/loss colour missing on KPI strips and position tables (Net profit, Today, Since start, Buy-and-hold),
  three KPI implementations.
- **V-8 M** Watchlist sparklines coloured by a 20-day trend beside the day's change (a red spark beside +0.77 %).
- **V-9 M** Number formats mixed: "+5.63 %" and "20.0%", ₪ before in Agents and after in the Planner, "47.2895
  units" in cells; 190 ad-hoc `.toFixed(`.
- **V-10 M** Three date formats on screen ("Mon 25 Dec 2006", ISO, DD/MM/YYYY) though ADR 0079 says DD/MM/YYYY.
- **V-11 M** No view has a title; the view switch is five unlabelled icons below 1560 px.
- **V-12 M** Wide screens: 30–45 % empty (Research tables end at 1100 px, a 330 px correlation matrix, Accounts cards
  at 1020 px).
- **V-13 M** Correlation's sign uses green/red, which mean gain/loss everywhere else.
- **V-14 M** Markets: index tiles leave empty tracks; macro mini charts with two ticks and a label on the line.
- **V-15 M** The Planner looks like a developer form: notched fieldset legends, a dashed nested fieldset, wrapped
  headers.
- **V-16 M** Text-heavy "developer UI": "Claude is off: put ANTHROPIC_API_KEY…" three times in one Strategy tab (six
  app-wide); `/tmp` paths and script names in Settings › Data; "OFFLINE=1" in Data quality.
- **V-17 M** Type: almost everything 12 px (`--font-size-sm` 142×); literal sizes up to 22 px and down to 9 px that
  ignore Settings › Text size.
- **V-18 M** Indicator legend values in the series colour (purple 48.92 on near-black is under 4.5:1).
- **V-19 M** The Ctrl+K palette's empty state lists "Interval: 1 second …" first and shows ⌘ on Windows.
- **V-20 M** Six segmented/toggle styles; a light-theme disabled option that is white on pale blue.
- **V-21 M** "Open chart settings" opens app-wide Settings; theme names wrap; swatches only "Aa".
- **V-22 M** The watchlist heatmap's saturated blocks compete with the chart and are cut at 1280×800.
- **V-23 L** Empty states plain lines in Agents (Recommendations, Accounts, Reviews); badges in four styles; a blank
  200 px box while the indicators dialog draws; few sticky table headers; equity charts with two date ticks and the
  drawdown on the same scale; the Data quality "1m to 2016" header wraps three lines; the Relative strength summary
  printed twice; the chart-grid icon looks like a checkbox; icon-only Indicators button.

### Usability
- **U-1 H** Toasts are drawn inside the chart workspace, under the page layer: on Markets, Research, Planner and
  Agents they are invisible, and account notes (fills, board changes) are marked read unseen.
- **U-2 H** No URLs and no history: Back leaves the app; a refresh returns to Chart; nothing can be linked.
- **U-3 H** Leaving a page loses its place (tab, profile, a run's results): pages mount only while shown.
- **U-4 H** The Strategy tab, the app's main workflow, is one icon in a 300 px column 2,500–3,200 px tall; the
  leaderboard sits at its bottom.
- **U-5 H** Leaderboard → model → account has dead ends: after Save only "Open in the tab"; Agents' empty state has
  no button; Agents opens on the Strategy tab's profile, not the one with a model.
- **U-6 M** One word, several meanings: Research (a view, a backtest's, an area, saved research), model vs strategy,
  Board, Watchlist, Evaluate/Evaluation, Portfolio ×3, Scenario ×2.
- **U-7 M** Four profile pickers in two orders, not synced.
- **U-8 M** A sector link from Markets opens Research without the sector.
- **U-9 M** Ctrl+K and `?` work on Chart only; no shortcut to switch views.
- **U-10 M** The backtest's numbers twice (sidebar table and the results panel); a reload loses the results, an
  unsaved rules draft and the sidebar tab.
- **U-11 M** A leaderboard row's detail opens under the whole table, below the fold; a long run gives no sign
  outside the tab and no "done".
- **U-12 M** Start an account enabled when no model beats buy-and-hold (the error after the form); side panels do not
  close on Esc or return focus.
- **U-13 M** Planner: Compare and Apartment errors without the way to fix them; Reset inputs and Load scenario wipe
  forms with no undo; Compare cannot load a saved scenario as option B or show what A and B hold.
- **U-14 M** No root error boundary (a render error is a blank page).
- **U-15 M** Tabs without arrow keys or `aria-controls` (7 strips); 45 Tab presses through the toolbars on Chart, no
  skip links.
- **U-16 M** Under about 950 px the top toolbar overflows (no "More" menu); at 1024–1099 px the side panel floats over
  the chart.
- **U-17 L** A focusable "Calendar" rail button that does nothing; synthetic symbols documented in the Planner but
  made only from Symbol search; "No bars for X" with no next step; Remove on a Claude family with no undo; view
  tooltips over the page tabs; the health badge only on Chart.

## The TradingView logo
It is `attributionLogo: true` in `chart/ChartEngine.ts:381` (one per chart: four in a 2×2 grid). Lightweight Charts'
licence (Apache 2.0, its README and the option's own doc) lets it be turned off when the app shows, where users can
see it, the attribution notice ("TradingView Lightweight Charts™ — Copyright (c) 2025 TradingView, Inc.") and a link
to https://www.tradingview.com/. So: a **Settings › About** tab with that notice, the link and the licence; a small
"Charts by TradingView" link in the bottom bar; a root `NOTICE` file; then `attributionLogo: false`. This changes a
project rule (CLAUDE.md §7, ADR 0002, README, `ChartEngine.test.ts`, `docs/guide/chart.md`): a new ADR supersedes
ADR 0002's line, recorded as the user's decision of 2026-12-04.

## Design direction (every round follows it)
1. One primitive per pattern: Button (primary, secondary, ghost, danger), SegmentedControl, Badge, Kpi, DataTable,
   Card, PageHeader, Notice, EmptyState, NumberField. One filled primary per screen.
2. Colour 60-30-10; green and red only for the direction of a price or money (`direction()`); correlation on a
   diverging blue/orange; sparklines neutral; heat tints capped.
3. Numbers tabular and right-aligned, one formatter (signed, `%` without a space, the currency before the number,
   units in column headers); dates DD/MM/YYYY, the weekday form only in the crosshair. **A standing rule of the
   interface (user's decision 2026-12-05, ADR 0105):** every displayed number goes through `format(value, kind)`
   only, with at most 2 decimals (the digits per kind in the module's one table, until DEF1 makes them a setting);
   display only: stored, sent and computed values, exports and golden tests keep full precision. Exactly 2 for every
   decimal kind, none for counts, the minus "−". Exceptions: a price by its symbol's tick (the chart's axis and a
   price-scale legend value too), a crypto quantity up to 4 significant digits, statistics and the ₪/$ rate 3.
4. Field widths by kind (money fits 1,000,000,000 ₪; price 123,456.78; percent -100.25 %; count 1,000,000), the unit
   inside the field, the label above (inline only in one-line toolbars), the error under the field.
5. Type roles from tokens (12/13/14/16/20/24, weights 400/500/600), no literal px, nothing under 11 px.
6. Every view: a PageHeader (title · tabs · actions · ?), content on a grid that uses the width.
7. At most two lines of explanation per block; the rest behind "How it works" or a learn link; setup messages through
   one Notice.
8. The chart is the hero: compact legends in small panes, nothing drawn outside the canvas, the attribution in About.

## Rounds

| Round | Content | Findings | Size | Model |
|---|---|---|---|---|
| UX0 | **Quick fixes and the logo:** the stale pane legend (clip, recompute on resize); learn images fit; Reviews padding; the Planner under 900 px; toasts above every view; the dead Calendar button; neutral sparklines; the logo to Settings › About with the notice, a bottom-bar link and `NOTICE`, the rule changed (ADR) | V-1–V-4, U-1, U-17 (Calendar), V-8, logo | M | Sonnet 5.5, high |
| UX1 | **Whole numbers visible:** `NumberInput` widths by kind, right-aligned, no spinner, no silent plain fallback (a title with the full value); `kind` on every money and price field; the 72 px rule and the Agents override gone; the drawing price rounded; labels on the Agents dates; a Playwright check that 10,000,000 fits in every money field | F-1–F-4, F-14 | M | Sonnet 5.5, high |
| UX2 | **Units, validation and labels:** an explicit `unit` prop (no label parsing) on the ~30 Planner fields, bps and the chart's money fields; one validation pattern (under the field, `aria-invalid`, kept until fixed); inclusive `min`; labels above in forms; the Agents controls in the field style; the 12 raw number inputs, text widths, time and month fields | F-5–F-13 | M–L | Sonnet 5.5, high |
| UX3 | **Shared primitives:** Button, SegmentedControl, Badge, Kpi, Notice, EmptyState in `components/`, every screen moved to them; one primary per screen; one profile order (Day → Long-term) and one shared current profile; one Claude-off Notice per panel; Agents' empty states with a button | V-6, V-7 (structure), V-16, V-20, V-23 (empty states, badges), U-7 | L | Opus 5.5, high |
| UX4 | **Numbers, dates and colour:** one formatter module for %, ₪, $ and units; `formatDay` everywhere; P&L tones on KPIs and tables; the correlation palette; the heatmap tint cap; legend values readable | V-7 (tones), V-9, V-10, V-13, V-18, V-22 | M | Sonnet 5.5, high |
| UX5 | **Pages and the shell:** a PageHeader on every view; the view names shown; visited pages keep their state (tab, profile, results); the width used (Research, Agents, Markets tiles, macro charts); the palette and `?` on every view with a useful empty state and Ctrl on Windows; "Settings" named so, theme previews; the health badge in the top bar; a root error boundary | V-11, V-12, V-14, V-19, V-21, U-3, U-9, U-14, U-17 (badge) | L | Opus 5.5, high |
| UX6 | **From a model to an account:** after Save, "See its recommendations" and "Start an account"; Agents opens on the profile with a model; buttons in the empty states; a leaderboard row's detail under the row; a run's status in the top bar and a "done" toast; Start an account disabled with its reason; Esc and focus return on side panels; a sector link opens its sector; the renames (Research → Sectors, Models vs My strategies, Tickets, Settings) | U-5, U-6, U-8, U-11, U-12 | M | Sonnet 5.5, high |
| UX7 | **The Planner:** cards instead of fieldsets; errors that lead to the field across tabs; undo for Reset inputs and Load scenario; Compare with each option's summary and a saved scenario as option B; shorter notes | V-15, U-13 | M | Sonnet 5.5, high |
| UX8 | **The Strategy workspace:** the Strategy tab in sections (Build · Backtest · Evaluate · Leaderboard · Ideas) with an anchor menu; the backtest's numbers once; the draft, the results and the sidebar tab kept across a reload; the leaderboard's method and the profile facts behind "?" and "i"; fewer disclaimers | U-4, U-10, V-16 (Strategy) | L | Opus 5.5, high |
| UX9 | **Links and the keyboard:** hash routes (`#/agents/accounts/long_term`), Back and refresh that keep the place; one Tabs component (arrows, Home/End, `aria-controls`); skip links; arrow keys in the drawing toolbar and the rail | U-2, U-15 | M–L | Opus 5.5, high |
| UX10 | **Type, tables and charts:** type roles instead of literal px (none under 11 px); sticky table headers; units in headers; equity charts with a separate drawdown band and 4–6 date ticks; the small leftovers of V-23 | V-17, V-23 | M | Sonnet 5.5, medium |
| UX11 | **Small screens and the chart grid (in, the user's answer before UX8):** a compact legend and no watermark in small panes; a "More" menu in the top toolbar; a docked narrower side panel at 1024–1099 px; the phone pass if wanted | V-5, U-16 | M | Sonnet 5.5, high |
| UX12 | **A Strategies view (out, the user's answer before UX8):** Build, Backtest, Evaluate, Leaderboard and Ideas as a view of their own, a slim sidebar tab for signals on the chart | U-4 | L | Opus 5.5, high |
| UX13 | **The close:** the guide read whole against the new UI, every screenshot retaken, a last pass at 1280 and 1440 in both themes, the combined demo | — | M | Sonnet 5.5, medium |

Order: UX0 and UX1 first (the user's two asks and the broken-looking bugs); UX3 before UX4, UX5 and UX7 (they use its
primitives); UX8 before UX12.

## Questions for the user before the rounds
1. The logo: move the attribution to Settings › About and a bottom-bar link, and change CLAUDE.md §7 accordingly?
2. The currency of the chart's and Agents' money fields (Capital, Position, Account): $, or the symbol's currency?
3. Commas while typing too, or only after leaving the field (ADR 0073 today)?
4. The chart sidebar's fields: labels above (taller panels) or inline?
5. Rename the top view "Research" to "Sectors"?
6. UX11 (small screens) and UX12 (a Strategies view): in or out?

### Answers (2026-12-04, before UX0 and UX1)
| # | Question | Answer |
|---|---|---|
| 1 | The logo | **Move it**: Settings › About with the notice, the link and the licence; "Charts by TradingView" in the bottom bar; a root `NOTICE`; `attributionLogo: false`; a new ADR supersedes ADR 0002's line and CLAUDE.md §7 changes. |
| 2 | The currency of the chart's and Agents' money fields | **The symbol's currency on the chart** (₪ for a TA stock, $ for a US one: Backtest Capital, Risk Position, Trade plan Account); **$ in Agents** (Recommendations' and New paper agent's Capital: US symbols only); the accounts' Amount ₪ stays ₪. UX1 sizes the fields for a unit; UX2 shows it. |
| 3 | Commas while typing | **Only after leaving the field** (ADR 0073 as it is): the field stays a native number input. |
| — | The rail's Calendar button (from the code: focusable, does nothing) | **Keep it, disabled and out of the Tab order**, with its "coming in a later phase" tooltip. |

Questions 4 to 6 belong to later rounds and are asked before them.

### Answers (2026-12-04, before UX2 and UX3)
| # | Question | Answer |
|---|---|---|
| 4 | The chart sidebar's field labels | **Above the field**, as in every other form: the fields on a two-column grid; the panels are a line taller. |
| — | The shared current profile (from the code: picking a profile in the Strategy tab closes the tab's strategy, an unsaved draft included, and moves the chart's interval) | **Leaderboard, Recommendations, Reviews and Accounts share one profile**, kept in `localStorage`; a pick in the Strategy tab sets it too, but a pick elsewhere does not change the Strategy tab (no strategy is closed). One order everywhere: Day → Swing → Position → Long-term. |
| — | SegmentedControl: buttons with `aria-pressed` or radios | **A radio group** (`role="radiogroup"`, `role="radio"`): one Tab stop, the arrow keys move the choice; the Leaderboard's profile `select` becomes one too. |
| — | Button `danger` | **Outlined red on the button that opens the action** (Retire, Delete, Remove, the kill switch); **filled red only on the confirm button** inside its dialog: one filled button per screen. |

Defaults taken without a question (said in the plan): a unit always inside the field on the right (₪, $, %, bps), as
today; the Planner's Run stays the filled primary and its guide's "Run with these inputs" is secondary; a field's error
shows when it is left (or on Enter) and goes the moment the typed value is valid; the Claude-off Notice is one line with
a link to the guide's section on the key.

### Answers (2026-12-05, before UX4 and UX5)
| # | Question | Answer |
|---|---|---|
| 5 | Rename the top view "Research" to "Sectors" | **Yes, "Sectors"**: the view's title, its label and the palette say Sectors; the internal id `research` stays (saved state keeps working). "Research" is left to the backtest's research area. |
| — | The 2-digit rule: exactly 2 or at most 2 | **Exactly 2 for every decimal kind** (12.50, 1.90%): columns align on the point. Whole numbers (counts, trades) have no point. |
| — | Money (₪, $) | **Always 2** (₪12,345.00, $1,234.56), the Planner too (it showed whole shekels). |
| — | The colour of zero in P&L tones | **The normal text colour** (`direction()` → `flat`), no sign. |
| — | Prices under 1 and symbols with a 3-digit tick | **Exception: a price shows the symbol's tick** (`SymbolInfo.decimals`, up to 8); a normal stock is 2. |
| — | The chart's price axis, crosshair and last-price label | **As a price: by the tick** (the same rule, through `ChartEngine`'s price formatter). |
| — | Indicator values in the legend | **By the output's kind**: an output on the price scale (SMA, BB, VWAP) as a price (the tick); an oscillator (RSI, Stochastic, MACD) with exactly 2. |
| — | Fractional quantities | **Shares and units 2** (47.2895 units → 47.29); **exception: a crypto quantity** shows up to 4 significant digits (0.0123 BTC). |
| — | bps | **2**, like every decimal kind (12.50 bps); DEF_PLAN's table is updated. |
| — | Statistics (p-value, Brier, R², QLIKE) and the Bank of Israel's ₪/$ rate | **Exception: 3 digits** (kinds `stat` and `fx`), as today. |
| — | Colour blindness | **Green/red, and always a sign** (+/−), so the colour never carries the meaning alone; other colour pairs come with DEF3. |
| — | Numbers inside text the backend builds (agents' notes, messages, ticket reasons) | **At the source, in the backend**: one Python helper with the same digits table; stored numeric values do not change; notes already stored stay as written; Claude's free text is not rewritten. |
| — | The minus sign | **The true minus "−" (U+2212)**, as wide as a digit; input fields accept both. |
| — | How visited pages keep their state | **They stay mounted and hidden** (`hidden` + `inert`) after the first visit: every state is kept with no change to each page's code. URLs stay for UX9. |
| — | Polling on a hidden page | **Stops, and refreshes on return**: a hidden page sends no requests; on return it shows its last data and refetches what is stale. The shell's fills and alerts toasts go on. |
| — | A shortcut to switch views | **Alt+Shift+1 to Alt+Shift+5**, in the ViewSwitch's order (asked again: Alt+1–4 already pick the grid's active chart, G9; Ctrl+1–5 are the browser's tabs). |

### Answers (2026-12-05, before UX6 and UX7)
| # | Question | Answer |
|---|---|---|
| — | Models vs My strategies (the Strategy tab's picker lists both under "Saved") | **Two groups: Models** (saved from a leaderboard, the ones Agents uses) **and My strategies** (rules or Python you saved). |
| — | Tickets and Board in Agents | **Recommendations only**: the tab stays Recommendations, an item is a recommendation; "board" and "ticket" leave the screen (code ids stay). |
| — | Evaluate (the Strategy tab's walk-forward) vs Evaluation (an account's forward record) | **An account's and a paper agent's tab is Track record**; the Strategy tab keeps Evaluate. |
| — | Portfolio ×3 and Scenario ×2 | **The whole map**: Accounts' Portfolio stays; Recommendations' capital card is **Capital split**; a watchlist backtest's Portfolio is **All symbols together**; the Planner's saved scenario stays; its rate and inflation scenario is **Rate path**. |
| — | After Save of a leaderboard model | **Three buttons**: See its recommendations (Agents › Recommendations on the model), Start an account (Agents › Accounts, the start panel open on the model) and Open in the tab. |
| — | The profile Agents opens on | **The newest model's**: when the current (shared) profile has no saved model, the shared profile moves to the profile of the newest saved model. |
| — | Start an account with no model that beats buy-and-hold | **Disabled, with a visible line beside it and a tooltip** (a disabled button takes no focus, so a tooltip alone is not reachable by keyboard). |
| — | A leaderboard row's detail | **One row open at a time, under it; the top row open by default.** |
| — | Which long runs show in the top bar | **The leaderboard, the Planner's runs (Simulate, Withdraw, Compare) and Backfill.** |
| — | What the top bar shows | **A chip with the name and the percent** ("Leaderboard 34%"), the time left in its tooltip; a click goes to the run's screen. |
| — | A Planner run when the Planner is left | **It goes on in the background** (shown in the top bar); its result waits on return. |
| — | The "done" toast | **Only when you are elsewhere** (another view or tab than the run's), with **Show** that goes to the results. |
| — | A sector link from Markets | **Sectors › Returns with the sector's row open** (its members) and scrolled into view. |
| — | Esc on side panels | **Agents' panels and the like** (Start an account, Start a portfolio, New paper agent): Esc closes, the focus goes back to the opener. The chart's right sidebar is not one (Esc cancels a drawing there). |
| — | Undo for Reset inputs and Load scenario | **A toast with Undo** ("Inputs reset · Undo"), as removing an indicator; no question first. |
| — | Compare's summary of A and B | **One line per option** with its main inputs, and **"N inputs differ"** that opens a table of only the inputs that differ. |
| — | A saved scenario as option B | **You choose which of its options goes into B**, its A by default. |
| — | Shorter notes in the Planner | **Cut and link**: a block keeps its short point and links to the guide or the learn page for the rest (no "How it works" fold). |

### Answers (2026-12-05, before UX8)
| # | Question | Answer |
|---|---|---|
| 6 | UX11 (small screens and the chart grid) and UX12 (a Strategies view): in or out? | **UX11 in, UX12 out**: the sections solve U-4 inside the sidebar; UX11 fixes real bugs (the top bar at 850 px, the 2×2 legends). |
| — | How the Strategy tab's five sections behave in a 320 px column | **A sticky anchor menu and foldable sections**: each section a Card whose heading folds it, the fold kept; an anchor opens its section, scrolls to it and focuses its heading. |
| — | What goes in each section | **As the guide has it**: Build (profile, Describe, the strategy, its rules, sizing, signals, Save) · Backtest (the run, its research, Saved research) · Evaluate (Sweep, Walk-forward, Luck, Across the watchlist) · Leaderboard · Ideas (the research area). |
| — | Where the backtest's numbers stay | **Only in the results panel**: the sidebar's table goes; the hindsight ceiling and the decision counts move to the panel's Performance tab; the sidebar keeps a status line, Open the results, Show trades and Research. |
| — | What a reload keeps (`localStorage`) | **The sidebar's tab (and whether it is open), the current strategy with its unsaved changes, Capital and the costs, and the last backtest's query**: its results are computed again after the reload (the same configuration adds no trial) and the results panel opens on the tab it was on. |
| — | How an unsaved draft is told apart | **An "Unsaved changes" badge** beside the strategy while it differs from its saved version, and after a reload one toast "Draft restored · Discard" (Discard: the saved version, or Choose… when there is none). |
| — | Where the one "Claude is off" goes | **Once, under the anchor menu**; Ideas then shows the saved ideas only, or a short empty state, with no key text. |
| — | What stays visible ("cut and link") | **One line**: the profile's description stays; Decides on, Context, Trade cap, Overnight and the learn link go behind "i"; the leaderboard's method (walk-forward, Deflated Sharpe, holdout, Why so strict) behind "?"; "Paper research only, not investment advice" once, at the tab's bottom. |

Defaults taken without a question (said in the plan): Build and Backtest open at first, Evaluate, Leaderboard and
Ideas folded; the anchor menu highlights the section in view.

### Answers (2026-12-05, before UX9 and UX10)
| # | Question | Answer |
|---|---|---|
| 5 | Rename the top view "Research" to "Sectors" (answered before UX4; done in UX5) | **Already "Sectors"**; the address says it too: **`#/sectors`**, with `#/research` read as an alias; the internal id `research` stays. |
| — | How deep a hash route goes | **View + tab + profile**: `#/chart`, `#/markets`, `#/sectors/returns`, `#/planner/withdraw`, `#/agents/accounts/long_term` (the profile only in Agents, where it decides what is shown). The chart's symbol is not in the address (the layout is kept by the backend). |
| — | Back while a dialog or a side panel is open | **Closes it and stays in place**: opening a modal dialog (Settings, Indicators, Symbol search…) or an Agents side panel (Start an account, New paper agent…) adds a history entry; the first Back closes only it, and the focus goes back to its opener. Esc works as before. |
| — | The URL against the persisted `uiStore` (`sidebarTab`, docked) | **The URL wins** for what it names (view, tab, profile); the chart's side panel is not in the address, so its persisted tab and docking stay as they are. |
| — | Push or replace | **A view or a tab pushes** (Back walks through them); **a profile replaces** (Back does not walk through every pick). |
| — | One Tabs component (the 7 strips: Agents, Sectors, Planner, Settings, Learn, an account, a paper agent) | **Automatic activation**: one Tab stop per strip, the arrow keys select at once, Home/End, `aria-controls` on every tab. |
| — | Skip links | **Two**: "Skip to content" (the chart on Chart, the page's heading elsewhere) and, on Chart, "Skip to the side panel" (the open panel, else the rail). |
| — | Arrow keys in the drawing toolbar and the rail | **A roving tabindex**: one Tab stop per toolbar, on its last focused button; ↑/↓ move across the groups, Home/End to the first and last, → opens a tool group's menu. |
| — | The type scale | **Roles on today's base**: caption 11 (axis ticks, notes), small 12 (tables, the side panel), body 13, subtitle 14, title 16 (a Card's heading), page 20 (a page's title), display 24 (a KPI's number); weights 400/500/600; all scale with Text size; nothing under 11 px. Dense text stays 12. |
| — | Sticky table headers | **Every table that scrolls, by one rule**: the shared table style's `thead` sticks with an opaque background wherever the table is in a scrolling region. |
| — | The drawdown band of the equity charts | **A separate, taller band** (about 25% of the height) with its own % scale and three ticks (0, the middle, the deepest); the strategy's drawdown filled, buy-and-hold's a line; one shared time axis with 4–6 dates (DD/MM/YYYY) by the width; the same component in every equity chart. |
| — | Which V-23 leftovers go in | **All four**: a skeleton in the Indicators dialog instead of a blank 200 px box; the Data quality header on one line and the Relative strength summary once; a chart-grid icon that does not look like a checkbox; units in the column headers, not in each cell. |

### Answers (2026-12-05, before UX11)
Measured first (Playwright, offline E2E data, 800 px high): the page scrolls sideways at 850 px (the top bar is 103 px
too wide: Layout, Settings and Snapshot are cut off); 960–1440 px do not overflow, but under 1440 px Undo, Redo and the
theme button leave the bar with no way back to them from it (under 1160 px the shortcuts too, under 1120 px Alert and
fullscreen); at 1024–1099 px the side panel floats over the chart and its price scale; in the 2×2 grid at 1280 px each
chart is 430 × 363 px, and its legend takes 89–116 px (three or four lines) under a 96 px watermark; at 375 px the page
scrolls 578 px sideways.

| # | Question | Answer |
|---|---|---|
| — | What the compact legend shows | **One line: symbol · interval, the market dot, the close and the change**; the symbol's name, O/H/L, the sector line, Vol and the hints leave it; its tooltip names the symbol in full. |
| — | When a chart's legend turns compact | **By the chart's own size**: narrower than 600 px or lower than 420 px (a ResizeObserver on each chart), whatever the grid. |
| — | The watermark in a small chart | **Gone** (the same threshold); "Synthetic" stays, as a warning. |
| — | The indicator lines over the price in a small chart | **Folded into one "N indicators" button** that opens them, per chart; the pane legends (RSI, MACD) stay one line, as they are. |
| — | The active chart in a grid | **Compact like the others**; while the pointer is on a chart its line shows the bar under the crosshair: O H L C and the change (cut with … if it does not fit). The Data window has the rest. |
| — | The "More" menu | **Everything that leaves the bar, in this order**: Alert · Undo, Redo · the theme, keyboard shortcuts, fullscreen · Copy image, Download PNG · Save layout, Rename…, Make a copy…, Open layout…; it shows on the chart under 1440 px with exactly what the width hides; **under 960 px** the layout's name and the snapshot button leave the bar too. Settings always stays in the bar. |
| — | The side panel at 1024–1099 px | **Docked, at most 280 px** (a width dragged on a larger screen is capped there); it floats only under 1024 px. |
| — | The phone (375 px) | **Out**: ChartLab runs on a Windows desktop; the top bar is checked down to 850 px; the phone is noted as unsupported. |

Changed during the round (measured, 2026-12-05): with More added, the bar still overflowed at 1,280 and 960 px, so
the snapshot button leaves the bar under 1,440 px (not 960), and Compare and Bar replay join More under 960 px,
first in its list.

### Answers (2026-12-05, before UX13)
Measured first (Playwright, offline E2E data, every view and tab, the Strategy sections, Settings and the learn
drawer, at 1280×800 and 1440×900 in dark and light, with axe): no page scrolls sideways, no menu or tooltip leaves
the screen and axe finds nothing beyond the allowed short-label mismatch. Found: the profile strip's "Long-term" cut
(69 px of text in a 60 px segment) in the Strategy tab; Evaluate's "Choose a strategy in Build first." with no side
padding; the Leaderboard table's sticky header drawn over the sticky anchor menu; the Backfill table wider than the
Data quality panel; Planner › Equity's results side blank (no empty state); Risk's "on 10,000.00: 587.96" with no
currency; a recommendation's footer date as YYYY-MM-DD; the Backfill chip opening Settings › Data instead of Data
quality; the statistics (p, Brier, R², QLIKE) shown with 3 decimals, as allowed, but not marked `data-digits`, so
`digits.spec` never opened the Details. Three read-throughs of the guide against the code found about 60 small
mismatches (names, order, number examples, 42 indicators where there are 44, "Research" for Sectors).

| # | Question | Answer |
|---|---|---|
| — | The screenshots | **Dark only, as today**: one set, in the app's default theme. |
| — | The last pass's findings | **All fixed in this round** (all are small). |
| — | The guide | **Fixed in place, plus two focused restructures**: `strategies.md` in the order of the Strategy tab's sections (Build · Backtest · Evaluate · Leaderboard · Ideas), and `chart.md`'s top toolbar (and its More menu) in one place. No new chapters. |
| — | The combined demo | **A short UX path first** (every change of Phase UX once, by screen order), then the existing list as it is. |
| — | The statistics' 3 decimals | **Marked and checked**: `format(x, 'stat')` carries `data-digits`, and `digits.spec` opens the analysis tabs' Details too. |
| — | Numbers in the learn pages | **Documentation, exempt**: a worked example keeps its precision; the learn drawer is marked `data-digits`. |
| — | `top-toolbar.png` | **Taken at 1440 px**, the whole bar; its caption says that under 1440 px buttons move to More. |
