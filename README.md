# ChartLab

A personal, local, TradingView-style platform for charting, research and honest backtesting, with a home-vs-market
financial planner. Built so that one Python implementation of each indicator serves the chart, the learn pages, the
backtester and a future **paper-only** agent.

> **Status (2026-12-01):** Phases 1–4 (charting, learning, research tools, backtesting), the planner phases H, J
> and K, Phase A (Alpaca market data) and Review 3 (a review of the whole app, rounds V0–V8) are complete, and
> Phase E (equities by sector) is in progress (E0 to E4 done: the universe, the backfill queue, the sector
> research, backtests by sector, realized volatility from the 5m bars, official auctions, trading halts, news and
> order flow; E5, crypto, is in progress);
> Phase G (look and feel, [DESIGN_PLAN.md](docs/DESIGN_PLAN.md)) is in progress (G0 to G9 done: the foundations,
> the shell, the verdict cards, the backtest results, Research at full width, the market overview, the planner's
> results, the indicators dialog, alerts and several charts at once; dates as DD/MM/YYYY with a calendar field);
> Phase 5, the paper-only agent (recommendations for each trader profile and live paper accounts,
> [PHASE5_PLAN.md](docs/PHASE5_PLAN.md)), is done: AG0 (the frame), AG1a (priced entry orders) and AG1b
> (recommendations as order tickets and the Agents view), AG2 (live paper accounts in shekels), AG3
> (reconciliation against the final data, and execution realism), AG4 (portfolios, limits and the kill switch) and
> AG5 (honest evaluation against the models' band), AG6 (a meta-label filter on the recommendations, shown only)
> AG7 (Claude explains a ticket and reviews a profile's records) and AG8 (learn pages, the guide's read-through
> and the phase's review, [PHASE5_REVIEW.md](docs/PHASE5_REVIEW.md)).
> Live status: [HANDOFF.md](HANDOFF.md) (Hebrew) · sequencing: [PLAN.md](PLAN.md) · rounds:
> [docs/ROADMAP.md](docs/ROADMAP.md) · Phase 4: [docs/PHASE4_PLAN.md](docs/PHASE4_PLAN.md).

![ChartLab: AAPL daily with Bollinger Bands, RSI and the forecast fan](docs/img/chartlab.png)

The screenshot uses the synthetic end-to-end fixtures; real data comes from Yahoo (or Tiingo, or Alpaca) on the
user's machine.

## Highlights

**The user guide** (in the app, first in Learn pages, and in [docs/guide](docs/guide/getting-started.md))
- Getting started, The chart, Indicators and analysis, Data, Strategies, Markets, Sectors, the Planner, The paper
  agent, Troubleshooting and FAQ, and Reference (a glossary and every keyboard shortcut): every control with a line,
  screenshots of the test data, and a `?` on each sidebar tab, dialog and view that opens its section; a coverage
  test walks the app, backtests, planner runs, paper agents and accounts included, and fails when a control has no
  line in the guide.

**The screen**
- **Fits the window** (UT1, ADR 0181): a key number stays on one line, a size smaller when it does not fit; tab
  and section rows scroll sideways instead of wrapping; page headers wrap instead of cutting; the right rail scrolls
  inside its column at 800 px; empty pages say so with the action that fills them.
- **The right rail** (UT2, ADR 0182): names beside its icons at a click, kept; the buttons you use pinned (a
  right-click or Settings › General › Side panel tabs), the rest under More tabs at its foot, so it fits 1280×800;
  views cross-fade and the side panel's content slides in, with no motion under reduced motion.
- **A wide and split side panel** (UT3, ADR 0184): each tab keeps its own width, Strategy opens at half the window
  and Widen the panel makes any tab so; Open below (or Shift+click on the rail) shows a second tab under the first,
  with a line between them; from 600 px Strategy, Scan, the Journal and the leaderboard lay out in two columns.
- **The notification centre** (UT4, ADR 0189): a bell in the top bar with the unread count keeps, for a year, the
  alerts and watchers that fired, the follow-ups, the paper accounts' notes, a failed backup and the app's failures
  and Undo toasts, whatever the channels say; a click goes where it happened, and every window shows the same.
- **Today** (UT5, ADR 0192): a rail page of what changed in your own things since the last look: what fired, the
  paper accounts and their fills, the journal's closed decisions, today's and tomorrow's calendar, the agent's
  proposals, data problems, the watchlists' movers and the portfolio's new rows and moves; each row opens where it
  lives, and Mark all as seen moves the boundary in every window. It can be the start-up view.
- **Charts on the pages** (UT6, ADR 0193): a backtest's equity and rolling statistics, the portfolio's value, the
  research lines, Israel over time and the Planner's charts read the point under the pointer on a line above the
  plot, zoom by a drag or Ctrl and the wheel (the value axis fitting the range, Reset zoom beside it) and save a PNG
  with their title and legend in the current theme.
- **The navigator under the chart** (UT8, ADR 0196): a thin strip with every loaded close and the visible window as a
  box: drag it to move, drag an edge to zoom, click beside it to jump; it follows the chart's zoom and scroll, loads
  older bars at its left end and stops at a replay's bar. Off in Settings › Chart.
- **The Planner's results as a story** (UT7, ADR 0195): each result opens with one sentence that answers the tab
  (the end value in real shekels, the nominal in brackets), then its main chart, then the numbers; the run's own
  notes stay in view and the model's fixed assumptions fold under "Assumptions (N)", open on a tab's first time.
- **Repay the mortgage early, or invest?** (Planner › Mortgage, ADR 0300 to 0304): repay and shorten, repay and lower, or invest, side by side on
  the same money every month; the bank's fee by the law, part by part; the yearly return from which investing leaves more, after tax, with
  its graph and its range over drawn worlds; the money new, or from a sale of a holding with its real tax; which track to repay first; and
  the same repayment from every start in history, into a mix or into today's portfolio, as a histogram split by the Bank of Israel's rate.
  **Or refinance it:** an offer for each track, what is left of the lower rate after the fee, the rate below which it pays, what waiting for the
  next reduction of the fee is worth, and how often it paid over every month in history. Two learn pages explain it with an example and
  exercises to solve by hand. An estimate, not advice.
- **The best route in hindsight** (Planner › Hindsight, ADR 0279 to 0289): the most a list of stocks could have left on your deposits,
  net of costs and tax, when one may decide only once in a while; every purchase and sale by date, beside an equal split and the
  S&P 500; the money over time, linear or log, painted by what was held, a colour a name; and the net profit between deposits.
  Limits on demand: the weights of a portfolio (a range for each stock, your own, or the best fixed ones), at most so many
  switches or stocks, a standing order, or the best days; beside them, the same plan with no limit.
  On a click: what knowing the future was worth, a step at a time; how often to decide and in which month; what each cost, limit
  and the dollar take; and the same sum put in at once, evenly, or on its best days.
  The surtax on demand, and the same deposits in a study fund first, where no switch is taxed.
  The same plan over other periods: a map of start by length, and every start in history with how few of them are separate.
  Could it have been known: the last winner, the last loser, an equal split and the S&P 500 among 10,000 random routes, and whether a
  winner goes on winning. Stocks are typed, taken from a list, or picked from today's S&P 500 and Nasdaq-100 (one by
  one or all at once), and whole ETFs.
  A ceiling for the past, never a forecast.
- **Results that know their inputs** (UI1, ADR 0255): in the Planner and the backtest, results of other inputs are dimmed
  under a line that says so, with **Run again** and `Ctrl+Enter` from any field; under each headline number of Market
  and Apartment stands its difference from the previous run, or from a run you keep as the baseline; the account (real
  shekels too) and the apartment (value, mortgage, net worth) are drawn along the plan, and the monthly tables open
  from a row a year.
- **Flow** (FL1, ADR 0245): one short name for a symbol on every screen (SPX, not `^GSPC`); a right-click on any
  symbol, in every list, opens it on the chart or beside it, makes an alert or a note on it, or adds it to the
  watchlist; `Space` and `Shift+Space` go through the watchlist from the chart; the window's title shows the
  symbol's price and the unread count; `Ctrl+K` opens on the last five commands and puts any page in a window of its
  own for a second screen; the movers and the Screener show a line of the last 20 closes; a term with a dotted
  underline (PBO, QLIKE, VaR) shows its definition on hover.

**Settings and my defaults**
- One Settings dialog on the gear: its 23 sections in a list under five headings (Display, Data & analysis, Money,
  Automation, Defaults & app), a dot beside a section that differs from the app's defaults, a search over every
  setting, **Changed only** (every setting you changed, each with its own Reset; FL1, ADR 0245), Reset section and
  Reset all with Undo, and Export/Import of a JSON file. The settings live in
  `app.db` (in the backup, kept through a cleared browser), with a copy in the browser so the theme never flashes;
  two windows keep each other's changes.
- **Settings › Numbers** (ADR 0120): the digits of each kind (0 to 2, statistics and the ₪/$ rate up to 4), prices
  by tick or fixed, five rounding modes, the thousands separator, negatives as −1.23, (1.23) or red only, "+" on
  gains, compact large numbers, a bare zero, and gains and losses coloured or not, with a live preview. The screen
  and the backend's notes follow at once; computed, saved and exported values keep their full precision.
- **Settings › Dates & time and Currency** (ADR 0121): dates as 20/11/2026, 2026-11-20, 11/20/2026 or 20 Nov 2026
  (typed dates read the same way), a 24- or 12-hour clock, the week from Sunday or Monday, seconds on the clock or
  on events too, events as "3 min ago" up to a week, and the time zone; ₪, ILS or NIS and $ or USD, before or
  after the number. The chart's crosshair and the backend's notes follow.
- **Settings › General and the interface** (ADR 0123): the start-up view and each page's tab (or the last ones),
  restoring the last session or one chart on a start-up symbol and interval, asking before removals (never, bulk
  only, always), how long messages stay, sounds for alerts, long runs and new recommendations, and browser
  notifications by kind; density, motion, the gain/loss colours (green/red, reversed, blue/orange, or two of your
  own for numbers and tables, made readable on every theme, QW1, ADR 0248) everywhere at once, a bold focus ring, the text and numbers fonts, five text sizes and the chart's own, the correlation pair,
  bold gain/loss text and the heatmap's strength.
- **Settings › Chart and the default chart** (ADR 0125): grid lines, a crosshair that sticks to the close or the
  OHLC, the legend's values, the bars at opening and the right margin, dashed session breaks and a countdown to the
  bar's close on the price axis, the grid's split and small-chart size, and **Save as default chart**: a new chart
  of the grid (and the start-up chart) opens with its indicators, type, scale and interval.
- **Settings › Market data and Storage** (ADR 0129): the providers' order (each key shown as set or not, never the
  key) and Offline (after a restart), the watchlist's and the headlines' refresh, the cache times, the backfill's
  first year, and **one dollar rate** (the Bank of Israel's, Yahoo's after its last day, or Yahoo's) that a plan
  keeps once edited; the files' sizes, **Clear the bars cache** with Undo, when backups are made and how many kept, a
  second backup folder, the memory and bars a run may use, and what this browser keeps. Settings › Currency adds
  the home currency (₪ or $), the other currency in brackets on the summary cards, and € and £.
- **Settings › Calculations and Backtests** (ADR 0131): how a run's volatility, Sharpe and Sortino are annualised
  (measured, 365 or 252 days), a risk-free rate that idle cash earns, the sample or population σ, the Risk card's VaR levels, the luck
  check's draws and seed, the share held out and the trades a leaderboard row needs; the capital and costs the run
  forms open with, a new strategy's sizing and the profile at start-up. A change applies to new runs only, each run
  records what it used, and a result computed with other values says so. Save as my default on the Backtest form
  writes them; the Trade plan's Account and Risk % are a my default too.
- **Settings › Agents and Claude** (ADR 0134): a new paper account's capital, limits for each profile and target
  volatility; a new board's count of recommendations (each sized on the capital over it), capital, target volatility
  and the meta-label line; the paper service's step and background hours; the meta-label filter's minimums. Each
  Claude task's model and effort, the longest answer and a monthly budget above which no call goes; every answer's
  estimated cost is kept in `app.db`, the month's spend shows in Settings and under every Claude button. An account
  already started and a board made before keep their numbers.
- **Settings › Planner** (ADR 0138): a new plan's worlds, seed and block, inflation, study and provident
  funds and retirement (the forms follow them until a value is typed, with Save as my default and Reset to app
  default; every run says what it used, Compare its seed), the worlds from which a run goes to the background, the
  alert service's checks, cooldown, refresh and history, and the news marks and counts.
- **Settings › Tax** (ADR 0216): every tax choice in one place: the gains and dividend rates, how a sale's gain is
  counted, and what a year does with its losses (Strict, By the law, Lenient, or a switch per rule), for the real
  portfolio's tax by year and for a plan taxed every year.
- **Settings › Equity** (ADR 0137): a new Equity plan's base, start, ESPP, RSU and Worlds (the tab follows them
  until a value is typed, with Reset inputs, Save as my default and Reset to app default), the assumed CPI after the
  known tax years (every run says which it used), a chart's first Equity compare panel and Sweep, whether a new
  Market plan adds the Equity sales, and the Worlds' concentration line, Real or Nominal first and the opening view.
