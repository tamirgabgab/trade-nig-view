# ADR 0150 — The calendar and its markers on the chart, with your trades (LP1, LP2)

- Status: Accepted (2026-12-12). Rounds LP1 and LP2 of `docs/LP_PLAN.md`, built in one session (the user's decision,
  2026-12-12); the user's answers are in "Answers (2026-12-12, before LP1)". Builds on the exchange calendar
  (`app/data/trading_calendar.py`), Alpaca's corporate actions (A4b, ADR 0061), the user's earnings date (DT8,
  ADR 0128), the decision journal (DT13, ADR 0133) and the paper accounts' journal (AG2, ADR 0090).

## Context
ChartLab knew the NYSE's holidays (for the backtester), Alpaca's dividends and splits (for Data quality's check
against Yahoo) and one earnings date a symbol typed by the user, but showed none of them as dates. The user asked
for a calendar (LP1) and for those dates and their own trades on the chart (LP2).

## Decision
- **One event store, answered from what is held.** `GET /api/calendar?start&end&symbols&kinds` (exchange days
  `YYYY-MM-DD`, inclusive; `symbols` omitted: every watchlist's) returns `holiday`, `early_close`, `earnings`,
  `dividend`, `split` and `boi_rate` events, each with its `source` (`nyse`, `user`, `yahoo`, `alpaca`, `boi`) and
  its details (a dividend's amount and pay date, a split's new/old ratio, an early close's or a BoI decision's
  time, an earnings report's time of day). The window lies in 1990..2200. A request reads no provider: 12 ms for a
  month, 15 ms for 37 years from the cache here.
- **Holidays and half days** come from `trading_calendar.nyse_days_off` (`exchange_calendars` stays imported only
  there): a weekday without a session is a holiday (its regular name, else "Market closed"), a session closing
  before 16:00 New York a half day. Nothing outside the calendar's known days (past its horizon every weekday would
  look closed). Tel Aviv has no holidays modelled, so none are shown. They are left out of an answer whose
  `symbols` names none on the NYSE's calendar (a TASE stock's or a coin's chart shows no NYSE half day).
- **Dividends and splits** are Alpaca's corporate actions (`AlpacaProvider.corporate_actions`, the market-data host),
  read from 2016 (less a margin) to 400 days ahead, so declared ex-dates come too. Data quality's check
  (`CorporateActions.check`) could not be reused as it is: it cuts at Yahoo's last bar, keeps no pay date and the
  backfill stores only its counts. The calendar reads the same provider call into its own rows instead
  (`alpaca_calendar`): a dividend at its declared amount per share of its day (not split-adjusted, as Alpaca
  gives it), its pay date where the row has one (old rows have none), a split as `new_rate / old_rate`. A symbol
  Alpaca does not cover (not a US stock or ETF) has none.
- **Earnings.** The user's date (DT8) and Yahoo's calendar, fetched only in `providers/yahoo.py`
  (`fetch_earnings`): `Ticker.get_earnings_dates(limit=25)` gives past and coming reports, each a day in
  the symbol's exchange zone, with its time on New York's session only (before 09:30: before the open; from 16:00:
  after the close; midnight, inside the session or another exchange's: unknown), and
  `Ticker.calendar` says whether the next date is a window (two dates: that report is **estimated**); with no
  dated report, the calendar's first date is used, time unknown. A refresh replaces what is held from Yahoo's
  first listed report on (a date that moved goes, even once past); older ones stay (Yahoo lists about five years). The user's date replaces Yahoo's of the
  same symbol and **calendar quarter**. Every Yahoo date is marked "Yahoo, unofficial, may move". Yahoo's dates are
  the calendar's only: DT8's earnings check and the journal's sizing still read the user's date alone, so no
  existing answer changes.
- **The Bank of Israel's decisions** are `backend/config/boi_rate_decisions.toml`, the publication dates of the
  Bank's schedules read on 2026-12-12 (2026: the Hebrew page's PDF; 2027 and January–April 2028: the English page
  "Interest rate announcement dates 2027-2028"); both URLs and the date read are in its header. A test checks the
  file parses, is sorted and has no duplicates. It is refreshed by hand **once a year**, when the Bank publishes the
  next list (the Bank says a date may move). No CPI release dates (the CBS site is not an allowed host).
- **The cache and the refresh.** Downloaded events live in `bars.db` (`calendar_events`, `calendar_fetched`, in
  `app.data.cache.event_cache`), like the bars. `CalendarRefresher`, a thread of its own, reads each source of each
  symbol at most once a UTC day: every watchlist's symbols, and a symbol a request names (a chart's symbol in no
  watchlist) at once; a request never waits for it, and a symbol not read today is `pending` in the answer (the
  page asks again every 30 s while one is). A failed source is not marked read and is asked again after an hour;
  until then it is not pending, so the page stops asking. A day can hold two dividends (a regular and a special).
  Alpaca's calls go through its background gate and token bucket, Yahoo's through its bucket. `OFFLINE=1`: no
  refresh, the downloaded kinds come from `<fixtures>/calendar/events.json` only.
