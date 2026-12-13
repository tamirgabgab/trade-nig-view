# Phase LP — More for the interface: calendar, the journal's lessons, chart and screener (plan)

- Status: **built (2026-12-13).** LP1 and LP2 built together (2026-12-12, ADR 0150); LP3 built (2026-12-12, ADR 0151); LP4 built (2026-12-12, ADR 0153); LP5 built (2026-12-12, ADR 0154); LP6 built (2026-12-12, ADR 0156); LP7 built (2026-12-12, ADR 0158); LP8 built (2026-12-13, ADR 0160); LP9 built (2026-12-13, ADR 0161); LP10 built (2026-12-13, ADR 0163); LP11 built (2026-12-13, ADR 0164, the review in [LP_REVIEW.md](LP_REVIEW.md)): Phase LP is done, with nothing moved to LP12.
- Asked for by the user on 2026-12-12: research what could be added to the interface to improve it, then build the
  ten ideas the user picked out of fifteen proposals (1, 2, 3, 5, 6, 7, 8, 9, 11 and 13), split into rounds, as
  "Phase LP". The proposals left out (4 seasonality, 10 volume profile, 12 watchlist columns and colours, 14 notes per
  symbol, 15 "What's new") stay outside the phase, unless the user adds them.
- The research behind the proposals: an inventory of what ChartLab already has (command palette, shortcuts, up to four
  synced charts, layouts, alerts, object tree, compare, heatmaps, the strategy screener, replay, undo, PNG snapshots),
  and what trading platforms and trading journals added lately (TradingView's release notes and blog; the journals
  Tradervue, TradeZella, Edgewonk, TraderSync: tags for setups, mistakes and emotions, and reports that rank them by R).
- Order: see "Rounds at a glance". It runs in parallel with Phase QB (the user's answer, 2026-12-12).

## The ten picks, mapped to rounds
| # | The proposal | Round |
|---|---|---|
| 1 | A real calendar (earnings, dividends and splits, exchange holidays and half days, Bank of Israel dates), also marked on the chart's time axis | LP1, LP2 |
| 2 | The journal's lessons: tags for setups, mistakes and emotions, the R each tag cost, P&L by weekday and hour, a month calendar of results | LP3, LP4 |
| 3 | Your trades on the chart: entries and exits from the decision journal and the paper accounts as markers; a click opens the row | LP2 |
| 5 | Alerts on drawings: a price crossing a trend line, a ray, a horizontal line or a channel | LP5 |
| 6 | Named templates: a set of indicators with their parameters (and a chart's look), applied in one click or from the palette | LP6 |
| 7 | A ratio or spread chart (AAPL/SPY, XLK/XLU) as a symbol like any other | LP7 |
| 8 | An indexed scale (to 100) and a Baseline chart type | LP7 |
| 9 | An indicator from another interval (a daily EMA on an hourly chart), on closed bars only | LP8 |
| 11 | A free screener: filters over fields that are already computed, saved screens | LP9 |
| 13 | CSV export of a backtest's trades, the chart's bars, the journal and the screener's results | LP10 |

## What ChartLab already has (built on, not rebuilt)
- **Exchange calendar:** `app/data/trading_calendar.py` (the NYSE's holidays and early closes from `exchange_calendars`,
  the only importer), used by `close_times` and the backtester.
- **Corporate actions:** `AlpacaProvider.corporate_actions` (dividends, splits) and their section in Data quality and
  the chart's badge (`CorporateActionsBadge`).
- **Earnings:** the user's earnings date per symbol (`app/data/earnings.py`, `POST /api/earnings/check`, DT8's form).
- **Bank of Israel:** the macro series (`app/macro`, `www.boi.org.il` and `edge.boi.gov.il` are allowed hosts).
- **The decision journal:** `app/api/journal.py`: each decision with its outcome (fill, exit, R), notes, void, the
  calibration diagram and the broke/kept/skipped groups with Wilson intervals (DT13).
- **The paper accounts' journal:** `app/agent/journal.py` (`JournalRow`: kind, bar time, symbol, strategy).
- **Alerts:** `app/data/alerts.py` (price, indicator, time, opening bell, % move, ORB, Alert my plan), one background
  thread, toasts, browser notifications, sound.
- **Drawings** are stored on the backend (`app/api/drawings.py`, `app/models/drawings.py`), so an alert can read a
  line's anchors.
- **Synthetic symbols** (Phase K: scenario, dwelling, shuffle) behind `DataProvider`: a new kind is a symbol for the
  chart, the indicators, Compare and the backtester with no change of theirs.
- **Chart engine:** chart types candles, hollow, bars, line, area, Heikin Ashi; scale modes normal, log, percent;
  series markers (`ChartEngine.setMarkers`).
- **Rules engine:** `app.analysis.conditions` (the rule editor, indicator alerts, the strategy screener `B5`).
- **Background jobs:** `app/api/jobs.py` (progress, time left, stop).
- **CSV:** the Planner's `CsvButton` (the only export today besides PNG and the settings' JSON).