- **Save as my default** on a form (the Risk tab first) keeps its values as the ones it opens with; **Reset to app
  default** forgets them. Settings › My defaults lists, edits and deletes them. The app's own defaults never change.
- **My indicators and drawing tools** (ADR 0139): Save as my default on an indicator's settings (its inputs, and each
  line's colour, width, line style and visibility) and on a drawing's (colour, width, line style, fill, text size);
  a new one opens with them while what is on a chart, in a layout or the default chart keeps its own. **Settings ›
  Indicators & drawings** lists, edits and deletes them, with the magnet, Stay in drawing mode and the favourite
  indicators, all in `app.db`.
- **Settings › Keys & privacy** (ADR 0141): each key (Alpaca, Anthropic, Tiingo) set or not with the command that
  sets it, never the key; what leaves the machine, by host (what is sent, when, with which key); the log level,
  applied at once. **About** shows the versions and the data folder, and **Copy diagnostics** copies them with the
  keys as yes or no and the settings that differ from the defaults, for a bug report.
- **Knobs and calculation defaults added after DEF** (ADR 0188), each at today's value: the chat's tool calls,
  proposals, research runs a day and conversations kept; the recent symbols (0 hides them); the volume profile's rows,
  value area and width (a drawing keeps its own); one wait for the background checks; the `.ics` event length and
  Export ahead. Settings › Quant adds seasonality's fewest days, turn-of-month days and Holm level, relations' break
  rows, factor days and |t|, the research agent's conditions and pairs' share, and the board's calibration bins, each
  recorded in its run.

**Your data, backed up**
- The backend backs up `app.db` (strategies, layouts, agents, accounts and their journals) once a day and `bars.db`
  once a week, consistent while the app runs and checked before it counts; kept in tiers (7 days, 4 weeks, 12
  months), with a second copy in a folder of your choice (e.g. OneDrive). Settings › Storage shows them and backs up
  now; `.\scripts\restore.ps1` puts one back and keeps the file it replaces. The copies in the second folder are
  encrypted once `.\scripts\backup-password.ps1` made their password (DH1, ADR 0291): keep it, nobody can recover it.
- `app.db` carries a schema version: a new version that changes it backs it up first and upgrades it all at once (or
  not at all), an `app.db` newer than the code is refused, and `.\scripts\rollback.ps1` puts back the file from
  before the last upgrade with the code that read it. Settings › About shows the commit and the version.
- **Quick to open** (DH2, ADR 0292): the portfolio's numbers are kept in memory until something they are computed from changes, and a page
  opened first does not load the chart under it.
- **One process, one window** (OP1, ADR 0207; FL1, ADR 0245): the desktop icon opens ChartLab in a window of its own
  (Edge, Chrome or Brave; a tab in another browser) and starts one backend that serves the built page on
  http://localhost:5173 beside the API on 8000, building the page again first when an update changed it (a failed
  build shows the last one); the paper accounts' hidden backend serves the page too. The first download is about
  half of what it was: the side panel's tabs, Settings and the learn pages load when first opened.
- **Demos** (OP3, ADR 0210): `.\scripts\demo-videos.ps1 UT` records a phase's walkthrough on the test data (each
  step's number and line on the screen, one video per test, into `data/demo-videos` with a page that lists them);
  the walkthroughs are E2E tests, so CI runs them too. `.\scripts\demo-day.ps1` checks, with ChartLab running, the
  demo steps that need your own data through the app's API, read only, and saves `data/demo-day.txt`: PASS, FAIL
  or SKIP by step number, never an amount, a holding or a key.
- **The demo centre** (DC1, ADR 0276): **Demo steps** in the top bar opens a window that floats over every view with the
  steps that wait for you, as `HANDOFF.md` has them; mark each passed or failed with a note, run the demo day from it, and
  copy a report for Claude after reading it. In December, Portfolio › Income & tax lists three things to ask your bank.
- **The look matrix** (ER0, ADR 0220): `.\scripts\look-matrix.ps1 before` shoots every theme with every chart
  background, every view in Dark and Light, the page backgrounds, Terminal mode, and the Portfolio and your own gain
  and loss colours in every theme, on the test data into
  `data/look-matrix/before`, to compare a change to the look before and after. A selected control looks the same
  everywhere: filled with the accent, no frame.
- **Chart backgrounds that keep out of the way** (ER1, ADR 0223): the Ticker tape runs in its own band under the
  volume, cut before the price scale, on the active chart of a grid only; every background stays at about 12 %, the
  drifting candles larger rather than stronger; Ghost is soft and said to be decorative.
- **A gallery of chart backgrounds** (ER2, ADR 0226): Settings › Appearance shows each background as a small tile, in
  groups (Plain, Patterns, Picture, Animated, Data), and a click puts it on the chart; four new patterns (Dots,
  Blueprint, Grain, Hatch); and Regime, the Market Regime indicator's blue and orange tint behind the bars without
  its line in the legend.
- **Themes that follow Windows** (ER3, ADR 0229): the accent "Theme's own" by default (amber on Amber terminal,
  terracotta on Paper, blue elsewhere); Follow Windows switches between a day and a night preset of your choice as
  Windows does; two more presets, High contrast (text at 7:1) and True black (for OLED screens).
- **Where am I** (ER4, ADR 0231; DP1, ADR 0335): on every page but the chart Today and Portfolio stand after the views (the
  chart's rail has them), and a chip names the other pages (Calendar, Screener, Watch board, Wall, Status) and switches between them; Today shows what is new first and folds the rest into one line; an empty
  Watch board or Portfolio shows its first step in the middle, under a sketch of the rows to come.
- **The chart's extras** (ER5, ADR 0235): a chart's own background from its right-click menu, kept in the layout
  (As in Settings by default); a snapshot with the background under it, as the screen shows it (the camera menu's
  With the background, remembered); and in a bar replay every chart's watermark says REPLAY and the date it shows.
- **Backgrounds behind the pages, and Terminal mode** (ER6, ADR 0239): Settings › Appearance can lay the chart's
  background behind Today's and Markets' cards too, softly and only between them; on Amber terminal, Terminal mode
  writes the numbers in a monospace font and draws the candles in amber, rising ones hollow.

**Charting**
- Candles, hollow, bars, line, area, Heikin Ashi and Baseline (a line, area or baseline of the open, high, low or
  close, its compared symbols following it, ADR 0117, 0158); log, % and indexed-to-100 scales; **pair symbols**:
  type `AAPL/SPY` or `AAPL-SPY` for a ratio or a spread of two symbols, charted, compared and backtested like any
  symbol (ADR 0158); intervals from 1s to monthly (seconds built
  from the consolidated tape's trades, with a bid-ask spread pane), with extended hours for US stocks; compare up
  to three symbols; **up to four charts at once** (side by side, stacked or 2 × 2), each its own symbol, interval and
  indicators, with the crosshair and the time span synced by time; named layouts, several watchlists, undo/redo,
  `Ctrl+K` palette. Each watchlist picks its **columns** (ADR 0175): the quotes' and the screener's fields (gap,
  volume against its 20-day mean, distance from the 52-week high and low, ATR %, the volatility's percentile,
  the regime, the sector), one request for the whole list, sorted within each section.
- **Live prices** for US stocks and ETFs (with Alpaca keys): the forming bar and the watchlist follow IEX's trades
  as they happen; the stored bars stay consolidated (SIP).
- **Crypto**: BTC, ETH and SOL against the dollar on UTC days, every day of the week; daily bars from Yahoo, intraday
  bars and the live price (the quotes' midpoint) from Alpaca's crypto data, seconds charts from the quotes, the
  spread by hour, and live tiles first on the Markets page.
- **87 indicators**, picked in a dialog of groups, favourites and recently used, with a preview of each on the
  chart's last bars; each verified like a DUT: a scalar golden model on every bar, TA-Lib where it applies, and
  property tests including no lookahead.
- 20+ drawing tools (trend lines, Fibonacci, channels, ranges, XABCD and head-and-shoulders patterns, a trade plan),
  market structure (gap zones, pivots, previous-period levels) and a Data window.
- Bar replay with a tested no-lookahead guarantee for every indicator; eight themes (following Windows if you
  like) and thirteen chart backgrounds, a chart's own included.
- One shell for every view: ChartLab's mark and a view switch (Chart, Markets, Sectors, Planner, Agents) at the
  start of the top bar, the chart's controls only on the chart, the side tabs in named groups (Market, Analysis,
  Strategy, Data, Learn), and on a wide window a learn page beside the chart instead of over its price scale.
- Consistent controls: every select, number and date field styled once from the theme's tokens; number fields
  show thousands separators and their unit inside them (₪, $, %, bps; the chart's money fields in the symbol's
  currency), right-aligned and wide enough for their whole value (money up to 1,000,000,000); labels above the
  fields; a refused value stays as typed with its reason under the field until it is fixed, and holds its form;
  times and months typed as HH:MM and MM/YYYY (24 hours) like the dates. One set of buttons (primary, secondary,
  ghost, danger), segmented strips that are radio groups, badges, KPI tiles, notes and empty states shared by every
  screen; one trader profile, Day to Long-term, shared by the Strategy tab, the Leaderboard, Recommendations and
  Reviews; a headline size for panel titles and key numbers; empty panels say what to do with a button that does
  it; one fixed colour per sector wherever sectors are drawn.
- Dates read DD/MM/YYYY everywhere. A date field is typed (the slashes come by themselves) or picked on a small
  calendar with month and year selects, which offers only the days the field takes: the symbol's trading days on
  fields that read data, every day on the Planner's.
- When ChartLab's server does not answer, one note over every view says so and from when the screen is (QW2, ADR
  0249): what was read stays, and the rest fills in and is saved by itself when the server is back.
- Accessible: text keeps WCAG AA contrast in every theme and accent (a unit test checks each one), every control
  is reachable from the keyboard with a visible focus ring, and an axe-core scan of every screen runs in the E2E tests.
- A fast and steady CI (ADR 0174): every push to `main` runs the static gates, the frontend and the backend's
  tests in six shards on ubuntu and Windows, with the same Hypothesis examples each time; coverage, the random
  search and the time budgets run nightly, and the known flakes are kept in [docs/FLAKES.md](docs/FLAKES.md). A push
  of documents only runs a one-minute check that every relative link names a file, and leaves the last code push's
  run alone (ADR 0209).

**Learning**
- A learn page for every indicator: derived formulas (KaTeX), live widgets on random or real symbols, event studies
  with intervals, the measured impulse/step/frequency response of each filter, and guided replay exercises.

**Research tools**
- OHLC forecast as probabilities, validated walk-forward against a naive benchmark, with calibration and
  forecast-vs-actual; volatility cone and HAR forecast; trade-plan probabilities (target first, stop first, Kelly).
- **A setup's own history** (the Trade plan's History tab, ADR 0122): every past firing of an opening-range
  breakout, a level cross or a strategy's entries played to the drawing's target, stop and horizon, R gross and net
  of the engine's costs side by side, the hit rate against its net break-even by a Wilson interval widened for
  every configuration tried (Šidák), the lift over a random bar, the regime x volatility cells and MAE/MFE.