- **The Calendar page** is a sixth view (`#/calendar`, `Alt+Shift+6`, the rail's **Open calendar**, the palette's
  "Open calendar"), not in the top switch and not a start-up view: a month grid or an agenda, filters by kind and
  by watchlist, today marked (in the display zone), each event with its source. A click opens its symbol (a market
  event: the chart's symbol) on the chart at that day: `chartDataStore.focusDay`, Go to date's scroll with a day
  (its first intraday bar; on daily and longer bars the one that holds it; older pages load until it is in).
- **Markers (LP2).** The events and the trades are series markers through `ChartEngine.setEventMarks`, merged with
  the indicator, signal, backtest-trade and news markers into the one list of the main series (in bar order; none
  lost). Each has an `id`; Lightweight Charts 5.3 reports a clicked marker's id in `hoveredInfo.objectId` (read in
  its source, `externalId: marker.id`, and checked in Chromium on the E2E data), so a marker's click goes to
  `onMarkerClick` and places no drawing. E (earnings), D (dividend, on its ex-date), S (split), H (half day) sit
  above the bar; a holiday has no bar and stays on the calendar. The journal's fill is an arrow at its fill price
  (`atPriceMiddle`) and its exit a square, green when it won (gross R > 0), red when it lost, blue while open; a void
  decision has none. The paper accounts' entries (side arrows) and exits (a square, coloured against the
  strategy's last entry price) come from `GET /api/accounts/fills?symbol=`, which reads the accounts' journals
  without running them, leaving out a fill a later run found gone (`detail['gone']`), the rest paired in bar order.
  A click opens the row: Trade plan › Journal on the decision, Agents › Accounts › Journal
  on the row (its account's card first), or the calendar on the event's month (`uiStore.openRow`). The panel that
  shows the row takes the click once and clears it (`useRowFocus`), and scrolls to the row once.
- **Placement** (`chart/eventMarks.placeMarks`, one pure function with a property test): a marker sits on bar i only
  when `start_i <= t < end_i`. Daily and longer bars hold exchange days (1D its day, 1W seven days, 1M to the next
  month's first, the last bar included); an instant is read as its **exchange** day in the symbol's zone (a 19:30
  New York fill is Friday's, not Saturday UTC's). A daily decision's or daily strategy's fill time is its bar's
  midnight UTC, so it is read as that UTC day. Intraday bars hold `[time, time + interval)`; a day event sits on the
  day's first bar, an early close and earnings after the close on its last. A time no bar holds (a weekend, a
  holiday, a gap) is not drawn: never moved to another bar. Only bar indexes come out; `ChartEngine` alone shifts
  times to the display zone; markers change no bar or indicator value. The journal's prices are raw (DT13 keeps
  them so); on an adjusted chart a fill before a later dividend sits a little off its candle, by that factor.
- **The next event** past the last bar (and not before today) is a chip by the legend ("Earnings in 73 days",
  "Half day in 11 days", numbers through `format`), its date and source in its tooltip.
- **Settings › Chart › Markers on the bars** (the DEF document's `chart.marks`): earnings, dividends, splits, half
  days and the journal on, the paper accounts off (the user's answer); a document saved before reads these. The
  Object tree's **Markers** section hides a group (calendar events, journal trades, paper account trades) on every
  chart for the session.

## Consequences
- Two more Yahoo requests and one Alpaca request a stock a day, in the background, for the watchlists' symbols.
- Yahoo's earnings pages are unofficial and can fail or move; the user's own date always wins its quarter.
- The BoI file goes stale after its last date until it is refreshed by hand (once a year).
- No new dependency. No number of an existing feature changed: indicators, backtests, odds and DT13's statistics
  read nothing new.