## Rules for every round
- One round per session; the start and end of a round as in `CLAUDE.md §9` (plan in Hebrew, failing tests first, the
  cleanup pipeline, the changed area's tests, HANDOFF, fetch and merge `origin/main`, push to `main`, CI green with
  Windows, the demo to HANDOFF's "דמו שממתין לסוף").
- **Numbers on screen** only through `format(value, kind)` / `app.display.fmt` (ADR 0105, 0120). **Exports keep full
  precision** (the rule's exception for exports).
- **No lookahead:** a marker, a calendar event, an alert or an indicator from another interval uses only what was known
  at its bar (an event's date is known in advance; a dividend's amount from its declaration; a higher interval's value
  only after its bar closed). Property tests with `check_no_lookahead` where a series is computed.
- **No number of an existing feature changes** (indicators, backtests, odds, the journal's DT13 statistics); an LP
  round adds, it does not re-derive. A finding that proves an old number wrong goes to the user, with an ADR.
- **Statistics honest as everywhere else:** every rate with its Wilson interval and its count; a table across many
  tags or hours flags only what survives the family (QB3's BH in `app.backtest.evaluation`), and says "too few" below the
  minimum, never a rate from three trades.
- **Paper only.** No order, no account, no broker endpoint; Alpaca's market-data hosts only (`test_alpaca_safety.py`).
- **No new dependency** unless the user approves it (each round says if it might need one).
- **The user guide follows the UI:** every new control gets its line in `docs/guide/<chapter>.md` and its entry in
  `controls.json`; screenshots retaken (`scripts/guide-shots`).
- **Performance** (as Phase QB): a screen answers within 200 ms from cache; anything longer is a background job with
  progress and Stop; nothing new runs on the chart's render path per bar.
- `schema.ts` and `openapi.json` only through `./scripts/gen-api.sh`; an ADR per round whose design is new (the next
  free number at the time: a parallel session may take numbers).

## Rounds at a glance
| Round | Theme | Size | Needs |
|---|---|---|---|
| LP1 | The calendar: one event store and the Calendar tab | M | — |
| LP2 | Markers on the chart: the calendar's events and your trades | M | LP1 |
| LP3 | Tags on decisions and paper trades | M | — |
| LP4 | The journal's lessons: R by tag, weekday × hour, a month calendar | M | LP3 |
| LP5 | Alerts on drawings | M | — |
| LP6 | Named templates | S–M | — |
| LP7 | Two symbols as one: ratio and spread symbols, an indexed scale, Baseline | M | — |
| LP8 | An indicator from another interval: the chart, strategies and alerts | L | — |
| LP9 | The free screener | L | (LP8 optional) |
| LP10 | CSV export everywhere it helps | S | (LP9 for its results) |
| LP11 | The close: a review of the phase, the guide, the learn pages, the demo | S | all |

## Rounds

### LP1 — The calendar: one event store and the Calendar tab
- **Backend:** `GET /api/calendar?start&end&symbols` returns dated events of a few kinds, each with its source and
  when it became known:
  - `holiday` and `early_close`: from `trading_calendar` (no network);
  - `earnings`: the user's dates (`app/data/earnings.py`), and later QB7's (question 2; QB7 is deferred, 2026-12-12);
  - `dividend` and `split`: Alpaca's corporate actions for the symbols of the watchlists, cached in `bars.db` like the
    bars, refreshed at most once a day; ex-date, pay date, amount or ratio;
  - `boi`: the Bank of Israel's interest-rate decisions (question 3 for the source).
- **Frontend:** the disabled Calendar rail button becomes a tab: a month grid and an agenda list, filters by kind and by
  watchlist, today marked; a click on an event opens its symbol on the chart at that date; the command palette gets
  "Open calendar".
- **Tests:** the store's merge and filters, the cache (no second request the same day), recorded Alpaca responses
  only; the E2E opens the tab on the fixtures.
- **Risks:** Alpaca's corporate actions for many symbols (paging, rate limit: the existing token bucket); an event
  without a known date is left out, never guessed.

### LP2 — Markers on the chart: the calendar's events and your trades
- **Events:** E (earnings), D (dividend, on its ex-date), S (split), and holiday or half-day ticks on the time axis,
  as series markers through `ChartEngine` (no DOM over the canvas); a hover shows the event; Settings › Chart gets a
  toggle per kind.
- **Your trades:** the decision journal's fills and exits (an arrow at the fill price, a square at the exit, coloured by
  the outcome), and the paper accounts' entries and exits for the chart's symbol (question 4: which accounts by
  default); a click opens the row in the Journal or in Agents › Accounts.
- **Rules:** a marker sits on the bar it belongs to on the chart's interval (an intraday fill on a daily chart: the
  day's bar); markers never move a bar or an indicator; the Object tree lists the marker groups so they can be hidden.
- **Tests:** placement on each interval and time zone (only `ChartEngine` shifts to the display zone), the click
  routes, a property test that a marker never lands on a bar before its time.

### LP3 — Tags on decisions and paper trades
- **Model:** three fixed tag groups (the user's answer, 2026-12-12), **setup**, **mistake** and **emotion**, each a list the user edits in
  Settings › Journal; a decision (and, read only, a paper trade by its strategy) holds any number of tags.
- **Where:** Record decision gets a tag picker; a decision already saved can get or lose tags (the decision's numbers
  stay frozen, as DT13's rule; a tag is a label, not a field of the decision); the Journal list filters by tag.
- **Storage:** `app.db` (a tags table and a link table), included in the daily backup; renaming a tag keeps its links.
- **Tests:** CRUD, a rename and a delete (with Undo, as elsewhere), the filter, the backup round trip.

### LP4 — The journal's lessons
- **By tag:** for each tag, the decisions, the hit rate with its Wilson interval, the mean R and the **total R** ("what
  this mistake cost"), against the decisions without it; below the minimum count "too few"; across all tags BH at
  Settings › Quant's q, so a tag is called "worse" only when it survives the family.
- **When:** a weekday × hour-of-entry heatmap of mean R (the exchange's clock), and a month calendar of each day's R
  (DT13's outcomes; a void decision is out).
- **What it is not:** no advice and no score; the same honesty notes as DT13 (few decisions, a hindsight-free outcome).
- **Tests:** a hand-computed table, the family flag against `app.backtest.evaluation`, the minimum, the void rule.

### LP5 — Alerts on drawings
- **Kinds:** a horizontal line, a horizontal ray, a ray, a trend line, an extended line, each edge of a parallel
  channel (one edge an alert), and a rectangle as a zone (entering, exiting or either) (question 6, answered before
  LP5).
- **Rule:** the line's price at a bar from its anchors, straight in the chart's bar index (as `ChartEngine` draws it:
  `drawings/anchors.ts`, on the alert's interval and extended hours) and in price, or in log price when the alert was
  made on a log chart (the scale is stored with the alert); compared with the price as the price alerts already do
  (live price or the newest 1m close), or at a bar's close (the alert's choice); `once`, `every` and `rearm` as today.
- **Lifecycle:** the alert follows the drawing: moving the line moves the level (and arms the alert afresh); deleting the
  drawing asks whether to delete its alert; a trend line, a channel or a rectangle whose end lies in the past stops the
  alert at its end (Expired).
- **UI:** "Add alert" in the drawing's floating toolbar and in the chart's right-click menu (right-clicking a drawing
  selects it); the alert's row names the drawing.
- **Tests:** the line's value (linear and log, across weekends and sessions), the crossing on recorded prices, the
  follow and delete paths; no network.

### LP6 — Named templates
- **Indicator template:** a named set of indicators with their parameters, styles and panes, saved on the backend;
  applied to the active chart (replace or add), from the Indicators dialog and the command palette ("Apply template:
  Swing setup").
- **Chart template** (question 7): not built: the template carries indicators only (the user's answer before LP6).
- **Rules:** a template names indicators by id and version; one whose indicator is missing or older is applied with a
  note per missing item, never silently; templates are in Settings' JSON export and in the backup.
- **Tests:** save, apply (replace and add), rename, delete with Undo, a missing indicator, the export round trip.

### LP7 — Two symbols as one: ratio, spread, an indexed scale and Baseline
- **Ratio and spread symbols:** a new synthetic kind, `pair`: `A / B` or `A − B` only (question 8, answered before
  LP7), on the bars both symbols have (an inner join on time: a bar missing in one is missing in the pair, never
  filled), adjusted as the chart's setting; the open from the two opens and the close from the two closes, the high
  and low the max and min of that open and close (a pair has no true intrabar range: drawn as a line by default, and
  the legend says why); legs in different currencies are both in dollars, at the rate of the day before; a name like
  `AAPL/SPY`; the "synthetic" mark as Phase K's.
- **Indexed scale:** a fourth scale mode, "Indexed to 100" (Lightweight Charts' `IndexedTo100`), most useful with
  Compare; the base is the first visible bar.
- **Baseline chart type:** above or below a level (the first visible close), Lightweight Charts' Baseline
  series, through `ChartEngine` only.
- **Tests:** the join and the formulas against hand values, no lookahead, the menus, the E2E of a pair on the chart.

### LP8 — An indicator from another interval
- **What:** an indicator's settings get "Interval: chart's / 1h / 4h / 1D / 1W / 1M"; a higher interval only (question 9).
- **Rule** (amended before LP8, answer 1): computed on the higher interval's bars, then each chart bar shows the value
  of the last higher bar that had closed by then, by the strategies' existing rule (`app.backtest.signals.align_context`):
  a daily, weekly or monthly bar from the first chart bar of a **later** day, week or month (so a daily EMA on a 1h
  chart changes once a day, on the next session's first bar), an intraday one (4h) once its nominal end has passed the
  chart bar's end. A step line; the legend says "EMA 20 (1D)". The one Python implementation is unchanged, and so is
  the mapping: the chart and the alerts read the series the backtester already reads.
- **Where it counts** (the user's answer, 2026-12-12): the chart, **strategies** (the rule editor and the backtester:
  a condition on `EMA 20 (1D)` reads the same mapped series, so a backtest on 1h bars never sees a daily bar before it
  closed) and **alerts** (an indicator alert on a higher interval fires after the higher bar closes). The screener of
  LP9 reads it too. If the round grows past one session it splits into LP8a (the mapping and the chart) and LP8b
  (strategies and alerts).
- **Tests:** the mapping against a scalar golden loop on every bar, `check_no_lookahead` on random bars, the
  half-day sessions, the time zones; a backtest with a higher-interval condition against a hand-walked one; an alert on
  recorded bars; the existing indicators' and backtests' numbers unchanged (their golden tests untouched).

### LP9 — The free screener
- **Fields:** what is already computed on the last closed daily bar: last price and its age, day's change %, volume and
  its ratio to its 20-day mean, distance from the 52-week high and low, the volatility's percentile, the regime, the
  sector, and any indicator output of the registry with its parameters (and LP8's other intervals, if built).
- **Filters:** rows of `field  op  value` (and `crosses` from the rule editor), all of them AND, sorted by any
  column; saved screens by name; run on a watchlist or the trading universe (the user's answer, 2026-12-12: not the
  research universe).
- **Performance:** a background job with progress and Stop; results from cache within 200 ms.
- **Results:** a table (a click opens the chart; "Add to watchlist"), the count left out and why (no data, too young).
- **Tests:** the filter engine against hand rows, saved screens, the job's stop, the E2E on the fixtures.

### LP10 — CSV export everywhere it helps
- One shared button (the Planner's `CsvButton`, moved to `components/`): the backtest's trades and equity curve, the
  chart's bars with the visible indicators, the decision journal (with LP3's tags), the paper accounts' trades, the
  alerts' log and the screener's results.
- **Rules:** full precision and ISO dates in UTC with the exchange's zone in a column; English headers; the file names
  say what and when (`AAPL_1D_bars_2026-12-12.csv`).
- **Tests:** each table's columns and a round trip of numbers at full precision.

### LP11 — The close
- A combined `code-review` at `high` over the whole phase, the user guide's chapters and `controls.json` checked, the
  learn pages of the new statistics (LP4's table, LP8's mapping), the screenshots retaken, the demo of every round.

## The user's answers (2026-12-12, while planning)
| # | Question | Answer |
|---|---|---|
| 1 | When | In parallel with Phase QB, in its own session: merge `origin/main` before every push, take the next free ADR number |
| 5 | Tags | Three fixed groups (setup, mistake, emotion), each a list edited in Settings › Journal |
| 9 | Another interval | The chart, strategies and alerts (LP8 is large; it may split into LP8a and LP8b) |
| 10 | The screener's universe | Watchlists and the trading universe, not the research universe |

## Answers (2026-12-12, before LP1)
LP1 and LP2 are built in one session (the user's decision).

| # | Question | Answer |
|---|---|---|
| 2 | Earnings dates | The user's own dates (`app/data/earnings.py`, DT8's form) and Yahoo's earnings calendar, fetched only inside `providers/yahoo.py`, cached and refreshed at most once a day, `OFFLINE=1` fixtures only. The user's date wins over Yahoo's for the same symbol and quarter; every Yahoo date is marked "Yahoo, unofficial, may move" (and "estimated" when Yahoo says so) |
| 3 | Bank of Israel dates | The interest-rate decisions only, from a committed file (`backend/config/boi_rate_decisions.toml`) with the dates of the Bank's published schedule (source URL and the date read in its header); no CPI release dates. A test checks it parses, is sorted, has no duplicates; refreshed once a year |
| 4 | Trades on the chart | The decision journal's fills and exits on by default; the paper accounts' entries and exits for the chart's symbol off by default, behind one toggle in Settings › Chart |

## Answers (2026-12-12, before LP4)
| # | Question | Answer |
|---|---|---|
| 1 | Which decisions count | Only decisions that were entered and have an R: filled and closed at the target, the stop or neither. Void and open ones are out (and a fill past a level, which has no R). Skipped decisions are not mixed into the sums |
| 2 | The test behind "worse" and "better" | A two-sided permutation test of the tag's mean R against the decisions without it, with a fixed seed (the same journal gives the same p; Settings › Calculations' draws and seed, as QB3). The p of every tag of the three groups goes through Benjamini-Hochberg at Settings › Quant's q, by `fdr` in `app.backtest.evaluation` (QB3). A tag is flagged only when it survives the family; otherwise no word |
| 3 | The minimum | A new setting, Settings › Day trading › Journal › "Decisions a tag needs" (default 5, 1 to 1000), in `JournalSettings`. Under it: "too few", no number, no test, out of the family |
| 4 | Where | A new Lessons section in the Trade plan's Journal tab, above the decisions list. A click on a tag's row or on a day of the calendar filters the decisions list (LP3's Tag filter reused) |
| 5 | Paper trades | The same table by strategy (their LP3 tag), as a separate table, from the accounts' journals (`api/accounts.py`'s fills, without gone rows, as `paper_fills`) |
| 6 | The paper trades' measure (no stop, so no R) | The return of each entry-exit pair of a strategy on a symbol, side·(exit/entry − 1); a hit is an exit on the right side (LP2's win) with its Wilson interval; the mean and the total return. Their own BH family, apart from the tags' |
| 7 | The skipped decisions | One summary row for every skipped decision together (as DT13's skipped group), not split by tag |
| 8 | The heatmap's hour of entry | The decision's time (when it was recorded, the server's clock), in the exchange's clock: always a real hour, also on daily bars; a resting order filled later falls in the hour it was placed |

## Answers (2026-12-12, before LP5)
| # | Question | Answer |
|---|---|---|
| 1 | Which drawings | `horizontal_line`, `horizontal_ray`, `trend_line`, `ray`, `extended_line`, the two edges of `parallel_channel`, and `rectangle` as a zone |
| 2 | Live price or a bar's close | As the price alerts (the live price, or the newest 1m close) by default; "At bar close" in the form, on the interval of the chart the alert is made on, on closed bars only |
| 3 | A log chart | The line in the scale it was drawn on: straight in price, or in log price when the alert is made on a log chart, so it rings where the line shows; the scale is stored with the alert at creation (the drawings' model is unchanged) |
| 4 | Time between the anchors | `ChartEngine` draws a line straight in bar index (`drawings/anchors.ts`: a night or a weekend is one bar step), so the alert does the same, on the bars of the interval (and extended hours) of the chart it is made on, stored with the alert; past the last bar, the next bar's index, as the chart extends |
| 5 | Deleting a drawing with an alert | A question with three answers: delete both, delete the drawing only (the alert is paused, with the reason), or cancel; Undo of the drawing's removal puts the alert back too |
| 6 | A line whose end is past | The alert is watched only within the line's span: after a trend line's end (and a channel's edges, drawn as segments) it is Expired with a note, before its first anchor it waits; `ray`, `extended_line`, `horizontal_line` and `horizontal_ray` go on forward |
| 7 | A channel | One edge an alert: the form picks the upper or the lower edge, with the same Direction and Trigger as a line; both edges are two alerts |
| 8 | A rectangle | A zone between its two prices: Entering, Exiting, or Entering or exiting, watched only between its two times, Expired after them |
| 9 | Confirm: Never | The three-answer question is asked under every Confirm setting when the drawing has an alert (a choice, not a confirmation); a drawing without one is removed as today |
| 10 | Remove all drawings | The same three answers, naming the alerts; Undo puts everything back |
| 11 | The right-click menu | Right-clicking a drawing selects it (the left click's hit test), and the chart's menu starts with "Add alert on <drawing>" for a supported drawing; no other new items |

## Answers (2026-12-12, before LP6)
| # | Question | Answer |
|---|---|---|
| 1 | What a template carries (question 7) | Indicators only: per item the id, its version, every param, the style of each output, visibility and the pane's height (`pane_stretch`). Not the chart's type, scale or background: the chart's look stays in layouts and the default chart |
| 2 | Apply | Two buttons, **Replace** (the chart's indicators give way to the template's) and **Add** (next to the ones there), no new setting; no confirmation; Undo in the message (and Ctrl+Z) puts back what was there in one step |
| 3 | Add, a duplicate, the limit | An indicator already on the chart (the same id and effective params) is not added again, and the message says how many were skipped; past the 20 indicators the template adds up to the limit and names what did not fit, it does not fail whole |
| 4 | A missing indicator or another version | **The whole apply stops** (the user's choice, against the proposal to apply the rest): nothing changes on the chart and the message names every problem |
| 5 | A grid of several charts | The active chart only |
| 6 | Importing a settings file | Merged by name: a template in the file replaces the one of the same name, the others stay; a file from before LP6 (no `templates`) leaves the templates as they are. Templates are their own document store in `app.db` (not the settings document), so the backup holds them and My defaults do not change |
| 7 | Where in the Indicators dialog | A **Templates** group in the left column (with its count) beside All, Favourites and Recently used: each template with its indicators and Replace, Add, Rename and Delete; **Save as template** at the top of the list; Enter on a template is Add |
| 8 | Save as template with a name that exists | Asks "Replace template X?"; after replacing, Undo in the message puts the old template back |
| 9 | What blocks (follows 4) | Every difference: an indicator missing from the registry, another version (even when every param still fits: a version bump says the computation changed), a param added or removed, a value out of range, an output gone. A template applies only when it is exactly right as saved |
| 10 | A blocked template | Only shown: the message lists every problem and the template's row says "Can't apply" with them; to fix it, add the indicators again, save over it (Replace) or delete it. No "apply the rest" and no automatic update |
| 11 | My defaults on apply | Not used: the template's params and styles only; an output without a style of its own looks as it did when saved (the registry's), as ADR 0139's "copied in, never read as a fallback" |

## Answers (2026-12-12, before LP7)
| # | Question | Answer |
|---|---|---|
| 1 | The formulas (question 8) | `A / B` and `A − B` only. No `A − k·B`: QB1's β moves over time, and a β fitted on the whole history is lookahead |
| 2 | A pair's OHLC | The open from the two opens and the close from the two closes; the high and low are the max and min of that open and close (no true range inside the bar). A pair is drawn as a line by default, with a note that says why |
| 3 | Where a pair is made | Typing `AAPL/SPY` or `AAPL-SPY` in the symbol search (and in Compare) opens it as a pair and saves it as a synthetic definition with Phase K's mark; also a fifth kind, Pair, in the existing synthetic dialog |
| 4 | Legs in different currencies (TEVA.TA against SPY) | **Converted to dollars through the rate** (the user's choice, against the proposal to allow the ratio unconverted and refuse the spread) |
| 4a | Which rate, of which day (follows 4) | The app's one dollar rate (Settings › Market data, DEF5); each bar takes the last rate published **before its day**, so no bar sees a rate not yet published, intraday bars included. A bar with no earlier rate is left out, never filled |
| 4b | The ratio too (follows 4) | Yes: the shekel leg is put in dollars before either formula, so TEVA.TA/SPY is TEVA in dollars over SPY |
| 4c | Two shekel legs (follows 4) | Stay in shekels: only legs in different currencies are converted |
| 5 | The indexed scale's base | The first visible bar (Lightweight Charts' `IndexedTo100`), not the first loaded bar |
| 6 | Baseline's level | The first visible bar's close by default, no new setting |
| 7 | A pair in the rest of the app | As any Phase K symbol: indicators, Compare, the backtester, alerts and watchlists, no volume, on every interval both legs hold from 1m up (no seconds, no extended hours); an inner join on time. The Planner and the paper accounts refuse a pair with the reason |
| 8 | A spread at or below zero (raised by the code) | Refused with the reason: the chart (a line), the indicators, Compare and price alerts always work; every feature that needs a positive price (the backtester, volatility, risk, Trade plan and the like) refuses a spread with a bar at or below zero, and the log, % and indexed scales are locked on it with a tooltip. A spread that stays positive works as any symbol |

## Answers (2026-12-13, before LP8)
| # | Question | Answer |
|---|---|---|
| 1 | The mapping rule | The existing rule everywhere (`align_context`, ADR 0036): the chart, the rule editor, the backtester and the alerts read one series, and no existing number changes. A daily, weekly or monthly bar reaches the chart bars of the next day, week or month (one bar later than the plan's first wording, which named `close_times`); an intraday higher bar once its nominal end has passed the chart bar's end. A replay's cut and a live higher bar that has not closed need nothing more: the current day, week or month is never read, and the backend drops a higher bar that has not closed by now |
| 2 | The intervals | 1h, 4h, 1D, 1W and 1M, each only when longer than the chart's |
| 3 | Half days | Moot under answer 1: the daily branch goes by period keys and never reads `_session_minutes`; a half day's bar arrives the next session, as any day's |
| 4 | Which indicators cannot take another interval | A flag of `IndicatorSpec`, listed by `GET /api/indicators`: blocked are `vwap`, `order_flow` and `opening_range` (session-anchored), `avwap` (a time anchor), `news` and `auction_volume` (data attached to the bar), `calendar`, `espp_price` (reads days already) and `pivots` (drawn to the left); and `prev_hlc` (it reads the period before already), added by the round's review. Open: every other one, the indicators that read other symbols (`residual_mr`, `beta_vs`, `corr_vs`, `rel_strength`) included, as the backtester already runs them on a context interval |
| 5 | Strategies | Every interval longer than the decision interval, from the list of answer 2 (a superset of each profile's context: saved strategies read as before, and no number changes) |
| 6 | A chart at or above the indicator's interval | Equal: drawn on the chart's bars as an indicator without an interval. Longer chart: the indicator keeps its interval, nothing is drawn and the legend says why; back on a shorter chart it is drawn again |
| 7 | The look | Every line output as steps, in a pane too (RSI 1D); a histogram stays a histogram; markers once, on the first chart bar that receives the higher bar; a background tint covers the whole higher bar |
| 8 | One round or two | One round, LP8 |

## Answers (2026-12-13, before LP9)
| # | Question | Answer |
|---|---|---|
| 1 | Where | A page of its own on the navigation rail (a view beside Calendar), with "Open screener" in the command palette |
| 2 | Combining the filters | **Groups, each with its own operator over its rows (AND, OR or XOR), and every group must pass (AND between groups)** (the user's choice, against the proposal of AND only) |
| 2a | XOR over more than two rows (follows 2) | **An odd number of its rows true** (chained XOR, as in logic; the user's choice, against "exactly one") |
| 3 | Which bar | The last closed daily bar only (`last_closed`): no live price, no lookahead, the bar's age in a column |
| 4 | The fields | The plan's (last price and its age, day's change %, volume and its ratio to its 20-day mean, distance from the 52-week high and low, the volatility's percentile, the regime, the sector, any indicator output of the registry, also on LP8's longer intervals) and two more from the same bars: ATR % (ATR 14 over the close) and the gap % (the open against the previous close) |
| 5 | Heavy indicators (forecast, calendar) | Allowed, inside the job (progress and Stop); only what gives no honest value on a daily bar is blocked (the `intraday_only` indicators) |
| 6 | A saved screen | The filters, the source (a watchlist or the trading universe) and the last result with the time it was computed (as Ranking's board); the result does not go into the settings file's export |
| 7 | An alert on a screen | Left to Phase NT (NT1) |
| 8 | One round or two | One round, LP9 |
| 9 | A stale last bar (raised by the code) | A symbol whose last closed daily bar is older than the newest one among the run's symbols on the same trading calendar (NYSE, Tel Aviv, always open) is left out, with both dates; the Age column shows every bar's age |

## Answers (2026-12-13, before LP10)
| # | Question | Answer |
|---|---|---|
| 1 | Where the file is made | In the browser, from the data already loaded (every table holds the API's values at full precision; the backend rounds none of them). No new endpoint, no API change |
| 2 | The chart's bars | Every loaded bar (the first 5000 and every older page scrolled in), up to the cursor in a replay |
| 3 | The chart's indicators | The visible ones only: each output drawn as a line or a histogram (no markers, no backgrounds); an indicator from a longer interval (LP8) with its value on each chart bar, as drawn |
| 4 | Times | ISO 8601 in UTC (`2026-12-12T14:30:00Z`) with the exchange's zone in a column; a daily, weekly or monthly bar stays its date (`YYYY-MM-DD`) |
| 5 | Excel | Comma and a byte-order mark, as the Planner's files (which stay byte for byte as they are) |
| 6 | The file's name | The plan's pattern plus the name where there is one (`AAPL_1D_bars_2026-12-13.csv`, `AAPL_1D_trades_MA-cross_2026-12-13.csv`, `screener_Momentum_2026-12-13.csv`); a character a file name cannot hold becomes `-` |
| 7 | The tables | The plan's six, and the Leaderboard and the Ranking |
| 7a | The Leaderboard (follows 7) | The board's rows as shown (the sector's reading too), one per family and side |
| 7b | The Ranking (follows 7) | Two files: the board and the forward record |
| 8 | The screener's symbols left out | A separate file (symbol, reason), beside the Left out list |
| 9 | The journal's columns | The main fields and the tags: time, symbol, interval, side, entry, stop, target, confidence, p, units, entered, the outcome (fill, exit, R), void, the notes, and a column per tag group (setup, mistake, emotion) with the names joined by `; ` |
| 10 | The paper accounts | Two files: every trade (the open ones too, with an `open` column) and the agent's journal |
| 11 | The button | As the Planner's: "Download CSV" with the name `Download CSV: <what>`, one pattern in `controls.json` |
| 12 | One round or two | One round, LP10 |
| 13 | Heikin Ashi and ADJ (raised by the code) | The bars as drawn, with an `adjusted` and a `transform` column; `heikin-ashi` in the file's name when it is on |
| 14 | A filter on screen (raised by the code) | The rows as shown: the journal's Only <symbol> and Tag, the Leaderboard's sector and the screener's sort; with no filter, everything |
| 15 | The screener's headers (raised by the code) | The label and the key, `Change % (change_pct)`, one header row |

## Answers (2026-12-13, before LP11)
| # | Question | Answer |
|---|---|---|
| 1 | A review finding that changes a number the app shows | **Fixed in LP11 with an ADR** (the user's choice, against the proposal to record it and move it to LP12) |
| 1a | When (follows 1) | **Fix them all and report at the end** (the user's choice, against showing each one first) |
| 1b | A fix that moves a value pinned by a `test_*_unchanged` snapshot or a golden model (follows 1) | Recorded and moved to **LP12**, not fixed in LP11: LP11 fixes only numbers no unchanged or golden test pins |
| 2 | LP8's learn page | A new page, `higher-interval.md` |
| 3 | LP4's table | The Lessons section of `decision-journal.md` grows a worked example (every number checked by a test) |
| 4 | More learn pages | Pairs (`synthetic-symbols.md` extended), the screener (`screener.md`) and the events calendar (`events-calendar.md`, LP1: `calendar.md` is C0's indicator page); not templates |
| 5 | The demo | One path in the order of the screens replaces the rounds' ten paths, which move as they are to `docs/history/handoff-log.md`; one Windows test block at its end |
| 6 | An entry section in the guide | Yes: "Phase LP: what's new and where" in `getting-started.md`, after "The five views" |
| 7 | A run on real data | `scripts/lp_real_run.py`, run on the user's machine through the API: one screener run on the trading universe and the watchlists' calendar for 90 days by kind and source; saves `data/lp-real-run.txt` |

## Questions still open (each asked before its round)
6. ~~**Alerts on drawings:** which drawings, and on a live price or at a bar's close by default?~~ Answered before LP5.
7. ~~**Templates:** indicators only, or also the chart's type, scale and background?~~ Answered before LP6.
8. ~~**Pair symbols:** `A / B` and `A − B` only, or also `A − k·B` with a hedge ratio (QB1's β)?~~ Answered before LP7.
9. ~~**Another interval:** the mapping rule, the intervals, the blocked indicators, strategies, the look?~~ Answered before LP8.
11. ~~**The screener:** where, how filters combine, which bar, the fields, heavy indicators, saved screens, alerts, one round?~~ Answered before LP9.