- **The session clock and exit rules** (the Trade plan's Plan tab, ADR 0124): Same time of day reads only the past
  paths that started within ± k bars of the entry's place in its session, each closed at its session's flat-by (the
  close, early closes included, or your time), with the share still open at flat-by, its price fan and the recent
  window beside all history; stops by the opening range, %, K × ATR or the History Run's MAE, targets as R or its
  MFE, on the symbol's tick, applied to the drawing once, with every refusal's fix and a spread floor.
- **Sizing and the pre-trade check** (the Trade plan's Size & check tab, ADR 0126; paper only): the drawing's size
  under every limit (max loss, position cap, largest order, cash after a buffer, Kelly at the History Run's lower
  bound, the evidence ladder's cap, the correlated bet) with the binding one marked, at a fresh price that shows its
  age; PASS or BLOCK with every reason and its fix (the stop's side, reward to risk, the day's risk and trades, the
  entry window, a duplicate, a stale price), today's entries added by hand, a paper account read as the capital,
  a list's budget split by weight checked in order, and Check against my limits on an agent's ticket.
- **Setups, the ORB scan and plan alerts** (ADR 0127; paper only): five built-in daily rules (closing high, bull
  flag, reclaim of the mean, RSI under 30, oversold bounce) read by the backtester, the agents and the History tab;
  the Scan tab's opening-range states today (closes first, then highs and lows), most traded first, with the
  survivorship bias stated; alerts on a time of day (early closes too), the opening bell, a % move from yesterday,
  the ORB trigger and re-arm, dated alerts, and Alert my plan (stop, target and flat-by in one click).
- **News before the trade** (ADR 0128; paper only): each headline's keyword tags (no sentiment, the rules on a
  Learn page), New since you last looked (kept in `app.db`), its day's move from yesterday's close with a MOVING
  mark, and a stock's next earnings date, entered by hand, with a warning in the Trade plan and the pre-trade check
  when a planned trade holds it ("unknown" with no date).
- **Odds** (ADR 0130; paper only): one calibrated probability that a Trade plan's target comes before its stop,
  stacked from the forecast, a saved model's meta-label, the regime, the setup, the session clock and the residual
  s-score, walked forward
  with purging and an embargo, calibrated (isotonic or Platt) on earlier windows only, and judged by its Brier score
  against the base rate (a source that adds nothing gets weight zero, and a model that does not beat the base rate
  says so); conformal ranges for the move over the holding time, split and normalised by volatility, with their
  measured coverage beside the stated one.
- **Why, and what would change it** (ADR 0132; read only): the Odds tab's card takes the probability apart (each
  source's term, the sum, the calibration step, the break-even) and says where each input, the last close and the
  last bar's range would flip the decision (exact through the map for one input, a stated search on a recomputed
  last bar for the close and the range, "none in the range" with no number); the Size & check tab's card shows each
  limit's arithmetic, the stop at which another limit binds, the stop for the minimum reward to risk and every rule
  of the check with its value against its threshold. A what-if of the model, not a recommendation.
- **Decision journal** (ADR 0133; paper only): record a Trade plan decision, entered or skipped, with your own
  probability that the target comes before the stop; the size, the check, the regime, the session and the Odds
  tab's probability are frozen with it, and the outcome is joined once by the setup history's own rule. Your
  reliability diagram and Brier score beside the model's and a constant on the same decisions, a Wilson interval a
  bin and "Not enough yet" under the minimums, and the decisions that broke your rules against the rest.
  Tags for setups, mistakes and emotions (ADR 0151), and the **lessons** (ADR 0153): each tag's hit rate with its
  Wilson interval, mean and total R against the decisions without it, called worse or better only when it survives
  the false discovery rate test across every tag ("too few" under the minimum); the mean R by weekday and hour and
  a month of each day's R in the exchange's clock, a tag or a day filtering the decisions; the paper trades' returns
  by strategy with their own family test. No advice and no score. A **day note** (ADR 0175): a few lines of your
  own on any day, opened from the month or Day note, marked on the calendar and downloaded as its own CSV.
- **Day-trade desk** (ADR 0135; paper only, read only): a sidebar tab that walks one trade on the main chart
  through eleven steps (scan, news and earnings date, trigger, exits, setup history and session clock, odds, size,
  check, why card, alerts, journal). Each step shows a state (done, waiting, missing, blocked or stale) with its
  reason in words and opens to the tab's own part; a stale step is never shown as done and feeds no later step.
  "Draw the plan" draws the Trade plan from the scan's row by the exit rules. The odds reach the check as a warning
  only; on the desk a decision needs a History Run on the drawing and "entered" is off on a BLOCK (both in
  Settings › Day trading › Desk). No hand-off to any account.
- **Claude skills** (ADR 0136; paper only): eighteen slash commands for Claude Code (`/chartlab-plan`,
  `/chartlab-check`, `/chartlab-orb`, `/chartlab-journal` and more) that ask the running app for its own numbers
  and print them as the screen writes them, computing none. A skill that writes (an alert, a journal entry) shows
  the request and sends it only after a yes. They send the saved Settings as the screen does, so a skill and its
  tab answer the same question. `scripts/install-skills` copies them to `~/.claude/skills`.
- **Claude Desktop over MCP** (XY7, ADR 0179; read only): fourteen tools (watchlists, quotes, bars, an
  indicator's values, saved backtest runs, the journal, alerts and watchers, the screener's fields, the calendar,
  news, paper accounts, the guide and learn pages), defined once in `app/tools/catalog.py` and served by a stdio
  MCP server on the official `mcp` package. Each answer is the API's at full precision with `display` beside each
  number as the screen writes it; a `limit` per tool; no tool writes (`app.db` checked unchanged after each) and
  none reaches past 127.0.0.1:8000. `scripts/install-mcp` adds the entry to Claude Desktop's config, backed up.
- **Claude chat** (XY8 and XY9, ADR 0180; read only): a chat beside every view (the top bar's speech bubble or
  `Ctrl+/`; on the chart a side panel tab, elsewhere a drawer). Answers stream with Stop; questions about the
  interface are answered from the user guide with links to its sections, and questions about your data through the
  same fourteen read-only tools as the MCP server, shown as folded rows. **This screen** sends the view, symbol,
  interval, indicators and selected drawing. Each answer's cost is shown and counted in the month's budget; the
  newest 200 conversations are kept in `app.db` (rename, delete with Undo). No tool writes or trades.
- **Claude proposes, you apply** (XY10, ADR 0183): the chat can propose a level or a line, an indicator, a price,
  indicator or % move alert, screener rows, a rules strategy or a page, each as a card that says what changes, why,
  and the numbers it rests on with the tool each came from ("not from a tool" otherwise). Each card is checked by the
  same models the screen uses (a refused one shows its reason). **Apply** goes through the existing screens as one
  undo step with Undo in its message; Claude's drawings are dashed, tagged "Claude" and removable at once.
- **Watchers and paper agents from the chat** (XY11, ADR 0185): "find me a condition for…" starts the research
  agent's run in the background (its card shows the progress and Stop, and its survivors arrive there as watcher
  proposals, applied through Agents › Research agent's Approve, with Undo); a watcher Claude wrote is marked untested; a
  paper agent's variant (its models and equal or fixed weights) shows its walk-forward and holdout beside the agent
  (a table and one chart, the Deflated Sharpe among the variants proposed), and Apply creates it as a new paper agent
  beside it, on paper; a live account is never changed. One run an answer, ten a day; every run and variant counted.
- **A Tel Aviv security from Yahoo** (XY11b, ADR 0187): **Find a Tel Aviv security…** in the symbol search asks
  Yahoo's search for a Tel Aviv share or ETF by its English name or ticker, shows the picked one's daily bars, unit
  (agorot shown in shekels), decimals, days with no price and bars dropped, and adds it to the universe's Added
  group (kept in `app.db`) and a watchlist, with Undo. It works wherever a symbol is typed and is backfilled, but
  joins no whole-universe run, so no existing result moves; Remove is refused while anything uses it.
- **The real portfolio's ledger** (XY12, ADR 0190): the **Portfolio** page (a rail page, marked **Real**) keeps your
  accounts (brokerage, study and provident funds, pension, cash) and their transactions, typed in a form or imported
  from your broker's CSV through a column mapping you save (Hebrew, Windows-1255, Israeli numbers and dates), with a
  preview of every row and an Undo of the whole import. The holdings show their units and their first-in-first-out
  cost (the Planner's rule) in the transaction's currency and in shekels at each lot's buy day's Bank of Israel rate;
  a sell of more than held is refused, and splits are proposed from Yahoo's list for you to confirm. No broker, no
  key, no order; Claude reads it only with the switch in Settings › Keys & privacy on (XY16).
- **A ledger that can be put right** (UI2, ADR 0256): a pencil beside each transaction opens it in the form, any field of
  it, and saves it in its place with an Undo; its words go with it, and a row of an import stays in its import, marked
  **Edited**. The list has a row for each year and filters by symbol and kind. A file's row that the ledger has already
  is marked **Already in the ledger** and left out unless you say otherwise. A row of sections stays at the top of the
  five long tabs, Today has one line for an import, and the screener has four screens to start from.
- **The real portfolio's face** (QW4, ADR 0253): the value, the last session's change (the trades of that day from their
  own price, the dollar's part in the tooltip), the gain since the start and the gain on what is held stand above every
  tab, for the account you pick; Holdings has each symbol's price, day, value, weight and gain, a total, headers that
  sort and a **Columns** menu, both kept; **Ledger health** is one line that opens; each tab has its own address
  (`#/portfolio/risk`).
- **The portfolio within reach** (DP1, ADR 0335): Today and Portfolio stand after the views on every page (on the chart, in
  the rail; `Alt+Shift+0` is Today); the four numbers are one line on the tabs that are about something else, and what is said
  of them (an old price, a holding with none) stands once above the tabs; nine tables, Holdings to Each sale, have
  **Download CSV** and **Copy for Excel** with the full numbers; Today folds the older transactions you typed.
- **Hide amounts, and the portfolio seen** (QW5, ADR 0254): a button in the top bar, `Alt+Shift+M`, writes every amount
  and quantity of yours as `••••` on every page, until you press it again; percents, weights and market prices stay, and
  an exported file keeps the full numbers. Holdings has a **Map** beside its table (a square a holding, by value, coloured
  by the day or the gain, the cash and the funds in it), Allocation draws each weight as a bar with its target, and Today
  opens with the last session's change and what moved it most.
- **A symbol at a glance** (QW6, ADR 0257): rest the mouse on a symbol's row in any list, or press `Alt+Q` on the focused
  one, for a card with its price, its last three months, its next event and your note. The pages' top bar has up to four
  symbols of your choice with the day's change (SPX, BTC and USDILS at first); a click charts one. On the chart a comma
  opens a field for the interval: `15`, `4h`, `D`, then Enter. The card's opening by the mouse and the strip can be turned
  off in Settings › General.
- **On the phone** (Phase PH, ADR 0320): a phone you pair once, with a code from Settings › Phone, opens ChartLab from anywhere over a private network of your
  own devices (Tailscale), to look and not to change: a port of its own, a closed list of what may be read, Disconnect at once. Off until
  `.\scripts\phone-setup.ps1` runs. Installed from Chrome it is an app with an icon (PH2, ADR 0321): a bar under the thumb, Today and the portfolio made for a
  finger, each holding in two lines, and the amounts hidden every time it is opened. Its chart is its own (PH3, ADR 0322): six indicators by a tap, a long press
  to read a bar, the whole screen when held sideways; beside it what rang, the calendar and the sectors as a list. With the computer off it still opens (PH4, ADR 0323):
  the portfolio's history, the transactions and the charts of what you hold, as last read, always under the time they are of, for seven days, with a switch.
- **What works in the background** (DH8, ADR 0298): a Status page with each service's state, when it last worked and what to do when it does not; the dot in the top bar opens it and
  counts the faults.
- **A month of the portfolio on paper** (DH8): its value, what made it, the holdings and the transactions, the net worth and the goals, printed or saved as a PDF on up to three pages.
- **A chart on a second screen** (DH7, ADR 0297): a window whose chart follows the main one's symbol, in its own interval and indicators, and its interval and crosshair too when asked. A
  symbol clicked in a page on the second screen opens on the main chart.
- **Windows that keep up with each other** (DH9, ADR 0299): a setting or a transaction changed in one is in the others at once.
- **Today as a home page** (DH6, ADR 0296): the portfolio's value with a small chart, the next 14 days of what you hold and of the market, and each goal's odds, above what
  is new since the last look. You pick which cards it shows and in what order.
- **The portfolio over time** (DH5, ADR 0295): each holding's share of every day, by holding, asset type, sector, currency or account; and the dividends and the
  interest by month or year, with the tax withheld, the average month of the last 12, and what was announced and not paid yet.
- **The whole net worth** (DH4, ADR 0294): beside the accounts and the Planner's apartment, what else you own (a car, gold, money you lent) and owe. A loan's
  balance is computed month by month, and a balance typed from the bank corrects it, the mortgage's too. A chart shows what the net worth is made of by day, and a
  table what changed since the year began.
- **A calendar of both exchanges** (DH3, ADR 0293): Tel Aviv's holidays and half days beside New York's, and the dates of the Fed's decisions,
  the CPI, the jobs report, GDP and PCE inflation, from their published schedules. A month past what is known says so.
- **A holding's prices from a CSV** (DH3, ADR 0293), a fund's history say: what is new, what changes and what is skipped, before anything is saved, and
  Undo after.
- **The portfolio's deepest falls** (DH0, ADR 0290): how far it is from its peak, and its five deepest falls beside the
  benchmark on the same days, of the time-weighted growth.
- **The real portfolio's value and returns** (XY13, ADR 0191): the Portfolio page's **Performance** tab shows the
  value each day of an account or of every real one, in shekels or dollars, against the money put in or as growth
  against a benchmark (S&P 500 Total Return by default); the time-weighted and money-weighted returns since the
  start, this year and the last year; and in shekels what the prices and the dollar's move made. A study or
  provident fund (or a theoretical Model portfolio) can have a **basket** of securities with weights, fees and a
  hedged share that moves its value every day between the balances its reports give; a holding with no bars takes
  the prices you type.
- **The real portfolio's allocation, plan, risk and tax** (XY14 and XY15, ADR 0194): the **Allocation** tab shows
  the portfolio by holding, asset type, sector, currency or account against the targets you set, and a
  **rebalancing plan** in whole units (new money only, or with sales) with each account's fees and each sale's
  capital-gains tax from its first-in-first-out lots; exempt accounts sell first. It is a list to read: nothing is
  sent. The **Risk** tab gives the one-day VaR and ES (normal and historical), each holding's part and five warnings
  with their numbers; **Income & tax** the dividends received and announced and an estimated capital-gains tax by
  year with the losses set off, and a loss carried from before the ledger. Fees, exemption and thresholds are in
  the account's Fees & tax dialog and Settings › Portfolio.
- **The tax by where a loss came from** (RM0, ADR 0216): by the law, a loss from abroad goes first against gains and
  dividends from abroad, what an Israeli fund paid out takes no loss, and only what is left is carried. **Securities
  and their issuers** in Income & tax holds each security's kind and its issuer's country (an Israeli company that
  trades in New York is Israeli), suggested by the app and **Not checked** until you confirm it; the Planner counts a
  confirmed security the same way. The tax withheld abroad on a year's dividends is credited whole against Israel's tax on
  what the losses left of them, and **Foreign tax left** shows what is above it, for five more years; a stricter rule in
  Settings › Tax credits only its part (ADR 0250).
- **What a sale would leave** (RM1, ADR 0218): **Simulate sale** in Holdings, or the chart's right-click menu, shows the
  lots, the fee, the tax the sale adds to the year after your other sales and losses, and what stays, today beside
  January; or the units that leave the money you need, from each holding. Holdings shows each one's tax if sold, and Net
  worth what is left if all were sold today, the apartment's tax and costs too. The surtax counts once you type
  your income (Settings › Tax), one for each year, so a year that is over keeps its surtax. Nothing is sold: an estimate to read.
- **The year-end list** (RM2, ADR 0222): in Income & tax, the holdings at a loss that would lower this year's tax if sold
  by 31 December: what each saves alone and the checked ones together, the fee, the loss used and carried on, the days
  left, and why the others save nothing. A loss whose symbol was bought again within 7 days, in any account, is counted,
  counted and marked **Loss at risk**, or not counted (Settings › Tax). Today says it in one line in December. A list,
  never "sell".
- **The tax year** (TX1, TX2, ADR 0310): at the top of Income & tax, one year on a page: what was realized, what each bank
  should have withheld and what is left for the user, what could still lower the tax, and what 31 December ends: the losses
  not used (they go on only if a yearly return is filed), a gain that would add no tax and the room until the surtax. The last
  day to sell is given for New York, Tel Aviv, London and crypto by their own holidays; whether the bank counts the trade or
  the settlement is set in Settings › Tax, and moves dates, never an amount. **Now, or wait** (TX3, ADR 0311) sets a sale of
  each holding today beside the same one in January (or past 1 July, or once its loss is no longer near a buy): what waiting
  is worth, the price that would leave the same, and how often its past moved that far. A learn page works one year out by
  hand (TX4, ADR 0312).
- **Papers for the tax return** (RM3, ADR 0225): for an account whose broker withholds no Israeli tax, each half-year's
  report with its estimated advance and the losses it counts (by the guidance, lenient or strict, Settings › Tax), and
  every lot sold by Form 1325's columns, and the year's income from abroad by Form 1324's lines (dividends, interest on
  cash and the sales, RM11, ADR 0247), to download as CSV or print. Mark a half-year as reported, with what you paid,
  to see what is left of the year's tax. 31 January and 31 July are in the Calendar, and Today says when a report is
  near. An estimate to copy from: nothing is filed, sent or paid.
- **The portfolio's guard** (RM4, ADR 0228): once a day, after New York's close, a rule of yours that was crossed writes
  one message to the notification centre and to Today, and none again until its number was back inside a band: one
  holding too large, the US assets above $60,000 (the US estate tax's threshold for a nonresident) and the ledger's health
  at first; the currency, the sector, the share of the VaR, the five largest and the drift from your targets by a switch
  each (Settings › Portfolio). Telegram is off, and says only that a rule was crossed. **Ledger health** lists what makes
  the numbers wrong (no price, an old one, a split not entered, cash below 0, an old balance), each with its fix, and
  **Idle cash** what waits and what a year of it would earn at the Bank of Israel's rate.
- **The real portfolio across the app** (XY16, ADR 0197): your real trades as marks on the chart and a dotted
  average-cost line per account that holds the symbol (Settings › Chart, a box per account); a read-only
  **Holdings: <account>** watchlist per account, with **Copy to a new list…**; **Start from my portfolio** in the
  Planner's Market and Withdraw tabs (the accounts you pick give the mix, today's value and the cost share); a **Net
  worth** tab with the Planner's apartment less its mortgage; and **Let Claude read my real portfolio** in Settings ›
  Keys & privacy (off at first): only then do the chat and the MCP server get eight read tools of the portfolio,
  which change nothing.
- **Phase XY, reviewed** (XY17, ADR 0198): one review per track and of the seams, every finding fixed with a test
  (MFI on a negative price, Ichimoku's warm-up, a late deposit no longer counted twice, CSV decimal commas, a
  holding's currency exposure, Compare below the screen's rounding); learn pages for the real portfolio's returns and
  for its risk and tax with tested worked examples; and `scripts/xy_real_run.py`, the phase on your real data, read
  only (every catalogue tool, the seven indicators against TA-Lib, the newest saved run and your ledger).
  XY18 (ADR 0202) then fixed two of its known limits: a weekly run's drawdown before 1990 counts trading days, and
  a Stop while a research run is proposed keeps its card.
- **Day trading, reviewed** (ADR 0140): the Phase DT review register (`docs/DT_REVIEW.md`), a learn index page
  ("Day trading: the path, page by page") and the guide's "Day trading: where to start"; its open items closed
  (ADR 0144): "beats the constant" only by a Diebold-Mariano test at Settings' confidence, each odds source beside
  the constant on its own bars, and a gap through the stop holding no MFE on its bar; a combined review of both
  rounds (ADR 0146): the realized month counted per bar, and a paper trade closed today no duplicate.
- VaR and ES by four methods with their backtests (Kupiec, Christoffersen, Acerbi-Szekely); market-regime tests
  (variance ratio, Hurst by DFA, multifractal spectrum).
- Each of these tabs opens on a verdict card: the answer in words, one key number with its interval or test, and
  "not tested" or "no evidence" where that is what the statistics hold; the full tables fold under it.

**Backtesting (Phase 4)**
- Four trader profiles (Day, Swing, Position, Long-term); strategies as rules, calendar rules, Python files checked
  for lookahead on every run, or described in words to Claude.
- An engine with next-open fills, stops, targets and trailing stops inside the bar, a full cost model (commission,
  slippage, borrow, and on intraday bars the bid-ask spread measured by time of day) and position sizing (fixed risk, volatility target, VaR cap); a strategy-tester results panel that opens on
  the key numbers against buy-and-hold, an equity on a log axis when the rule says so (Auto / Linear / Log), a thin
  drawdown strip, and a calendar of the months and, for runs up to two years, of the days; a Risk over time tab with
  the five deepest drawdown periods (start, trough, recovery, depth, trading and calendar days) of the strategy and
  of buy-and-hold, and the rolling Sharpe, volatility and beta over 63, 126 or 252 sessions.
- Every finished backtest saved as it was (the newest 50, and the ones kept under a name), reopened without running
  again, two of them compared (both equities as a cumulative return on one axis, the metrics with B − A and every
  setting that differs), and a run's report on one or two A4 pages to print or save as PDF.
- Honest evaluation: sweeps with PBO (CSCV), walk-forward, bootstrap luck checks and a Deflated Sharpe over every
  configuration ever tried on the same rules and symbol; Claude's ideas tested on a held-out 30 %.
- Research in depth (by year, cost sweep, every number moved, by regime, against shuffled copies), watchlist runs
  with a one-capital portfolio and a screener, practice by hand in replay, and a leaderboard of final models per
  profile.
- **A fair yardstick for a model** (BT1, ADR 0259): idle cash earns a rate you set (2% a year at first) and the Sharpe reads
  the return above it; before a leaderboard run you say what its models are for, to beat the index or to cut risk, and
  every row is judged by that as one account of its symbols, beside holding them, with the result after tax for
  information. A ready list has 20 diversified ETFs, and `scripts/bt_real_run.py` runs all four profiles and the portfolio on
  your own bars without touching the board.
- **One account of many assets** (BT2, ADR 0261): a fifth board, **Portfolio**, holds each asset by how many of its trend times
  returned more than cash, more of the calmer ones, and the rest in cash. Three ways stand side by side: fixed times once a
  month, a search that chooses how many times, which and how often again in every window, and every choice at once.
- **A robustness check of a model** (BT3, ADR 0262): on any leaderboard row, six tests of the same trades with doubled costs, a
  bar late, moved numbers, later starts, without the best part and against shuffled prices. It never reads the holdout, it is
  kept with the row and its saved models, and a paper account on a model without it, or with a failed test, starts after you
  tick that you have seen it.
- **A bot's life, from an idea to its end** (BT4, ADRs 0264 to 0266): any row of the Portfolio board can trade on paper, with
  what the next open buys and sells; a new account is paused when its record falls below what its past expected, from 60
  sessions on; **Agents › Home** shows every rule by its stage with what it still lacks, and under it a log of the rules
  that fell, at which stage, why and in how many runs; ending an account or dismissing a rule asks why, in your words; and
  a proposal of the research agent can be tested as a strategy on the leaderboard. An asset that stops trading is sold at
  its last price, and its account goes on.
- **Agents opens on what waits for you** (BT5, ADR 0269): accounts that were stopped, rules ready for a paper account,
  the research agent's proposals and what each account buys and sells at its next open; under them every paper account in a
  row (its worth, its profit beside holding, a small curve, its band, the sessions left until it can be judged). The
  research agent moved there from Sectors, a recommendation shows how far its model is proven beside its expected
  value, and a table with nothing in it is one line that says what is missing.
- Backtests by sector: a watchlist run split by sector (what each sector added to the one portfolio, and its
  stocks alone on the full capital against buy-and-hold of its ETF), and the leaderboard read on one sector's
  symbols or filled with a sector's stocks.
- Entry orders beyond the market order: limit, stop, stop-limit and limit-on-open/close with a time in force,
  filled only when a bar trades through the price, plus a break-even stop and a scale-out at two targets; the
  leaderboard's families walk the order type like any other number.
- The Agents view (paper only): for each trader profile up to five order tickets from its saved model (the order
  in one sentence, its exits, size, money at risk, forecast and expected value after costs, the context and the
  model's evidence, or "no edge: hold the index"), "as of" any past day; and paper agents on saved models, run
  to the last closed bar with their equity against buy-and-hold, positions, orders waiting and journal.
- Live paper accounts, one for each trader profile, in shekels (ILS 100,000 by default): the profile's model
  trades on its own on the real clock, on closed bars only; the equity, the profit since the start and today in two
  parts (the trading and the dollar's move), the curve against buy-and-hold, positions marked live during a session,
  closed trades and the journal; Pause, Resume, Retire and Reset; Update now; a note (toast and browser
  notification) for each order, fill and change of a board, and one summary after a long absence. When an indicator or
  the engine is computed anew, the account goes on: its card says **Formula changed**, and its journal the old and the
  new version (AG11, ADR 0332). A scheduled task
  keeps a hidden backend running in market hours (`install-agents.ps1`).
- Reconciliation of each live account (and forward agent) against the final data, once a day 16 minutes after the
  close or with Reconcile now: every decision the same or different, each difference with one reason (a
  provisional bar revised, a late decision, a halt, a corporate action, a missing bar, or one it follows) or marked
  unexplained; each fill against the SIP quote and the official auction as implementation shortfall in bps; each
  limit order checked against the tape (traded through, touched, not reached); the slippage measured against the
  profile's and, from 20 fills, a proposed setting that changes nothing by itself. The journal is never rewritten.
- Portfolios and a risk manager: several saved models on one account (the Portfolio card, several, each named; a
  paper agent too) at equal, fixed or risk parity weights; limits on the exposure, a symbol's share and the number
  of positions (an entry over one is trimmed or blocked, journaled and counted), a daily loss stop for the rest of
  the session, and a drawdown kill switch that leaves the account flat and stopped for good (Reset starts again);
  each profile's default limits, a portfolio's the strictest of its models'; a Risk card in the account; and on
  each board the capital split over its tickets, equally or by risk parity, under the profile's limits.
- Honest evaluation of each live account and forward paper agent: its daily record against the band its models'
  out-of-sample and holdout records expect (a month-block bootstrap, 5–95 % shaded on the curve, and a simultaneous
  lower band 95 % of their paths never cross), a note when it falls below and when it comes back; the forward
  Deflated Sharpe, alone and against buy-and-hold, the months its models' Sharpe needs, a rolling 63-session Sharpe,
  closed trades, the forecast's calibration (reliability and Brier) since the start and before it, your practice
  sessions on its symbols, and another record over the sessions both have; each figure "not enough yet" until it
  has what it needs. A ticket's forward record and a calibration line under each board.
- A meta-label filter under each board, shown only: a second model (a Bayesian logistic regression, or a logistic
  GAM once there are enough trades, by a fixed rule) learns from the model's own walked trades which of them earn
  after costs, refitted at each window on the trades closed before it (purged, with an embargo); the record with
  and without it, its verdict against 1,000 random filters, each refit's choice, the features' curves and P(earn)'s
  calibration; on each ticket, take or pass and P(earn). "Not enough yet" until 50 trades of each outcome.
- Claude as a research assistant (optional, with an Anthropic key): **Explain** on a ticket puts its numbers in
  words, from the card's facts only (no symbol, date or holdout); **Reviews** reads a profile's paper records since
  the last review, with symbols and records as letters, and proposes one to three hypotheses, each saved as an Idea
  and walked forward on the profile's leaderboard, counted as its trials. Every number Claude writes is a fact the
  app fills in, and a guard stops any call that would carry a key, a `.env` path or the holdout. Claude changes no
  account, model or ticket.
- Realized volatility from the 5m bars (US stocks and ETFs, daily bars): each day's variance from its 78 bars and
  the night before, and a HAR-RV forecast, offered next to the OHLC estimators in the Volatility, Risk and Trade
  plan tabs and in a strategy's volatility-target size. Nothing changes until it is chosen, and where it cannot
  be computed the tool says why instead of showing another estimator's number.

**Paper agent (Phase 5)**
- The Agents view: each profile's recommendations as order tickets, live paper accounts in shekels (one per profile,
  or a portfolio of models) with limits and a kill switch, paper agents replaying the past or running forward, an
  honest evaluation against the models' band (counted only after the models' data), the journal reconciled against
  the final data, a meta-label filter shown beside each ticket, and Claude explaining a ticket and reviewing a
  profile's records. Learn pages explain paper trading, a recommendation's numbers, backtest vs live, the limits and
  meta-labeling; the guide's "Running the live accounts" says how to keep them running on Windows.
- An agent: saved strategies on their symbols (several profiles in one account), a capital and costs, a replay
  window or forward to the last closed bar. Its first run freezes it by a hash; an append-only journal records every
  order and fill with when its bar closed, its data source and whether it is in the strategy's sample. Its account
  equals a backtest on one symbol and a watchlist portfolio on several, and an agent to any moment wrote what the
  agent to the end wrote to it. Paper only: nothing is ever sent to a broker (`/api/agents`).

**Planner (Phases H, J, K)**
- A market account with Israeli taxes and fees (XIRR, nominal and real), an apartment with up to three mortgage
  tracks, their comparison over history and over a thousand simulated worlds, withdrawals, and what the answer
  depends on; every engine with its own learn page.
- A rate and inflation scenario (steps, or a period of history moved to the plan's start) that every reader of the
  CPI and the Bank of Israel rate takes, in every tab, and Compare with and without it.
- Tax as the law takes it, by choice: each year's sales taxed on its last month end, a loss set against the year's
  dividends and carried on (the rules of Settings › Tax), the cost indexed "By the law" (the CPI, or USD/ILS for a
  dollar asset), the tax withheld abroad credited, a yearly rebalance, and a Tax by year table; Compare and Withdraw take the plan as it is.
- The same deposits in a study fund and an investment provident fund beside the market account, at the same
  prices: 2026's ceilings moved by the CPI on every 1 January (the study fund's frozen in 2025-2027), the funds'
  fees, taxes and ceilings editable, every number with its source.
- Retirement in two phases: the deposits and then the withdrawals on every start of history and every simulated
  world, from each one's own lots, each vehicle alone (a study fund's lock, 3 years from the retirement age; a
  provident fund as a lump sum or an annuity untaxed from 60); the months past the data drawn and marked as
  assumptions, on screen and in the files. Runs of seconds show their share done, the time left and Cancel.
- What counts as better (TY0): one objective for Compare and Withdraw (the end value, the net worth averaged over
  time, a drawdown penalty, the recent growth, a goal, and in Withdraw the withdrawals, their present value, the
  certainty-equivalent income and the worst year), scored on the real net worth; the cards, breakevens, the
  history's and the simulation's odds, a Measure and Withdraw's histogram follow it; saved with a scenario, its
  default in Settings › Planner.
- A target balance in Withdraw (TY1): what is above a target (the first day's value by default, real) is taken once a
  year in twelve instalments or every month, between a least and a most; a negative least puts money in from
  outside up to a cap, bought as a new holding sold last; the plan fails above the cap or below a floor. The results
  show the injections (in all, real, at the objective's discount rate, the net cash flow) in cards, a chart panel and
  the years; Run history and Simulate give the targets that last.
- Rules that move with the market in Withdraw (TY2): guardrails (Guyton-Klinger: cut or raise when the rate leaves
  its rails, skip the indexing after a losing year), VPW (the amount that empties the account to a bequest over the
  years left) and a percent whose real amount moves at most ±5 % a year.
- Needs and income in Withdraw (TY3): one Born on for the tab, a net indexed pension from an age, a personal
  inflation, dated needs and money in (once or every N years); the horizon an income lasts and the capital it needs
  at the share asked.
- Deposits that follow the path in the Market tab (TY4): value averaging (each recurring deposit fills the gap to
  the typed deposits grown at a real 5 %, from 0 up to 3 times the typed amount, optionally selling above the path
  with the tax by year), buy the dip (the savings wait in cash at the Bank of Israel's rate less 0.5 %, taxed 15 %,
  until the mix is 10 % below its peak) and a glide path from the mix's weights to the sale day's, in a straight line
  or yearly steps; a table beside plain deposits on the same dates; Withdraw's plan and both phases follow the rule.
- More ways to draw the simulated worlds in Compare, Withdraw and both phases (TY6): stationary blocks, single
  months, history rescaled to a typed mean and σ, K2's family on each asset (its own measured mean and σ, a Gaussian
  copula of their correlation) or as one typed market, and two regimes (a bull and a bear market); a crisis of ten
  (US 1973-74 to 2022, Israel 1983-85 to 2008) or a window of your own played first by every series of the plan,
  with a table of the same worlds with and without it.
- Up to four options in Compare (TY7): Add an option gives options C and D in the Apartment, Market and Withdraw
  tabs; every option is topped up to the largest spending of all of them on each day, a pair to study takes the
  cards, the breakevens and the sensitivity, and every option is ranked after a run (its end value and score),
  over history and over the worlds (P(best), P(X > Y), the median); the win map names the best option of each cell
  and the histogram draws a panel per option.
- Compare's charts (TY8, TY9): after Run history or Simulate, each option's real net worth by month as P10 to P90
  bands around its median with the chance that A is ahead of B (or each option is best) on each month, and a scatter
  of A's result against B's, one point per window or world, coloured by the market's return, inflation or start
  year, where a click draws that window's or world's paths; after a run, a waterfall from the money put in to the
  end value, detailed or grouped, real or nominal, summing exactly, and on request a breakeven map of the apartment's
  appreciation against the market's return with the line where the two end equal and the plan's own point.
- Compare at constant rates (CR1, CR2): an apartment against the market with every rate constant, starting from the
  plan's own averages. A slider for each return, loan term, tax and account fee; the parts in shekels that add up to the
  difference; the difference against any one input with every point the two are equal at; six special cases (no loan, no
  taxes, no inflation and others); a refinancing on the way and the surtax in the year of the sale. The Apartment tab
  draws the loan to value.
- What reaches a goal (CR3): after a Market run, a net amount to reach gives the recurring deposits, the one-off sum
  and the constant return that end at it, and the first day a sale would have given it. Compare's breakevens add the
  apartment's price and the equity; a withdrawal plan shows the lowest constant return it needs to last.
- Withdrawals by the law (CR4): the law's caps on every lot (an index rise above the gain only cancels it, a fall of the
  index is not a gain), and the average day a capital was bought, from which its cost is linked.
- A withdrawal plan against reality (TY10): Withdraw's Track this plan saves a simulated plan with its fan; the
  Planner's Track tab takes the actual balance month by month, typed or read from the portfolio, and shows it on the
  saved fan with its percentile, the share of the plan's worlds lasting from today against at the save, the months
  left and what the rule says now (Guardrails' rate against its rails, the next decision).
- Model risk (TY11): Withdraw's Model risk runs one plan on every start of history and the six ways of drawing
  worlds side by side (methods ticked under Model risk runs): each one's P(success), the objective's P10/P50/P90 and
  the median left, the spread between them, and a sentence when P(success) moves more than 10 points.
- Every Planner tab says what it answers before a run; a date the data cannot reach is marked under its field
  with a button that moves it to the first date that works; the results lead with the net value on the sale day,
  three numbers beside it and three groups.
- Employee equity (Phase ES): the employer's ESPP and RSU stocks, marked in the watchlist, the symbol card and the
  chart's legend; the salary with the year's income tax, National Insurance and health and the marginal rate, from
  an income-tax engine by year (2022–2026, checked against the official tables).
- Employee equity on the chart (ES3a): the `espp_price` indicator (the rolling lookback price with the
  discount, and the RSU's 30-day line), and the Equity compare panel: a purchase day picked on the chart, a regular
  buyer, an ESPP buyer and an RSU holder side by side, gross and net under section 102, with the
  break-evens, the Buy, Vest and Capital track lines on the chart and a gain pane below it. Its Sweep tab (ES3c)
  steps the purchase day, the holding or the sale day, the marginal rate or the vesting (one or two at once) in
  the background, and shows the cases under the chart: their statistics, a histogram, a line or a heatmap, and
  any case on the chart.
- The ESPP over history (ES3), in the Planner's Equity tab: back-to-back offerings from the salary, the lookback
  price, the $25,000 limit and the leftover, each lot sold by a rule (at the 24 months, at once, after N years or
  kept) and taxed a year over all of them under section 102, with a trustee or without, each lot's cost linked
  to the dollar or to the CPI, the rules read in official documents (ES7), the four rules side by
  side, the lots, the years' cash flow and the value against the same money in an index.
- The RSU over history and both plans together (ES4), on the Equity tab's ESPP, RSU and Together tabs: the same
  grant every year, vesting after a cliff every month, quarter or year, the grant's 30-day value as the work
  income after the 24 months, and both plans' lots taxed a year together, beside each plan's tax alone.
- Both equity plans over many worlds (ES5), on the Equity tab's Worlds tab: every start of history or simulated
  worlds of the stock, the index, the dollar and the CPI (block bootstrap or a model), keeping every lot against
  selling each into the index, with P10 to P90 bands of the wealth and of the concentration in the employer's
  stock, real or nominal; and the lots' money added to the Market plan as deposits, on to Withdraw.
- Learn pages for the employee's equity (ES6): ESPP, RSU, Section 102 and Income tax, each with its formulas and a
  worked example, linked from the Equity tab's cards (the tax rules not yet verified against the law).
- Synthetic `SYN:` symbols: scenarios, the CBS dwelling index, parametric draws (Student-t, jumps, GARCH) and
  resampled copies of real symbols (permuted, or bootstrapped by day, week or month in iid, fixed or stationary
  blocks, optionally rescaled to a chosen mean and σ, TY5), twins whose parametric fields are fitted to a symbol's
  range (TY5), and pairs of two real symbols (a ratio or a spread, LP7).

**Data**
- 135 symbols: US indices and benchmarks, four broad ETFs, the 11 sector ETFs with five leading stocks each, 25
  industry, factor and cross-asset ETFs, the TA-35 index and twelve of its shares (in shekels), ten Tel Aviv funds,
  three futures, three currencies and three coins; each with a one-line description (what it is, its industry and
  sector) in the legend, the search and the watchlist, and a "Sectors" watchlist.
- Ten Tel Aviv ETFs and bond funds (AB4, ADR 0178), in shekels, in a "Tel Aviv funds" group and watchlist: TA-125,
  TA-35, the S&P 500 in shekels and hedged, Tel-Bond 60 and Tel-Gov. A day with no price is a day with no bar, never
  a carried or made-up one; the Data quality tab counts a daily series' open days with no bar (NYSE's or Tel Aviv's
  calendar, its holidays and its 2026 switch to Monday to Friday).
- A background backfill queue: daily bars of every symbol by themselves, 1h and 5m bars back to 2016 for the US
  symbols on Start (1m for the symbols you mark, with the disk it takes shown first), resumable after a restart;
  the Data quality tab shows each symbol's depth, state and last error, and the corporate-actions check of every
  US symbol in one table. The watchlist never waits for a download.
- Order flow for the symbols you mark: each trade of the consolidated tape placed as a buy or a sell against the
  quote at its time (Lee-Ready, the tick test at the midpoint), summed per bar into buy volume, sell volume and
  their imbalance, as an indicator for intraday bars. A bar whose trades are not downloaded is empty, never a
  made-up value.
- Official auctions of every US stock and ETF back to 2016, downloaded by the backfill queue (an Auctions column in
  its table): a backtest can fill a session's open and close at the listing exchange's official prices with no
  spread (off by default; a session without its auction fills at the bar's price, counted in the run's note), and
  the Auction Volume indicator shows the opening and closing auctions' share of the day's volume.
- Trading halts and LULD pauses of the universe's US symbols, recorded from Alpaca's statuses while the app runs
  (15 minutes late on the free plan): "Halted" or "LULD pause" with the reason and the time in the watchlist and
  the chart's legend, "Resumed" for a few minutes after. Nothing fills during a recorded halt in a backtest or in
  practice: its orders, stops and targets fill at the first price after it, counted in the run's note.
- News of every US stock and ETF back to 2015 (Alpaca's Benzinga headlines, a News column in the backfill table,
  new ones every five minutes while the app runs), counted per bar from past bars only, with no sentiment: the News
  indicator (count, ratio to the symbol's usual, unusual bars) for the chart and the rule editor ("no entry on a
  news day"), dots with the count under the unusual bars (the legend's News marks switch, off by default), and a
  News tab with the headlines by bar (or the bar you click), each opening in the browser, and an event study of
  the excess return over SPY from five days before to ten after the unusual days, its verdict on a card.
- Alerts (Alt+A or the top bar's Alert button): a price crossing a level (crossing, up or down), or one of the
  chart's indicators crossing, above or below a value, the close or another indicator at each closed bar of the
  chart's interval; only once or every time. Checked by the backend while ChartLab runs (a US stock's live trades,
  else its newest minute bar), history never fires, and bars that closed while the app was closed are checked at
  the start. Each firing shows a toast, and a browser notification while the page is hidden; the Alerts tab lists
  the alerts (pause, resume, delete with undo) and the log of firings. Each active price alert is a dashed line on its
  symbol's chart (QW3, ADR 0251): drag it to move the level, right-click it to edit, pause or delete, and right-click
  the chart to create one at that price.
- Telegram (NT1, ADR 0162): alerts to your phone, also while ChartLab is closed (the background task runs from the
  Windows sign-in, around the clock): one plain-text message per check, an outbox in `app.db` (in order, retried
  until stale, never twice after a restart), quiet hours with a summary at their end, a daily cap, "back up after
  a gap" and daily "alive" messages, and each kind of alert's channels (app, sound, browser, Telegram) in Settings ›
  Notifications. `.\scripts\telegram-setup.ps1` sets the bot up; the token and chat id stay in `.env`.
- Watchers (NT2, ADR 0165): an alert on a whole rule (the screener's AND/OR/XOR groups of indicators and fields)
  over a symbol, a watchlist, the trading universe or, once a night after the daily bars are in, the research
  universe. Alerts › Watchers › Create watcher, four templates (moving averages lined up, golden cross, 52-week
  high on volume, Keltner squeeze release) or the screener's Watch this screen. Closed bars only, the history never
  fires, it fires on the edge (re-arm after N false bars, or every time, with a cooldown in bars), a bar missed
  while ChartLab was closed fires once marked late; the message ("condition met") names the rule's values on the
  bar and goes to Telegram through NT1's outbox. Settings › Notifications caps the watcher × symbol pairs (1,000).
  Beside AND, OR and XOR a group can ask for at least so many of its rows or for a weighted score, a row can hold
  until another number (RSI under 30 until over 35), and a watcher can wait until its rule held for so many bars (LK7).
- Expressions (NT3, ADR 0166): your own mathematics in one line, `sma(20) > sma(50) and rising(sma(20), 5)`, over
  prices, volume, any indicator with its parameters and time, with lag, change, pct, mean, std, zscore, highest,
  lowest, slope, rising, falling, crosses and more, and time and order (LK6, ADR 0215): `rsi(14) < 30 then
  cross_above(close, sma(20)) within 5`, `within`, `count`, `bars_since`, `if`, `percentile_rank`, `sign`, `clip`; gates with memory (LK7,
  ADR 0217): `at_least(2, a, b, c)`, `score(a, 2, b, 1) >= 2`, `schmitt(rsi(14), 30, 35)`, `held(c, 5)`; memory and
  events (LK11, ADR 0230): `latch(set, reset)`, `toggle`, `value_when(c, close)`, `highest_since`, `count_since`,
  `rose`, `within 3 to 10` and `while c`; read by ChartLab's own grammar (never run as code), checked as you type with
  the column of a mistake. A row of the screener or a watcher can be one true/false expression or compare one; a full
  editor completes names and keeps saved expressions (`$trend`); **Expression** and **Expression (on price)** draw one
  on the chart. A Python strategy of `strategies/` can be a watcher: it tells you when its long or
  short entry is met on a closed bar.
- Follow-ups (NT4, ADR 0167): "was the alert right?" Every firing of a watcher (and of a price or indicator alert
  given a plan) is followed as a paper shadow trade of one unit: in at the next bar's open (a price alert: the next
  trade), out at the first of its stop, target, horizon or exit condition by the backtester's fill rules, net of the
  commission and the spread. Check-ins go to Telegram at set delays (1 hour, 1 day, 1 week and the exit). Alerts ›
  Follow-ups shows the open and closed trades and each alert's record: the net return with a bootstrap interval, the
  hit rate with a Wilson interval, against buy-and-hold and random entries, "too few" under 20 trades; I took it
  records your own decision in the journal. Paper only: nothing reaches an account.
- Event studies (NT5, ADR 0168): Sectors › Events asks "what happened after X?", X a screener condition, an
  expression, weekdays, months or hours, or the days around earnings, a dividend, a holiday or a rate decision, on a
  symbol, a list, a watchlist or the S&P 500 point in time. Each horizon's net return after costs with its interval,
  the hit rate, the edge over the same symbols' other bars, random times, by year and by regime, with the false
  discovery rate over every test of the run and a count of the conditions tried; the average path; the occurrences
  (a click charts one); CSV; saved by name. Watch this turns it into a watcher whose record is set against the study.
- The watch board (NT6, ADR 0169; LK8, ADR 0219): every active watcher and symbol in one live table (Alt+Shift+8, or
  Alerts › Watchers › Open the board): its state, how many conditions hold, the condition that blocks the firing and
  how far it is (in its own units, in σ, its typical one-bar moves, and in ATR beside prices), the last
  price and its age, the feed (live, polled, delayed, nightly), the last and next check, Telegram's state. Sorted
  closest to firing: the fewest conditions still needed, then σ; filters, hideable columns, CSV; a row opens its
  conditions with their values, a gate's score and an expression's parts; a symbol opens
  the chart with the watcher's indicators; pause or mute one row (mute holds all its Telegram messages, the
  follow-up's check-ins and exit included, NT8). Closed bars only.
- Find a condition on the chart (WV1, ADR 0258): `Ctrl+F` and an expression, `rsi(14) < 30`, say how many times it became true
  over the symbol's whole history, and Enter takes the chart from one to the next; a watcher's firings too. A bar replay
  runs until it: Play pauses on the bar where it becomes true, or a button goes straight there, and nothing on the
  screen says whether it comes later.
- Two cursors, A and B, and an earlier period over the chart (WV2, ADR 0260): the cursors stand on two bars, dragged as an
  oscilloscope's, and the Data window has every value at A, at B and B − A; last year (or 2022, or A over B, or exact dates) is
  drawn over this one, session on session, and goes on dashed past the last bar.
- `Ctrl+K` reaches everything (WV3, ADR 0263): tabs, the Portfolio's sections, every setting, and what you saved (notes, watchers,
  screens, runs, layouts, watchlists, expressions). It works sums out too: `15% of 2400`, `aapl*100 in ₪`, with the price, the
  rate and their dates beside the result; Enter copies it.
- One action on several symbols (WV3, ADR 0263): `Ctrl`+click or a checkbox picks rows in the watchlist, the screener's result,
  the holdings and the movers, `Shift`+click a range; the bar under the list compares them on the chart, adds them to a
  watchlist, or creates an alert on each, all or none.
- The wall (WV4, ADR 0267): every symbol of a list as a small daily chart, side by side: a watchlist, the holdings (with your average
  cost on each), the screener's result, the movers or the rows you picked. 1M to 5Y, in three sizes, sorted by today's or the range's
  change, each filling its card or all in percent on one scale. Only the charts on the screen are read.
- The Logic analyzer (LK9, ADR 0221): a watcher's rule, or a true/false Expression indicator, as 0/1 lanes under the
  chart, like a logic analyzer's signals: a lane for the rule, each group, each row and an expression's parts, aligned
  to the bars, with their values on the bar under the pointer. The firings are marked: in the log, would have fired, or
  became true and did not fire, with the reason (re-arm, cooldown, held for). From the Watch board, Alerts › Watchers
  or the indicator's row; it follows the chart's symbol and the replay. A lane is a line that steps between 0 and 1 (or
  filled blocks, Settings › Chart), red where undecided; name and colour a condition or a group, and read several as one
  bus, in bits, hex or a count (LK9b, ADR 0224).
- **The portfolio under stress** (RM5, ADR 0232): what 2008, 2020, 2022 and four more past episodes, or a period of yours,
  would do to the holdings of today, in shekels by the real daily moves; a holding younger than the episode is stood for
  by a security the screen names and you can change. A month in which SPY or the dollar moves a percent you type, carried to
  every holding as it moved in such months, and once more by SPY's worst months alone. The net worth after each, with an
  apartment, and the volatility with the dollar hedged or not.
- **A VaR that is tested, and the way to lose an amount** (RM6, ADR 0236): what a bad day, week and month could cost the
  portfolio, a week and a month from real ones; beside each number, how it did on the past: today's holdings since 2000 or in
  the last 1,000 trading days, and the portfolio as it was. And the other way round: type a loss, and see the likeliest way
  to it, how far SPY or the dollar alone would have to move, and how often it happened since 2000.
- **Did your decisions add value** (RM7, ADR 0234): every deposit and withdrawal of yours made in SPY (or any symbol)
  instead, its dividends taxed; and the portfolio you had on the period's first day left untouched. The shekels ahead or
  behind, before and after tax, by day and year by year; whether the gap can be told from luck, with its 95% range and the
  years it would take; and what each holding, fund, conversion and fee made of the profit, adding up to it.
- **The portfolio's days, and the way to its value** (WV5, ADR 0268): a year of squares coloured by each day's return, deposits
  left out, with every month's under them; and a chart from the money put in to the value, a step a cause (prices, the dollar,
  dividends, interest, fees, tax paid), then on to what a sale of everything today would leave.
- **A page for a day** (WV6, ADR 0270): click a day's square, or a day in the calendar or the Journal, for one page of it: what
  the portfolio made and what moved it, line by line, the market's largest moves, what fired, what you bought, sold and
  decided, the headlines and your note. What became known only later (how a decision ended) is kept apart, with its date.
- **A page for a symbol** (WV7, ADR 0272): **Open its page** in a symbol's menu, under the watchlist or in Ctrl+K gathers what the app
  has of it: the price and a chart with your cost, what you hold in each account, why you bought it, every trade and decision, your
  note, its alerts and what fired, events and headlines. The numbers are the other pages' own.
- **Where a number comes from** (WV8, ADR 0273): hold `Alt` and click a number of your portfolio, or a symbol's price or change: a
  small window shows what it was computed from and where each part is from, a step at a time, down to the transaction, the close and
  the Bank of Israel's rate. What is old or typed by hand is marked. `Alt+W` does it with the keys or a finger.
- **After each sale, and what it all costs** (RM8, ADR 0238): every sale of yours 1, 3, 6 and 12 months on, against what its
  money bought and against the index, with an average from ten sales and the range luck explains; whether you sell gains
  more readily than losses, against a blind pick; and what a year costs in commissions, conversions, account fees and the
  fees inside the funds, with the tax apart. The funds' fees are suggested with their sources, for you to confirm.
- **Theses, and rules of your own** (RM9, ADR 0242): why you bought each symbol and what would make you sell it, offered at a
  buy, shown at a sale, and asked about again after a year. Eight rules you can switch on (a security's largest share, buys a
  month, days held, a thesis first, and more): a trade that breaks one is marked and asked why, never stopped; and what
  breaking them cost against the index, once there are enough trades to say. Claude does not read any of it.
- **Your employer's shares, and goals** (RM10, ADR 0244): RSU grants and ESPP purchases held with a trustee, filled from the
  Equity tab or typed, with the tax by section 102 if sold today; how much of everything depends on the employer, with what
  vested and with everything; and the odds that what you hold reaches an amount by a day, after tax and in today's shekels, by
  the past as it was and with a cautious average, with the monthly deposit that gives 80%, and the way there on a chart (RM11,
  ADR 0247). The formulas are in the learn page *Goals and the employer's shares*. Claude does not read any of it.
- The Phase plane (LK10, ADR 0227): a side panel tab with two numbers of a rule against each other (RSI across, ADX
  up), the region where the rule is true shaded, the last 30 bars as a fading trail over a year of points, and the
  bars it was true on filled. The other conditions are held as on the last bar and listed, and the one that blocks is
  marked. A watcher's rule, an Expression indicator's, or any two expressions with a condition of your own. It
  follows the chart's symbol and the replay.
- The gate schematic (LK12, ADR 0233): a watcher's rule or an Expression indicator's drawn as a logic circuit in a side
  panel tab, with ANSI gates, a box for each comparison, indicator and flip-flop, and every wire with its value on the
  bar under the crosshair (green 1, 0, a dashed red x where undecided). A click on a block marks its part of the text
  and back; parts fold, and a large rule starts folded. The expression editor draws the same under its text as you type.
- An expression changed as a drawing (LK13, ADR 0237): in the full editor a click on an input or a wire opens a list of
  what fits there, a wire is dragged from a block to an input, and the marked block's operator and parameters are under the
  drawing. A block taken out leaves an empty input, and the text follows once the drawing is whole; one undo goes over
  both. **Edit a copy** opens a watcher's whole rule in its form and saves a new one, the original paused.
- A watcher that is a state machine (LK14, ADR 0240): named states in a form, each with the conditions that leave it, a time
  limit and prices to remember (`level`, read later as `@level`), and one cancel. It fires on entering the states marked to
  ring, with the way it came. The Watch board shows each symbol's state, the bars left in it, what it remembers and
  how far the next step is. Three templates: a breakout, its pullback and the continuation; a squeeze, its release and a
  confirmation; oversold, steadying and back over an average.
- A state machine seen and checked (LK15, ADR 0243): the Schematic tab draws its states with the rows in them, the arrows
  between them, the state it is in on the bar under the crosshair and how many times each row moved it over the whole
  history; the Logic analyzer shows its states as a lane. A button measures what followed each state as the Event study does,
  net of costs against every other bar, on the symbol or on all of the watcher's, and counts it as a trial. In the watcher's
  form the same drawing is changed: a click opens a state's fields, an arrow is pulled to another state, and the counts
  follow.
- Rules and logic, page by page (LK16, ADR 0246): one learn page to start from, for the language, the watchers, the Watch
  board, the Logic analyzer, the Phase plane, the Schematic and the state machines. Every one of them says the same of a rule
  on the same bar: random rules are held to it in the tests.
- The research agent (NT7, ADR 0170): Agents › Research agent searches a closed space of conditions (an output against a
  level or another output, a cross, a z-score, rising or falling, weekdays and months, QB8's features; Claude can
  narrow it from a goal in words, never seeing data) on a set, tests the best on a holdout the search never sees
  (purged folds, double costs, Benjamini-Hochberg over every candidate the holdout judged, StepM and SPA against no
  rule, the Deflated Sharpe with the true number tried) and proposes the survivors with the evidence for and
  against and why each may be luck. Approve makes a watcher with a follow-up that is flagged when its record leaves
  the holdout's range; Dismiss keeps it counted. A background job with Stop; nightly to Telegram if asked. Paper only.
- Phase NT's learn pages and guide chapter (NT8, ADR 0171): Watchers, The follow-up, The event study and The research
  agent, the Expression page with the whole language, and the index "Notifications and watchers, page by page", every
  worked example computed by the app's own code; the guide chapter "Notifications and watchers" walks the flow from
  Telegram's setup to the agent. The phase's review is `docs/NT_REVIEW.md`.
- Alerts on drawings (ADR 0154): Add alert on a horizontal line or ray, a trend line, a ray, an extended line, a
  channel's edge or a rectangle (entering or exiting), from the drawing's toolbar or the chart's right-click menu.
  The line is the one the chart draws (in bars of the chart's interval, in log price on a log chart), on the live
  price or at a bar's close; the alert follows the drawing when it moves, expires past a trend line's end, and
  deleting the drawing asks whether to delete its alert too or keep it paused (Undo puts both back).
- Indicator templates (ADR 0156): save the chart's indicators under a name (every setting, colour and pane height)
  from the Indicators dialog's Templates group, then Replace or Add them on the active chart from the dialog or the
  command palette, in one undo step. A template whose indicators changed since it was saved is not applied and says
  why; templates are in the daily backup and in Settings' export and import.
- An indicator from another interval (LP8, ADR 0160): an indicator's Interval (1h, 4h, 1D, 1W or 1M, longer than
  the chart's) computes it on that interval's bars and draws it as steps on the chart's ("EMA 20 (1D)"), each bar
  showing the last longer bar closed by then, the series a strategy's condition and an alert on the same interval
  read; kept in layouts, the default chart, templates and my defaults.
- A free screener (LP9, ADR 0161): a page of its own that filters a watchlist or the trading universe on each
  symbol's last closed daily bar: rows of a field (price and its age, change and gap %, volume and its 20-day ratio,
  the distance from the 52-week high and low, ATR %, the volatility's percentile, the regime, the sector) or any
  indicator output (also on 1W or 1M), an operator (crosses too) and a number or another field, in groups of AND,
  OR or XOR; a background run with Stop, sortable results that open the chart or go to a watchlist, every symbol
  left out with its reason; saved screens with their last result, in the backup and in Settings' export and import.
- CSV export everywhere it helps (LP10, ADR 0163): **Download CSV** beside a backtest's trades and equity, the
  decision journal (with its tags), a paper account's trades and journal, the alerts' log, the screener's results and
  the symbols left out, the leaderboard and the ranking, and **Download CSV: bars** in the chart's menu and the
  palette (the loaded bars with the visible indicators); the rows on screen, every number at full precision, times in
  ISO UTC with the exchange's zone, files Excel opens as they are, named by what and when.
- Phase LP's close (LP11, ADR 0164, [docs/LP_REVIEW.md](docs/LP_REVIEW.md)): the ten rounds reviewed together; a
  pair follows its first leg's calendar (a coin-led pair never closes, an NYSE pair keeps the half days); learn
  pages for the events calendar, the higher interval, the screener and pairs, each worked example tested; "Phase
  LP: what's new and where" in Getting started; `scripts/lp_real_run.py` runs the calendar and two screens on real
  data.
- A Sectors view (named Research before UX5): returns by sector and period (1W to 3Y, total or price return) as a heatmap,
  each sector's members against its ETF and each ETF against SPY; one pair's relative strength line with the trend
  of its last sessions (a Tel Aviv share against its index, or against SPY in dollars); a map of every member as a
  tile grouped by sector and coloured by its return; a correlation matrix of daily returns on a diverging scale and
  any pair over time; a rotation map (relative strength against relative momentum, each sector with its trail, by a
  documented formula of ChartLab's own, a watchlist's symbols too, and a player that replays the trails day by day);
  and breadth (the share of members above their 50- and 200-day averages, an advance/decline line); and residuals (QB1, ADR 0142): each US stock's betas against SPY
  and its sector ETF, R², its residual's half-life and s-score, the candidates marked and any stock's s-score and
  cumulative residual over time; and optimal weights (QB2a, ADR 0143): the in-sample efficient frontier of a set
  with 1/N, minimum variance, the mean-variance optimum, tangency, ERC and HRP, each walked forward against 1/N with
  "Beats 1/N" or "Does not beat 1/N", and each one's weights and part of the VaR and ES, beside the constrained
  portfolios walked net of costs (QB2b); and the ETF lab (QB2b, ADR 0145): SPY, a sector ETF, QQQ or TA35 against
  the optimum of its own members, each method walked forward net of costs with its tracking error, active share,
  turnover and effective holdings, the ETF's style weights and implied returns, and every setting run in the
  background as trials judged by the deflated Sharpe; with a survivorship warning wherever today's members are used.
- **Residual mean reversion** (QB1, ADR 0142): a stock's return less what SPY and its sector ETF explain, its
  running sum fitted as an AR(1) over a rolling window, and the s-score of Avellaneda and Lee where its half-life is
  in a band (Settings › Quant); as an indicator that reads the other symbols' bars, a backtest family (its short
  side in backtests only) and a sixth source of the Odds tab's stack.
- **Covariance and portfolio risk** (QB2a, ADR 0143): the sample, Ledoit-Wolf, EWMA and Yang-Zhang × shrunk
  correlation covariances with their condition number (Settings › Quant), the closed-form optimal weights with a
  Bayes-Stein mean and the in-sample Sharpe ratio beside its unbiased value, normal and filtered-historical VaR and
  ES with each holding's part, and equal risk contribution and hierarchical risk parity as paper-account weights.
- **Constrained portfolios** (QB2b, ADR 0145): long-only with a cap, an L1 limit (130/30), an L2 pull toward 1/N, a
  turnover cost and the least mean absolute deviation, solved in numpy to their KKT conditions (Settings › Quant's
  limits), walked forward net of the backtester's commission; a capped minimum-variance weighting for the paper
  accounts.
- **Tests on a family of strategies** (QB3, ADR 0147): a sweep's points, a leaderboard run's rows on each symbol and
  the ETF lab's settings tested together against their benchmark on one stationary bootstrap: Romano-Wolf StepM's
  "Survives the family" in words, Benjamini-Hochberg (or -Yekutieli) q-values, Hansen's SPA p-values and a t > 3
  note; the Odds tab's sources against the constant with the same false discovery rate (Settings › Quant).
- **The research universe** (QB4, ADR 0148): every member of the S&P 500 since 2016, today's and past ones with the
  days each was in the index, and the US ETFs (25 industry, factor and cross-asset ETFs joined the trading universe),
  daily bars only, apart from the chart's symbols. Sectors › Universe loads them in the backfill on Load (Alpaca's
  adjusted daily bars where no other provider has them), lists the missing members with the reason and states the
  share of past members missing; `scripts/research-universe` refreshes the membership from fja05680/sp500.
- **The relationships lab** (QB5, ADR 0149): Sectors › Relations runs, after the close and on Recompute, the
  correlation matrix of the research universe's returns (or QB1's residuals) over a window, denoised by
  Marchenko-Pastur, average-linkage clusters and Mantegna's minimum spanning tree (a group's own tree); each stock's
  rolling correlation with its sector ETF against a one-sided conformal range, Benjamini-Hochberg over the scan
  ("Correlation breaks"), a watchlist alert on a break and a line on the agent's ticket; exposure to SPY and the
  factor ETFs (MTUM, QUAL, VLUE, USMV, IWM, each minus SPY) with Newey-West t-stats and a sentence, for a stock, a
  backtest and a paper account. Runs in a process pool as a job with progress and Cancel, stored with its inputs' hash.
- **QB6's indicators** (ADR 0152): ADX/DMI, Supertrend, Keltner channels with the Bollinger squeeze shaded, 12-1
  momentum, the 52-week high, RVOL by time of day, and the Anchored VWAP, placed with the drawing toolbar's tool or
  its settings' Pick on chart; beta, correlation and relative strength against a benchmark (Auto: the stock's sector
  ETF, else SPY) in a new "Versus a benchmark" family. Each has a learn page and the full test harness.
- **Seven classic indicators** (XY5, XY6, ADR 0177): the Ichimoku Cloud, its leading spans and cloud drawn 25 bars
  past the last bar (green or red, split where the spans cross) and its lagging span 25 bars back, the values never
  reading a later bar (rules read the lines and the cloud under the bar, never the lagging span); Parabolic SAR as
  dots (Pine's `ta.sar`); Aroon, CCI with its SMA 5, Williams %R, ROC (the expressions' `pct`) and MFI, which on a
  symbol without volume stays empty and says why in the legend (as every indicator that reads volume now does).
- **Money flow** (LK1): Accumulation/Distribution, Chaikin Money Flow, the Chaikin Oscillator, the Elder Force Index
  and the Klinger Oscillator with its signal, each as TradingView's built-in, in volume units in its own pane; A/D and
  the Chaikin Oscillator match TA-Lib's `AD` and `ADOSC`.
- **Squeeze and trend quality** (LK2): Squeeze Momentum (Bollinger 20×2.0 inside Keltner 20×1.5, LazyBear's momentum
  histogram, a red, green or blue dot for on, off or mixed, and the state readable in alerts; a BB multiplier of 1.5
  gives LazyBear's values), the Choppiness Index with its 61.8 and 38.2 levels, the Vortex Indicator and Kaufman's
  Efficiency Ratio (0 to 1, empty on a flat window).
- **Classic momentum** (LK3): Stochastic RSI, TRIX (TradingView's, on the log close), Know Sure Thing, the Coppock
  Curve, the Chande Momentum Oscillator (Chande's plain sums), the Ultimate Oscillator, and the Chandelier Exit as
  the common TradingView script (a trailing 3 ATR stop that flips with Buy and Sell, its direction readable in
  alerts); Stochastic RSI and the Ultimate Oscillator match TA-Lib's `STOCHRSI` and `ULTOSC`.
- **Rolling statistics** (LK4, ADR 0213): the skewness and the excess kurtosis of the returns (bias-corrected, as
  Excel and pandas), their lag-1 autocorrelation with its 95 % noise band, the volatility of the volatility, the
  rolling Sharpe ratio (the backtest's definition) and the drawdown from the window's peak; checked against pandas,
  and all readable in alerts and the screener.
- **Rotation** (LK5, ADR 0214): a symbol's relative strength and relative momentum against a benchmark on its chart, by
  the Sectors map's own function, with the quadrant as a number an alert can read. The map takes any of your
  watchlists against SPY (a share in shekels in dollars), and can count distances in each symbol's own typical moves.
- **Ranking across stocks** (QB8, ADR 0155): Agents › Ranking tests the s-score, the 12-1 momentum, the 52-week
  high's nearness and the beta over the research universe, point in time (each feature's daily rank-IC by horizon
  with Newey-West, its quantiles net of costs, each a trial), and gates the board on one composite whose directions
  are set in advance (one-sided, Benjamini-Hochberg over its horizons). When it passes, its top trading stocks get
  DT11's calibrated odds of a plan (with the cross-asset regime as sources that must pass), the expected R net of
  costs with a range, Ledoit-Wolf's limit on correlated candidates, DT4's size and DT5's check. Shown only: no
  ticket or paper account changes; each night's board is kept for a forward record. A job in a worker process,
  nightly and on Recompute, read from its stored result.
- **Quant, reviewed** (QB9, ADR 0157): the Phase QB review register (`docs/QB_REVIEW.md`), its 18 learn pages in
  one template (what it answers, the formula, defaults, a worked example, how to read it, the evidence with its
  sources, its decay, the limits) with an index page and a page on the research universe, and the guide's "Quant:
  where to start" with how to read each verdict; `scripts/qb_real_run.py` runs Relations and Ranking on the real
  research universe. QB10 (ADR 0159) fixed what the review found in the numbers: each stock's measured spread in
  Ranking, the labs' costs, borrow and ruin, beta, correlation and RS on the days both symbols trade (a crypto or
  TA35 against SPY), DT11's s-score on closed daily bars, TA35 in dollars beside the ETFs and out of its own shares'
  sets, and Ranking's regime sources judged on rows their choice never saw.
- A Markets view, the overview at a glance: index tiles (SPX, NDX, DJI, VIX, TA35, TA125, a US index with its ETF
  live under it), the sector map, the movers (up, down and unusual volume, the US and Tel Aviv each on its own),
  breadth, the day's news and the Bank of Israel's rate, yearly inflation and dollar rate with the value before
  each, and Israel over time (the rate, the real rate on the CPI known that day, inflation, the monthly CPI, USD/ILS
  and the new mortgages' rates, on small charts, with a learn page on the real rate, the Fisher ratio); one Period (the day, or 1W to 3Y) for the map and the movers, the US stocks live in market hours. A symbol
  charts it, a news row opens its News tab, a sector's title opens Sectors on its row.
- One way to show a number (UX4, ADR 0105): at most 2 decimals everywhere (a price by its symbol's tick, statistics
  and the ₪/$ rate 3), the true minus and a sign on every change, dates as DD/MM/YYYY, gains and losses in the up
  and down colours on cards and tables, correlation in blue and orange. Every view opens on its header (title, tabs,
  `?`), keeps its tab and results while you are elsewhere, and answers Ctrl+K, `?` and Alt+Shift+1 to 9 and 0; a render
  error shows Try again instead of a blank page (UX5).
- One meaning per word and flows that finish (UX6, ADR 0108): a saved leaderboard row leads to its recommendations
  or to an account, a blocked button says why before the click, empty screens have the button that acts, side
  panels close on Esc, a sector's link opens its row; a long run (a leaderboard, a Planner simulation, a backfill)
  shows in the top bar and says when it is done. The Planner in cards (UX7): an error leads to its input on any tab
  or option, Reset inputs and Load scenario can be undone, Compare sums up options A and B with the inputs that
  differ and takes a saved scenario's option as B.
- The Strategy tab in five sections (UX8, ADR 0110): Build, Backtest, Evaluate, Leaderboard and Ideas under an
  anchor menu that stays in view, each folding; a backtest's numbers once, in the results panel; a reload keeps the
  sidebar's tab, the strategy with its unsaved changes (marked, with Discard) and the last backtest's results; the
  profile's facts and the leaderboard's method behind "i" and "?".
- An address for every place (UX9, ADR 0112): `#/agents/accounts/long_term` names the view, its tab and Agents'
  profile, so a reload, a bookmark and Back keep it; Back closes an open dialog or side panel first. One tab strip
  with ←/→ and Home/End everywhere, skip links past the top bar, and the drawing tools and the rail as one Tab stop
  each with ↑/↓.
- Seven type roles and three weights that Text size scales (UX10), table headers that stay in view, the equity
  chart's drawdown on a band of its own with dates, units named in the column headers.
- Small screens and the chart grid (UX11, ADR 0115): a grid's small charts show a one-line legend (symbol, close,
  change; the bar under the pointer) with their indicators folded and no watermark; the lines between the charts
  drag; the top bar's More menu holds whatever a narrower window leaves out, down to 850 px; the side panel stays
  beside the chart from 1,024 px.
- A user guide that matches the screen (UX13): read whole against the new UI, every picture retaken, the Strategy
  chapter in the order of the tab's sections; the statistics' 3 decimals marked and checked with the rest.
- A calendar (LP1, LP2, ADR 0150): the NYSE's holidays and half days, the Bank of Israel's rate decisions, your
  earnings dates and Yahoo's (unofficial, may move), and Alpaca's dividends (with their pay dates) and splits for
  every watchlist's symbols, as a month or an agenda, filtered by kind and watchlist, read once a day in the
  background; the same events as E, D, S and H markers on the chart with your journal's fills and exits (and the
  paper accounts' with a toggle), each on the bar that holds its time, a click opening its row, and the next event
  as a chip by the legend.
- Small additions (SA1, ADR 0186): the last 10 symbols first in symbol search; a new drawing in the look you
  last gave its tool (Use my default goes back); a note per symbol on the legend, the symbol card and the
  watchlist (yours only: Claude does not read it); the calendar exported as an `.ics` file; seasonality by month,
  weekday and turn of the month in the Statistics tab, Holm-adjusted; a volume profile of the visible range, of
  each session and of a range you draw.
- Tags on the decision journal (LP3, ADR 0151): setup, mistake and emotion lists edited in Settings › Day trading,
  picked when a decision is recorded, edited and filtered on the Journal tab, kept beside the append-only journal so
  no recorded number changes; a paper trade's strategy as its setup tag.
- Yahoo (default), Tiingo fallback, Alpaca SIP bars back to 2016, bars to the second from SIP trades, the
  bid-ask spread from SIP quotes and live prices from the IEX stream (market data only), a SQLite cache, a Data
  quality tab with the spread by time of day and Alpaca's dividends and splits checked against Yahoo's (a legend
  warning when they disagree), a daily intraday collector and an offline mode on fixtures.

The full feature list, round by round, is in [docs/ROADMAP.md](docs/ROADMAP.md) and the
[decision records](docs/adr/README.md).

## Quick start

Prerequisites: [uv](https://docs.astral.sh/uv/) (installs Python 3.13 for you), Node.js 22+, Git.

### Windows (PowerShell)

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned                        # once: allow local scripts
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"   # install uv
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"                        # or open a new PowerShell

cd $HOME   # never inside C:\Windows\System32
git clone https://github.com/tamirgabgab/trade-nig-view.git chartlab; cd chartlab
Copy-Item .env.example .env        # optional API keys
.\scripts\setup.ps1                # backend + frontend dependencies
.\scripts\dev.ps1                  # development: backend :8000 + Vite :5173, reloading
.\scripts\test.ps1                 # all tests, lint, typecheck
.\scripts\install-shortcut.ps1     # optional: a "ChartLab" icon that updates and opens the app
```

The **ChartLab** icon pulls the latest version (`git pull --ff-only`, libraries reinstalled only when they changed, or when the last install failed),
starts ChartLab as one process (the backend serves the built page on :5173 beside the API on :8000, rebuilding the
page first when the update changed it) and opens it in a window of its own (Edge, Chrome or Brave; another browser opens
a tab); offline, it starts the version on disk. Other scripts:
`update.ps1`, `gen-api.ps1` (after a backend model change), `make-fixtures.ps1`, `collect-intraday.ps1`,
`install-collector.ps1` and `backfill.ps1` (see [CLAUDE.md](CLAUDE.md) §3 for the full list).

> **Smart App Control on:** use the signed Python from python.org (`winget install -e --id Python.Python.3.13`),
> set `UV_PYTHON_PREFERENCE=only-system` for your user, delete `backend\.venv` and run `.\scripts\setup.ps1` again.

### macOS / Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
git clone https://github.com/tamirgabgab/trade-nig-view.git chartlab && cd chartlab
cp .env.example .env
./scripts/setup.sh && ./scripts/dev.sh
```

Then open http://localhost:5173 (app) and http://127.0.0.1:8000/api/docs (API docs). To run it as the Windows icon
does, one process with the built page: `cd backend; uv run python -m app.serve`. `OFFLINE=1` in `.env` serves
committed fixtures only. The backend answers this machine only: another host name, or a change sent from another
site's page, is refused (`CHARTLAB_ALLOWED_HOSTS`, [ADR 0056](docs/adr/0056-review3-v4-fixes.md)). End-to-end tests: `cd frontend; npx playwright install chromium; npm run e2e -- --trace off`.

On the chart: type any letter to search symbols, `/` to add an indicator, `?` for every shortcut. Indicator
verification writes a scoreboard to `backend/.reports/indicator_scoreboard.csv`
(`cd backend; uv run python -m pytest tests/golden`); `backend/tests/golden/tv_crosscheck.json` takes values from TradingView.

## Project layout

```
backend/     FastAPI app: data providers + cache, indicators, analysis, backtest, planner, tests
frontend/    React + TypeScript + Vite app, ChartEngine wrapper, drawings, planner, UI components
docs/        roadmap, architecture, research, plans, ADRs, learn pages, the user guide (docs/guide)
strategies/  your Python strategies (see strategies/README.md)
scripts/     setup, dev, test, update, gen-api and data scripts (PowerShell + bash)
```

## Documentation

- [Roadmap](docs/ROADMAP.md) · [Architecture](docs/ARCHITECTURE.md) · [TradingView research](docs/TRADINGVIEW_RESEARCH.md)
- Plans: [Phase 4](docs/PHASE4_PLAN.md) · [Alpaca](docs/ALPACA_PLAN.md) · [Home vs Market](docs/HOME_VS_MARKET_PLAN.md)
  · [Withdrawals](docs/WITHDRAWAL_PLAN.md)
- [Architecture decision records](docs/adr/README.md) · [Python strategies](strategies/README.md)
- [CLAUDE.md](CLAUDE.md) — operating manual for AI-assisted development sessions

## Data sources and terms

ChartLab is a private, local research tool. Market data comes from
**Yahoo Finance via [yfinance](https://github.com/ranaroussi/yfinance)** (default, no key; unofficial, for personal
use; throttled and cached), **[Tiingo](https://www.tiingo.com/)** (optional key; fallback for stocks and ETFs) and
**Alpaca** (optional paper-account keys; market-data endpoints only, never trading). Real offline snapshots
(`backend/fixtures/`) are committed once `make-fixtures.ps1` has run. Respect each provider's terms; do not
redistribute downloaded data.

**Claude (Anthropic API, optional key):** only on request, under your key's terms. Translate sends your text, the
conversation so far, the app's indicator, profile and symbol lists and the chart's symbol; Explain in words sends a
research's numbers; Propose ideas sends your goal, the profile, the strategy and the in-sample results (never the
symbol, the dates or the held-out results); Claude's families send the profile's existing families only. No bars
are ever sent, and the key stays in the backend.

## Disclaimer

ChartLab is for education and research only. **Nothing in this project is financial advice.** Indicator values,
backtests and any agent output may be wrong. The project contains no real-money trading functionality and never will
without a separately designed phase.

## Attribution

Charts are rendered with [TradingView Lightweight Charts™](https://github.com/tradingview/lightweight-charts)
(Apache License 2.0), Copyright © TradingView, Inc. The attribution notice and a link to
<https://www.tradingview.com/> are in the app's Settings › About and its bottom bar ("Charts by TradingView"), and in
[NOTICE](NOTICE); the charts draw no logo (ADR 0101).
ChartLab is not affiliated with TradingView; "TradingView" is a trademark of TradingView, Inc.
