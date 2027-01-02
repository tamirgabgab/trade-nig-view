# The chart

The Chart view shows one to four charts of a symbol, each with its own interval, chart type, indicators and
drawings. Around them are the top toolbar, the drawing toolbar on the left, the bottom bar, and the sidebar on the
right with its rail of tabs.

![The chart view: the top toolbar, the drawing toolbar, an SMA on the price and an RSI pane, the watchlist](img/overview.png)

What is saved where, in short:

| What | Where it is kept |
|---|---|
| The grid, each chart's symbol, interval, chart type, scales, indicators and visible range | The open **layout**, on the backend (`data/app.db`), saved a second after every change |
| Drawings | Per **symbol** (every interval shows them), on the backend |
| Watchlists and alerts | On the backend |
| Theme, settings, ETH and SPR, the Structure menu's Gaps and Forecast, the drawing tools' choices, the open sidebar tab and the panels' widths | This browser only |
| The view, its tab and, in Agents, the profile | The address (`#/agents/accounts/long_term`): a reload and Back keep it |
| A bar replay, undo history | Nowhere: a reload starts in the present, with nothing to undo |

## The top toolbar

![The top toolbar of a window 1,440 px wide: every button in the bar](img/top-toolbar.png)

From left to right: ChartLab's name and the views; on the chart only, the symbol and **Compare with another
symbol**, the minute menu and the intervals, the chart type, **Indicators** and **Structure**, **Alert**,
**Replay**, **Undo** and **Redo**; on the other views, [the market strip](#the-market-strip). At the right end: a long run's chip and the API dot (every view); the chart grid
and the layout (the chart only); then **Hide amounts**, the theme, the keyboard shortcuts, **Notifications**, **Settings**, fullscreen, the snapshot
(the chart only) and **More** (the chart, on a narrow window). Each group has its section below.

**Menus.** The arrows move through a menu, `Enter` picks and `Esc` closes it. A menu with a setting that turns on
and off (**With the background**, **Logarithmic scale**) or a choice of several (the chart type) keeps a column at
the left of every row: a tick there marks what is on, and an empty place a setting that is off.

**Narrow windows.** Under 1,440 px the chart's bar moves buttons into its **More** menu (`⋯`, at the right end),
which holds exactly what the width leaves out:

- below 1,440 px: **Undo**, **Redo**, **Hide amounts** (while they are hidden it stays in the bar), the theme, **Show keyboard shortcuts**, **Demo steps** and the snapshot (**Copy image**,
  **Download PNG**, **With the background**); **Indicators** and **Replay** show their icons only;
- below 1,120 px: **Create alert** and fullscreen;
- below 1,000 px: **Compare with another symbol**, **Bar replay** and the layout (**Save layout**, with its state,
  **Rename…**, **Make a copy…**, **Open layout…**).

**Notifications** and **Settings** always stay in the bar, and the shortcuts and the command palette still work. The other views keep
all their buttons in the bar. The app is made for a desktop window of 850 px and wider; a [phone](learn:guide-phone) has
a frame of its own.

### Views

- **Chart, Markets, Sectors, Planner, Agents:** switch the view (Alt+Shift+1 to 5 from any view; 6: the calendar, 9: the
  Portfolio, 0: Today). On every page but the chart, **Today** and **Portfolio** stand after them; on the chart, which
  needs the room, they are the rail's. Every view
  keeps its state while you are elsewhere: its tab, its profile, a run's results; a view's data is fetched again
  on return when it is old. The address names the place (`#/agents/accounts/long_term`: the view, its tab and,
  in Agents, the profile), so a reload and Back keep it, and the address can be bookmarked; Back closes an open
  dialog or Agents panel first. Each view but the chart opens on its header: its title, its tabs, its `?`. Agents
  has seven tabs: **Home**, **Recommendations**, **Ranking**, **Accounts**, **Research agent**, **Paper agents** and
  **Reviews** (the Agents chapter).
- **Page** (after the views, while the Calendar, the Screener, the Watch board, the Wall or the Status is open): the open
  page's icon and name. On Today and Portfolio, which the views already show, it says **More pages**. A click opens a menu
  of the seven pages; the open one is ticked.
- **The window's title:** on the chart, the symbol with its last price and the day's change (`NVDA 834.34 +2.85% ·
  ChartLab`), so the price is seen on the taskbar and in Alt+Tab; on a page, the page's name. Unread notifications
  put their number in front (`(3) …`), as on the bell. It never holds an amount or a holding of yours.
- **A page on a second screen:** `Ctrl+K`, type **new window** and pick a page (**Open portfolio in a new window**):
  it opens in a window of its own, to be put on another screen, and the chart stays where it was. A symbol clicked on
  that page opens on the main window's chart, and the page stays. While a replay, a drawing or a dialog is on there, the
  symbol waits for its end, and the main window says so. With no main window open it opens in its own window, as usual,
  and so does what is of that window's chart alone (an agent's trades, a drawing that Claude proposed). The windows a page
  opens (Alerts, the Journal, Data quality) open over that page. A setting or a transaction changed in one window is in the
  others a moment later.
- **A chart on a second screen:** `Ctrl+K`, **Open a chart that follows this one in a new window**
  ([below](#a-chart-that-follows)).

### A chart that follows

![The second window: its control says that it follows](img/second-window.png)

A second chart window, for another screen, that always shows the main window's symbol: weekly bars there and 5 minutes
here, say. `Ctrl+K`, type **follows** and press Enter. One can be open at a time.

- **Its look is its own:** interval, chart type, indicators, compared symbols and side panel. It starts as the main
  window's was, and is kept as the layout **Second window**, so it opens the same next time. The drawings, the alerts and
  the notes are the symbol's, so both windows show them: a line drawn in one is in the other a moment later. `Ctrl+Z` in a
  window takes back what was done in it.
- **Following** (at the top left) says that it follows. A click stops it, and another click follows again. Picking a
  symbol in the second window stops it too: the main window is never changed from there. **Not following** says so.
- The arrow beside it, **What follows**, has two more: **Its interval too** and **Its crosshair too** (the bar under the
  main window's crosshair is marked). Both are off at first and kept for the next time. An interval you pick in the
  second window stays until the main window's changes.
- While the second window has a bar replay, a drawing being made or a dialog open, the next symbol waits
  (**NVDA waits**) and comes when it ends.
- With several charts in the main window, the active one is followed. With several in the second window, the first
  follows and the others stay.
- **No main window** says that the main one was closed: the chart stays on its last symbol, and follows again when
  ChartLab is opened. When ChartLab is open in several windows, the first one opened is the main one.

It works between windows of the same browser on this computer.

### The market strip

On every view but the chart, the bar's free room shows up to four symbols with their last price and the day's change:
**SPX**, **BTC** and **USDILS** (the market's dollar rate, not the Bank of Israel's) at first. A click charts one, and
[the quick look](#the-quick-look) and [the symbol's menu](#the-symbol-menu) work on it. A narrow window shows the first
ones only. **Settings › General › Market strip** picks the symbols, or turns the strip off.

### Symbol and compare

- **Symbol search** (the symbol, e.g. `AAPL`): opens the search. Typing any letter or digit on the chart opens it
  too, with that key already typed.
  - An index, a future, a currency or a coin goes by one short name on every screen: SPX for Yahoo's `^GSPC`, BTC for
    `BTC-USD`. The search finds it by both.
  - The matches come in this order: the exact ticker, tickers that start with what you typed, a word of the name,
    any part of the name, then a sector or industry word. They are grouped as in the universe (Indices, ETFs,
    Stocks, Crypto, ...).
  - **Symbol** is the search box; Enter or a click charts the highlighted symbol in the active chart.
  - **Recent:** with the box empty, the last 10 symbols you charted come first, newest on top (saved in `app.db`),
    without the ones you only passed [from the keyboard](#the-watchlist); **Clear recent** in the footer empties the
    group.
  - **New synthetic symbol…** opens the synthetic-symbol editor (the Planner chapter); on a synthetic symbol the
    footer offers **Edit**.
  - **Find a Tel Aviv security…** opens [A Tel Aviv security from Yahoo](#a-tel-aviv-security-from-yahoo); on a
    symbol added there the footer offers **Remove**.
  - **A pair** (LP7): type two symbols with `/` for their ratio (`AAPL/SPY`) or `-` for their spread
    (`AAPL-SPY`); the first match is the pair, marked **(a new pair)** until it is saved. Enter opens it as a
    synthetic symbol (`SYN:AAPL_SPY`, shown as `AAPL/SPY`, by its legs' short names: `SPX/QQQ`), drawn as a line;
    typed again, it opens the saved one. An exact ticker wins (`BRK-B` is Berkshire, not BRK minus B). More in
    [Pair symbols](learn:guide-planner#pair-symbols).
- **Compare with another symbol** (`+`): the same search, titled **Compare with**. The pick is drawn as a
  percentage line, and the chart switches to the percent scale so both start at 0 %. Up to three symbols; the
  button is disabled at three. Each compared symbol has a line under the legend with a button that removes it. On a
  minute interval a synthetic symbol has no bars and is listed as such (a pair has its legs' minute bars). On the
  indexed scale, the chart stays on it: every line starts at 100. **An earlier period of …** in its footer draws the
  symbol's own past over the chart (next).

### An earlier period over the chart

![AAPL's 2025 over its 2026: a pink line from the first session of the year, dashed past the last bar, and its legend row](img/period.png)

Is this year going like the last one? Draw an earlier period of the same symbol over its chart (WV2), up to two of them.

- **Open it:** `+` in the toolbar, then **An earlier period of AAPL…** at the foot of the search; or **Draw an earlier period
  over the chart…** in the command palette; or **Draw A over B** under the [cursors](#data-window), with no dialog.
- **Period:** a year (drawn from 1 January of the chart's last year), **Cursors** when both stand on the chart (the earlier one over
  the later), or **Exact dates:** the **First day**, the **Last day** (optional: without one it ends where it is drawn from) and
  the day it is **Drawn from**. **Draw the period** draws it. On minute bars only the years the chart can load are in the list; with none it
  opens on last month over this one.
- **How the two are laid:** by trading session. Its first bar stands on the first bar from that day on, its second on the next, and
  so on; a day the market was closed is no gap. On minute bars a half day has fewer bars, so after one the hour drifts.
- **Its height** is scaled, so that it starts at the close of the bar it is drawn from, and the distance between the two lines is the
  difference in what they made since. A point on it is not a price the symbol traded at.
- **Its row** under the legend, at the bar under the crosshair: the real date of the old bar drawn there, its change since the
  period began, and **now**, the chart's own change since the same start. A dash where the period has no bar.
- **Past the chart's last bar** it goes on, dashed: what came next that time. It says nothing about what comes next now. In a [bar
  replay](#bar-replay) the period, like the chart, has no bar after the replay's.
- **Older bars** load by themselves until its first day is in, up to 100,000 bars: about a year of 1-minute bars, five of 5-minute ones.
  Past that its row says **too far back for this interval**: take a longer one. ADJ, ETH and the line source are the chart's.
- It stays with the chart and its [layout](#layouts), on another symbol and interval too. The cross on its row (**Remove the period
  2025**) takes it off.

### A Tel Aviv security from Yahoo

A Tel Aviv share or ETF that is not in the universe (one you hold, for the portfolio) is found by Yahoo's search
and added (XY11b). The dialog opens from **Find a Tel Aviv security…** in the symbol search's footer.

- **The search box** takes an English name or ticker as Yahoo has it (`Elbit`, `Harel Sal`, `KSM-F74.TA`). A TASE
  security number and Hebrew find nothing on Yahoo.
- **Search Yahoo** asks Yahoo once: typing alone sends nothing. The list keeps Tel Aviv shares and ETFs only (not
  indices, not other exchanges). A result already in the universe says **In the universe**, and its card offers
  **Open** instead of Add.
- **A result** opens its card, read from Yahoo:
  - The name and the daily bars, first to last.
  - The unit: Yahoo's agorot, shown in shekels. The decimals come from the prices: 2 for whole agorot, 4 for a
    bond fund that trades in hundredths of an agora.
  - The open days with no price: no bar, none carried over (the Data quality tab counts them the same way).
  - The bars dropped: a bar whose open lies outside its high-low range is dropped, as for every symbol. On Yahoo it
    is a fund's base price, or an open it repeats for weeks (44 of Elbit's days in 2005).

  A security Yahoo quotes in shekels rather than agorot is refused: its prices would read a hundred times too
  small.
- **Also add it to the watchlist** picks the list it joins (the shown one at first), or **None**.
- **Add** adds it to the universe's **Added** group and opens it on the chart. Undo in the message takes it out of
  the watchlist and the universe again and puts the chart back on the symbol it showed. If the watchlist could not
  be saved (changed in another window), the message says so and the symbol stays added, with Undo.

An added symbol works wherever a symbol is typed: the chart, a watchlist, an alert, a backtest, a paper agent. The
backfill downloads its history. It does not join the runs over the whole universe (the screener's universe,
Relations, Ranking, the benchmark's options, the Default list), so no result you had changes.

It is kept in `app.db`, in the daily backup. **Remove** (in the symbol search's footer, on an added symbol) is
refused while it is open on the chart (or compared there), and while a watchlist, an alert, its drawings, a
paper agent, a pair or a shuffled copy uses it; the message says which. Undo
adds it again, read from Yahoo once more. Without a network (`OFFLINE=1`) the search reads recorded answers only.

![The card of a Tel Aviv share found on Yahoo](img/tase-search.png)

### Intervals

- **Minute intervals** (`min ▾`): 1, 2, 5, 10, 15, 30 and 90 minutes. The hint (`~30 days`, `~60 days`) is how far
  back Yahoo keeps those bars; older ones exist where Alpaca serves them (from 2016) or where the collector stored
  them.
  - **Seconds** (1s, 5s, 10s, 15s, 30s) head the menu when the symbol has them: with Alpaca keys, for US stocks and
    ETFs (built from the SIP's trades) and for coins (from their quotes' midpoints).
  - The button shows and presses the minute or second interval in use. It is disabled during a bar replay, and on
    a synthetic symbol, whose finest bars are 1h (but a pair, which has its legs' minute bars).
- **1 hour, 4 hours, 1 day, 1 week, 1 month** (`1h 4h D W M`): the one in use is pressed (on a minute or second
  interval, the minute menu is). They are locked during a bar replay. Picking one clears the bottom bar's range button.
- **From the keyboard:** a comma (`,`) on the chart opens a small field, **Interval of the chart**: type `15`, `4h`, `D`, `W`
  or `M`, then `Enter`. A number alone is minutes (`60` is 1h, `240` is 4h) and `30s` is seconds; after a number the case
  of an m counts: `1m` is a minute, `1M` a month. An interval that does not exist, or that the symbol has no bars of, is
  said under the field. Digits typed on the chart still open the symbol search.
- A symbol that has no bars at the chosen interval falls back: a synthetic symbol on minutes to 1h, a symbol
  without seconds to 1m.

### Chart type

- **Chart type** menu: **Candles**, **Hollow candles**, **Bars**, **Line** (its source, the close by default),
  **Area** (the same, filled),
  **Heikin Ashi** (bars averaged by the backend, so their open and close are not the traded prices; the live
  price does not move the last Heikin Ashi bar) and **Baseline** (the line source above or below the first bar on
  screen, in the up and down colours; the level moves as you scroll).
- **Source: Open**, **Source: High**, **Source: Low**, **Source: Close** (the same menu, under a line): the field of
  each bar a Line, Area or Baseline chart draws, and the compared symbols with it ("the highs of AAPL and MSFT": Line, Source:
  High, and Compare MSFT). Picked on candles or bars, the chart turns into a Line. Saved with the chart and the
  layout. For a field as a line over the candles, add the **Price** indicator (Source: any field or an average).

### Indicators and market structure

- **Indicators** (`/` on the chart): the indicators dialog, to add, star and learn an indicator
  ([The indicators dialog](learn:guide-indicators-and-analysis#the-indicators-dialog)).
- **Structure** menu, overlays that need no settings:
  - **Gaps:** shaded zones from a gap's bar to the bar that filled it, or to the right edge while it is open; gaps
    of 1 % and more by default (the Gaps tab changes the size).
  - **Forecast (next bars):** a fan of the 50, 80 and 95 % intervals of the close over the next 5 bars; a click
    inside the fan opens the Forecast tab.
  - **Previous day / week / month high, low, close** and **Pivot points high/low**: ordinary indicators (Previous
    Period High/Low/Close, Pivot Points High/Low), added and removed by the tick, saved with the chart's
    indicators.
  - **Volume profile: visible range:** how much volume traded at each price over the bars on screen, a histogram
    against the right edge in 24 rows, green for up bars and red for down, with the point of control (the row
    with the most volume) as a line and the 70 % value area darker. It follows every scroll and zoom.
  - **Volume profile: each session (intraday):** the same profile for each trading day on an intraday chart, drawn
    over its own day (nothing on a daily interval). Both are built from the chart's own bars, each bar's volume
    spread evenly over its high–low ([Volume profile](learn:volume-profile)); the **Volume profile** drawing tool
    gives one over a range you pick.
  - Gaps, Forecast and the two volume profiles are saved in this browser for every chart; the others with the
    layout.

### Alerts

- **Alert** (`Alt+A`): **Create alert on** the active chart's symbol, or on any symbol from [its
  menu](#the-symbol-menu).
  - **Watch:** **Price**, or any output of an indicator on the chart (not on a second interval; only for the chart's
    own symbol), or one of the clock's kinds (below).
  - **Condition**, for a price: **Crossing**, **Crossing up**, **Crossing down**; for an indicator: crosses above or
    below, greater than, less than, **Against** a value, the close or another indicator.
  - **Level:** the price to cross, prefilled with the last price (once the bars are there, unless you typed one).
  - **Trigger:** **Only once** (the alert pauses after it fires) or **Every time** (a price alert fires at most once
    a minute; a time, the bell or a % move once a day, **Every day**). A price alert can also **Re-arm when the
    price is back**: after it fires it waits until the price is back across the level by the re-arm distance
    (0.2 % at first, [Settings › Day trading](learn:guide-settings#day-trading)), so a price hovering on the level
    rings once. The distance is a share of the level: a spread's level of exactly 0 re-arms once the price is back
    across zero.
  - **Only on (exchange date, optional):** the alert is watched that day only. After it, the alert shows
    **Expired** (paused) and is deleted 7 days later. The date is typed or picked as Settings › Dates & time
    writes dates.
  - The clock's kinds (DT7, [learn page](learn:plan-alerts)):
    - **Time of day:** **At (exchange clock)** HH:MM, on trading days only (a coin: every UTC day). **Before the
      close** (ticked for a time after 15:00) keeps a time after an early close at its distance to the close (15:55
      rings at 12:55); without it such a time rings at the close.
    - **Opening bell:** **Minutes after the open** of a NYSE session (US stocks and ETFs).
    - **% move from yesterday's close:** **Direction** (**Either way**, **Up**, **Down**) and **Move %** (3 % at
      first), from the last daily close before today; at most once a day.
    - **ORB trigger:** **Side** (long: a 5m close above the opening range; short: below it), once, on today's
      session (the next one once it has closed), with the [Scan](#scan)'s range and volume settings and the entry
      window's end.
  - **Correlation break in a watchlist** (QB5): **Watchlist** picks it; the alert rings when one of its stocks newly
    breaks its correlation with its sector ETF in Sectors › [Relations](learn:guide-research#relations)' run (after
    each close), the family's FDR over the watchlist's own stocks (a smaller family than the tab's, so a stock can ring
    while the tab says Below its range); each firing names the stock, which rings again only after a run
    finds it back inside. Its trigger starts at **Every** (Only once pauses it after the first stock); it needs a
    saved watchlist, and one deleted later leaves a note on the alert. Not dated; a click on it in **Your alerts**
    opens Sectors › Relations.
  - **On a drawing** (LP5, **Add alert** on a selected drawing or in the chart's right-click menu): **Watch** shows
    the drawing (**Trend line**, **Ray**, …), and the price is compared with its line as the chart draws it: in bars
    of this chart's interval (a night or a weekend is one bar) and in price, or in log price when the chart is on the
    log scale. **Edge** (a parallel channel): **Upper edge** or **Lower edge**, one alert each. **Condition**: a
    line's **Crossing**, **Crossing up** or **Crossing down**; a rectangle's **Entering**, **Exiting** or **Entering
    or exiting** its prices. **At bar close (…)**: only the closes of this interval's closed bars, not the live
    price. **Re-arm** works on lines (the distance is the line's level), not on rectangles. The note under the
    fields says where the line is on the last bar. The alert follows the drawing: moving it moves the level (and
    arms it afresh, so a move is not a crossing; a line that slopes through a still price is). A trend line, a
    channel and a rectangle are watched between their points only: past the end the alert shows **Expired** with the
    end's date, and before the first point it waits. A deleted drawing pauses its alert with the reason; the row's
    title names the drawing (**Trend line, AAPL 1D: crossing up**).

    ![Create alert on a trend line: Watch shows the trend line, Condition, At bar close and where the line is on the last bar](img/drawing-alert.png)

  - A time missed while ChartLab was closed rings when it starts, marked late with its own time, on the same day
    only. An alert whose condition already holds when it is created (a time already past, a move already made, a
    price already beyond the level, an ORB already triggered) stays silent that day, and the message says why.
  - **Send to Telegram** (NT1): starts from the kind's Telegram channel in
    [Settings › Notifications](learn:guide-settings#notifications); changed, it is this alert's own and no longer
    follows the kind's. Alert my plan's three follow the **Alert my plan** row.
  - **Create alert** saves it; **Cancel** and **Close** drop it. What is missing or wrong is written beside the
    field's name, and the keyboard goes there.
- **On the chart** (QW3): each active price alert of the charted symbol is a dashed line with a bell, its level on the
  price axis, on every chart of the symbol.

  ![An alert's line on the chart, dashed, with its bell and its level on the price axis](img/alert-line.png)

  - **Create alert at** a price: the first line of a right-click on the chart opens the form with that level.
  - **Drag the line** on the active chart to move the level, by the symbol's tick. It is saved when you let go, with
    **Undo** in the message; **Esc** before that puts it back, and a slip of a few pixels moves nothing. The alert keeps
    its history, and is armed afresh: the move itself is not a crossing. One that fired while you held it is not
    armed again: resume it in the Alerts tab. A drawing under the pointer is taken first,
    and **Lock all drawings** locks the lines too.
  - **Right-click the line:** **Edit alert at** (the form with the alert's own values, saved by **Save alert**),
    **Pause alert at** and **Delete alert at**, each with **Undo**.
  - **Alert my plan**'s stop and target have a line too; their level is the plan's, so they are paused or deleted
    there, not moved.
  - No line: a paused or fired alert, one without a price level (a time, a % move, an indicator, a watcher) or one on
    a drawing, which has its own. The lines are hidden in Bar Replay and left out of the chart's picture; Settings ›
    Chart › **Alert lines** turns them off.
- **The Alerts tab** (sidebar): **Create alert** again; **Allow browser notifications** while the browser has not
  been asked; **Your alerts**, each with Pause or Resume and Delete (with Undo), and a click charts its symbol, its
  date, **Expired**, **Waiting for the price back** (re-arm) and why it is silent today; **Delete expired** while
  any is; the symbols over the stream's 30, whose price is read every 15 seconds; the log of firings (a late ring
  with its time) with **Download CSV** (the log as a [CSV file](#csv-files)) and **Clear log**.
- **How an alert fires:** the backend checks alerts while the app runs, never on past bars:
  - a price alert on the live trade of a streamed US stock in the regular session, otherwise on the newest 1m
    close every 15 seconds;
  - a drawing alert like a price alert, or at a bar's close like an indicator alert;
  - an indicator alert on closed bars of the chart's interval, once a minute. Bars that closed while the app was
    off are checked when it starts, and fire once with a count. An indicator with its own **Interval** (a daily
    EMA on a 1h chart) is watched as the chart draws it: its value changes only once its longer bar has closed.
- **The notification:** the page asks every 5 seconds. A firing shows a message in the app, its sound, and a browser
  notification when the tab is hidden and notifications are allowed, each as its kind's channels in
  [Settings › Notifications](learn:guide-settings#notifications) say. Up to 100 alerts: the message says how many
  to delete (or to delete the expired ones).
- **Telegram** (NT1): with the bot set up (`.\scripts\telegram-setup.ps1`), each check's firings go to your phone
  as one message: the symbol, what was met, the price and its time, and how late. The backend sends them, so they
  also go while the page is closed, as long as the backend runs: Settings › Agents' **Background always** keeps a
  hidden one running from the Windows sign-in. A message not sent (no network, Telegram refusing) waits and is
  tried again, in order, until it is stale; after a restart nothing is sent twice.
- **What it does not do:** it does not run when the backend is not running, it sends nothing outside this computer
  but the Telegram messages you set up, and it places no order.

### Watchers

A watcher (NT2, ADR 0165) is the screener's rule on each closed bar of a symbol, a watchlist or a universe: it
tells you when a symbol starts to meet it. A matched rule, not advice; paper only.

![Create watcher with the Moving averages lined up template: the name, the template, the symbols, the bars and the rows of its AND group](img/watcher.png)

- **The Alerts tab › Watchers:** **Create watcher**; **Open the board** (the [Watch board](#the-watch-board));
  **Your watchers**, each with what it watches and on which bars
  (**watchlist Tech · 1D bars**), its [Logic analyzer](#the-logic-analyzer), its
  [Phase plane](learn:guide-indicators-and-analysis#phase-plane), its
  [Schematic](learn:guide-indicators-and-analysis#schematic), **Edit a copy**, Pause or Resume and Delete (with Undo), and its note
  (symbols without bars, a check that waits). Its firings are in the same log as the alerts'.
- **Edit a copy:** a watcher's rule does not change once it is made, since its log and its follow-ups' results are of
  that rule. This opens the form below with its whole rule and settings, under a new name; **Create watcher** saves a new
  one, and the check box **Pause** (on) pauses the original, so that only the copy rings. The symbols it paused or muted on
  the [Watch board](#the-watch-board) stay so in the copy while it watches the same symbols, and the form names them.
- **Create watcher:**
  - **Name** (the template's when left empty) and **Template**: **Your own rule**, or one on daily bars (a [state
    machine](#state-machines) has its own three):
    **Moving averages lined up** (SMA or EMA 20 > 50 > 200, each above its value 5 bars ago), **Golden cross** (SMA 50
    crosses above SMA 200), **New 52-week high on heavy volume** (the bar's high, a 1-bar Donchian top, above the 252
    bars' top before it, with RVOL 20 > 2), **Keltner squeeze releasing** (Keltner's squeeze, Bollinger 20 × 2
    inside Keltner 20 × 1.5, ending). A template fills the groups, which stay editable.
  - **Watch:** **This symbol** (the chart's), **The trading universe**, **The research universe (nightly)** or
    **Watchlist: …**. **Bars:** 1m to 1M (1D for the research universe); **Extended hours** on 1m to 30m.
  - The groups and rows as in the [screener](#the-screener), the gates and **stays true until** too. The fields are a
    daily bar's, so on other bars only
    **Price** (the bar's close) is offered with the indicators; OBV and Anchored VWAP (they read the whole history),
    Pivots (confirmed bars later) and, on daily bars, VWAP, Opening range and Order flow are not.
  - **Held for (bars)** (LK7): 1 fires on the first bar where the rule is true; 5 on the fifth bar in a row. A bar
    where it is false starts the count again, and one such bar does not re-arm the watcher (that takes **Re-arm after
    (bars)**), so a long state with a gap in it is one message; with **Every time it turns true** it is one more each time
    the rule held again. Not for a Python strategy.
  - **Fire:** **When it turns true, re-arming** (again once the rule was false **Re-arm after (bars)** bars in a row,
    3 at first from Settings) or **Every time it turns true**; **Cooldown (bars)**: no firing for so many bars after
    one. **Send to Telegram** starts from the **Watcher** row of Settings › Notifications' channels.
  - **Rule:** **Conditions and expressions** (the groups below, rows with [expressions](#expressions) too), **A state
    machine** ([below](#state-machines); it has no **Held for**, **Fire** or **Cooldown**) or **A Python strategy**: **Strategy file** (a file of `strategies/` that loads), **Fires on** (**Its long entry**, **Its
    short entry** or **Either entry**; both on one bar make two lines of one message, `long entry rule met`) and the
    file's parameters. A file is checked against later bars when the watcher is saved and again when the file
    changes; it reads `SPEC["lookback"]` bars (5,000 without it). A file that fails, or runs longer than 5 s on one
    symbol, pauses its watcher with the error as its note; the other alerts go on.
  - **Create watcher** saves it; **Cancel** and **Close** drop it.
- **Watch this screen** (the screener's header) opens Create watcher on the screen's groups and source.
- **How it fires:** on each bar that closes, never on history. A new or resumed watcher takes the bars so far without
  firing; then each symbol fires when its rule turns true (from false, or from the start), once a bar, with the bars
  where it turned true unchecked counted ("after 2 earlier bars"). A bar where the rule cannot be decided (an
  indicator still warming up) neither fires nor counts as false. A bar that closed while ChartLab was off fires once
  when it starts, marked late; a gap longer than a check reads (500 bars past the rule's warm-up) takes the state
  without firing, and the note says so. Each check reads only the newest bars a rule needs (20 times its longest
  look-back, 500 to 5,000), so an indicator gives the value it has on the whole history.
- **The message** names the rule's values on that bar (`Golden cross: SMA 50 231.40 crosses above SMA 200 228.10`),
  the price in the symbol's tick. Each check's firings go to Telegram as one message, the first ones listed and "…
  and N more in ChartLab"; the log keeps the newest firings (Settings › Day trading › Alert checks' **Firings kept in the history**).
- **The limit:** a watcher over a watchlist or the trading universe counts one pair per symbol. A save that would
  pass Settings › Notifications' **Watcher × symbol pairs** (1,000) is refused; a watchlist that grows past it later
  checks its first symbols, and the note says so.
- **The research universe (nightly):** daily bars only. Checked once after each NYSE session, from **Research check
  at** (06:00, in Settings › Dates & time's zone), once 95% of its members have the session's bar (the backfill
  queue reads them again after each close); a member still without it is left out that night and counted. It needs
  [Sectors › Universe › Load](learn:guide-research#universe), and it is not counted in the limit. At 06:00 the
  default quiet hours are still on, so its firings reach Telegram in the 07:00 summary.
- **How soon:** watchers are checked as often as indicator alerts (Settings › Day trading › Alert checks' **Indicator check
  every**, 60 s).
  A bar is read from the cache, refreshed after **Minute bars cached** (60 s) for 1m and 5m: from Alpaca a minute bar
  is seen within about two minutes of its close. From Yahoo alone, add Yahoo's own delay (its minute bars come a
  minute or more late) and its pace (about two symbols a second, so 100 symbols' minute bars take near a minute to
  refresh).

### State machines

A rule of rows says what is true now. A state machine (LK14, ADR 0240) follows a story: it broke out, then came back to
the level it broke, then went on. Each part is a **state** with a name, and the watcher tells you when a symbol enters
one of those you mark.

![A state machine in Create watcher: its states as boxes with the arrows between them and how often each row moved it, and under the drawing the fields of the Breakout state, which is picked](img/watcher-machine.png)

- **Write one:** Create watcher › **Rule** › **A state machine**. Start from a **Template**: **Breakout, pullback,
  continuation**; **Squeeze, release, confirmation**; **Oversold, steadying, recovery**.
- **The drawing** (LK15) has a box for each state. In it are its rows in the order they are read, its time limit (the
  clock) and what it remembers; a bell marks a state that rings. An arrow leads from a row to the state it goes to, dashed
  from a time limit. **Cancel** has a box of its own.
- **Click a line** and its fields open under the drawing, with the cursor in them: only the picked state's are there.
  **Add a row** in a box adds one to that state, **Add a state** a state.
- **Pull an arrow:** the small circle at a row's right end is the arrow's end. Pull it to another state and the row goes
  there; pull the circle of **Add a row** for a new row that goes there. An amber circle has no arrow: its state was removed. **go to**
  in the fields does the same, with the keyboard too.
- **The number beside a row** is how many times it moved the machine on the chart's symbol, over the closed bars ChartLab
  has of it (the newest 200,000), counted again a moment after each change. **0** is a row that never did. The line under
  the drawing tells more of the picked one (**148 of the 163 times it left Breakout**), or why there are no counts yet
  (**Idle, row 1 is empty**). In a [bar replay](#bar-replay) nothing after its bar is counted.
- **How often each state was reached, and what followed** opens the counts as a table, and measures what the price did
  after each state: see [Schematic](learn:guide-indicators-and-analysis#schematic).
- **Idle** is where the machine waits. Its rows are the start: **When** an [expression](#expressions) is true, **go to** a
  state. Once it is on its way the start is not read again.
- **A state** (**Add a state**, up to 8, besides Idle) has:
  - its **name**, which the message and the board show, and **Ring on entering**: the watcher fires when the machine
    enters it. Mark at least one;
  - its rows (**Add row**), read in their order: the first that is true moves the machine. A cancel of this state alone is
    a row that goes to **Idle**; a row that goes back to an earlier state is allowed;
  - its time limit, **After … bars at the most, go to**: 20 bars at first, up to 250. A row that is true on that last
    bar comes first;
  - **Remember a value** (up to 4): a name and an expression, taken on the bar the state is entered. `level` =
    `highest(high, 20)` is read afterwards as `@level`.
- **Cancel,** optional, is one condition for the whole machine: true in any state but Idle, it goes back to Idle, before the
  state's own rows are read.
- **What a condition may read:** the usual language, and with an `@` what is remembered: the names you gave in this state and
  on the way to it, and what every state has by itself: `@entry_close`, `@entry_high`, `@entry_low` (the bar it was entered
  on), `@high_since` and `@low_since` (from that bar on). A value is taken from what was remembered *before* the step, so
  in the next state's **Remember a value**, `@high_since` is the high of the state that is left. The start reads none of
  them. In the full editor they are among the suggestions and in an input's list. Going back to Idle forgets them.
- **One step a bar:** on each closed bar the cancel is read, then the rows, then the time limit, and only the first that
  applies happens. So a story of three states takes three bars at least.
- **When it is saved** it is checked: a state that nothing goes to, time limits that never lead back to Idle, or a `@name`
  that some way to the state has not set is refused, with the state's name.
- **The message** names the state, the way to it and the values with a name:
  `Continuation (Idle → Breakout → Pullback → Continuation); level 101.50; top 104.20`.
- **Not known yet** on the [Watch board](#the-watch-board): the machine's state depends on what came before the bars that
  were read, and ChartLab does not guess it. It follows every state the machine could be in, and from the first bar on which
  they have all come together, in Idle or in one state entered on the same bar, the state is known, and only then can it
  fire. When the bars of a check do not tell it, a new machine is read once over the whole history (up to 20,000 bars). One whose
  start is true on every bar may still never be known: write a start that happens, a crossing or a new high.
- **After a split or a dividend** the remembered prices are worked out again from their bars.
- **Once it is saved,** the [Schematic](learn:guide-indicators-and-analysis#schematic) tab shows its drawing with the state it is
  in, and the [Logic analyzer](#the-logic-analyzer) its states as a lane under the chart. The Phase plane shows two of a rule's
  numbers, so it is off for a state machine.

### Follow-ups

A follow-up (NT4, ADR 0167) answers "was the alert right?": each firing of a watcher, and of a price or indicator
alert given a plan, opens a **shadow trade** on paper, one unit, played on the bars after it. Paper only: no broker,
no account, no order; a record of what fired, not advice.

![The Alerts tab's Follow-ups: an open trade with its entry, now, gross and net, the benchmark and its range, and a watcher's record with its intervals](img/follow-ups.png)

- **The plan** (**Follow-up** in Create watcher and, for a price or indicator alert, in Create alert): **Shadow
  trade** is **Settings' plan** (a watcher only: Settings › Notifications' default, 10 bars long, no stop or target),
  **Its own plan** or **None** (an alert has none unless given one). Its own plan has **Side** (long or short; a
  strategy watcher takes its side from the entry that fired), **Horizon** and **Counted in** (**Bars** or
  **Sessions**), **Benchmark** (empty: the market's, Settings), **Stop** and **Target** (**None**, **% of the entry**
  or **ATR multiples**, ATR 14 at the entry, with a **distance**), and for a watcher with rows or a state machine an **Exit condition**:
  **None**, **When the rule turns false** (a state machine: **When it is in no state that rings**) or **An expression turns
  true** with its **Exit expression** (a strategy exits on its file's `long_exit`/`short_exit`).
- **Entry:** the first price after the firing: the next bar's open (a price alert: the next trade), never the close
  of the bar that fired. One trade at a time per alert and symbol: a firing while one is open is counted, not traded.
- **Exit:** whichever comes first of the stop, the target, the horizon (its last bar's close) and the exit condition
  (the next bar's open), by the backtester's fills: a gap through the stop fills at the open, and a bar that touches
  both takes the stop.
- **Costs:** Settings › Backtests' commission and slippage on each side, and half the spread: Alpaca's measured one
  where it exists (intraday bars, in the regular hours), else Settings' assumption, which the trade shows. Returns in
  % gross and net, and in R when it has a stop; a unit's money amount only with Settings' **Money amounts in
  messages**. Bars are unadjusted: a split is followed by its ratio and a dividend is added as a payout.
- **Check-ins:** to Telegram through the same outbox as the alerts (quiet hours, the day's limit), at Settings'
  delays counted in trading time from the firing (1h, 1d, 1w at first), and one at the exit: `AAPL, Moving averages
  lined up, fired 14/12 10:31: entry 231.20; now 236.10, +2.12% gross, +2.02% net; SPY +0.40% over the same time;
  best +3.01%, worst −0.82%; stop not hit`. The research universe's trades send only the exit line.
- **The Alerts tab › Follow-ups:** **Open** (waiting for the next bar, or open: the entry, now, gross and net, the
  benchmark, best and worst, the stop and target, the spread assumed), **Closed** (how it ended) and **Records**:
  each alert's closed trades, the mean net return with its bootstrap interval, the share won and the target first
  with their Wilson intervals, the mean R, against buy-and-hold over the same windows and against the random bar
  (DT1's: entries at random bars with the same exits). Under Settings' fewest trades (20) a record says **Too few**.
  A watcher made by Sectors › [Events](learn:guide-research#events)' **Watch this** shows its study too: the study's
  mean net at the plan's horizon with its interval, and **The edge may have decayed** once the record has its fewest
  trades and its interval of the mean misses the study's. **Download CSV** saves the trades and the records (the study's
  columns with them).
- **I took it** (an open trade): DT13's decision ([Journal](learn:guide-indicators-and-analysis#journal)), prefilled with the trade's entry,
  stop and target in today's units: type **Your P(target before stop), %** (and **Units taken**, a **Note**), then
  **Record as entered**; the decision goes to the journal, linked to the trade. **Cancel** closes it.
- **Faults:** a trade that cannot be played (no bars, a symbol gone) shows why as its note; the alerts go on.

### Expressions

An expression (NT3, ADR 0166) is your own mathematics over prices, volume, indicators and time, written as one
line: `sma(20) > sma(50) and sma(50) > sma(200) and rising(sma(20), 5) and rising(sma(50), 5) and rising(sma(200),
5)`. It is used in the rows of the [screener](#the-screener) and of [watchers](#watchers), and on the chart as an
indicator. ChartLab reads it with its own small grammar into a closed list of operations; nothing you type is run as
code.

- **What it reads:** `open`, `high`, `low`, `close`, `volume`, `hl2`, `hlc3`, `ohlc4`, `hlcc4`; any indicator by its
  id with its parameters in order or by name (`sma(20)` is `sma(close, 20)`, `ma(20, ma_type="ema")`), an output after
  a dot (`bb(20, 2).upper`; an indicator with several outputs needs one); numbers; and time: `hour` and `minute`
  (intraday bars only), `weekday` (1 = Monday) and `month` on any bars, `days_to("holiday")` and
  `days_to("early_close")` (calendar days to the next one on the symbol's exchange).
- **Operations:** `+ - * / **`, `<`, `<=`, `>`, `>=`, `==`, `!=`, `and`, `or`, `not`, and the functions `lag(x, k)`,
  `change(x, k)`, `pct(x, k)`, `mean(x, n)`, `std(x, n)` (population), `zscore(x, n)`, `highest(x, n)`, `lowest(x,
  n)`, `slope(x, n)`, `abs`, `min`, `max`, `log`, `sqrt`, `rising(x, n)` (x above its value n bars ago), `falling(x,
  n)`, `cross_above(a, b)`, `cross_below(a, b)`, `sign`, `clip(x, lo, hi)`, `if(c, a, b)` (a where c is true, else b)
  and `percentile_rank(x, n)` (the percent of the n values before that are at most this one). A value at a bar reads only that bar and the ones before; it is
  empty (undecided) while what it reads warms up.
- **Time and order (LK6):**
  - `a then b within 5`: b is true now, and a was true on one of the 5 bars before it (not on the same bar). Steps
    chain: `rsi(14) < 30 then cross_above(close, sma(20)) within 5 then close > sma(50) within 20`. To add `and` or
    `or` after it, put the sequence in parentheses.
  - `within(c, n)`: c was true at least once in the last n bars, this one included.
  - `count(c, n)`: on how many of the last n bars c was true.
  - `bars_since(c)`: how many bars ago c was last true (0 is now), looking back 100 bars, or n with
    `bars_since(c, n)`; empty when it was not true there. Write the comparison inside the expression
    (`bars_since(c) > 50`, with **is true**): it is then decided even when c was not true in those 100 bars. A number
    larger than how far it looks (`bars_since(c) > 150`) needs `bars_since(c, 200)`. Anywhere else (two `bars_since`
    compared with each other, or one inside `min` or a sum) it stays empty, and a watcher does not re-arm on empty
    bars: use `within(c, n)` or `not within(c, n)` there.
- **Gates and memory (LK7):**
  - `at_least(2, rsi(14) < 30, close > sma(200), rising(volume, 3))`: two or more of these hold (2 to 20 conditions).
  - `score(rsi(14) < 30, 2, close > sma(200), 1, rising(volume, 3), 0.5)`: a number, the weights of the conditions that
    hold (1 to 20 pairs of condition and weight). Compare it for a rule (`score(...) >= 2.5`) or draw it as a line.
  - `schmitt(rsi(14), 30, 35)`: true once RSI is under 30, until it is over 35; `schmitt(rsi(14), 70, 65)`: true once it
    is over 70, until it is under 65. It looks back 100 bars, or n with a fourth number.
  - `held(close > sma(50), 5)`: true on each of the last 5 bars.
- **Memory and events (LK11):** each looks back 100 bars, or n with one more number (up to 250), and is empty when its
  event is further.
  - `latch(close > lag(highest(high, 20), 1), close < sma(20))`: true from the breakout until the close is under its
    SMA 20. On a bar with both, the second (the reset) wins; end it with `"set"` for the first, or `"toggle"` to turn
    the state over.
  - `toggle(c, reset)`: turns over every time c is true, and is false again on reset.
  - `value_when(c, x)`: x on the last bar where c was true. `highest_since(c, x)`, `lowest_since(c, x)`: the largest
    and the smallest x since: `close < 0.95 * highest_since(rose(close > sma(50)), high)` is 5% under the high since
    the close went over its SMA 50.
  - `count_since(c, reset)`: on how many bars after the last reset c was true.
  - `rose(c)`, `fell(c)`: c turned true, or false, on this bar.
  - `a then b within 3 to 10`: b now, and a 3 to 10 bars before it. `a then b within 10 while c`: and c true on every
    bar from a's to b's.
- **Limits:** 500 characters, 20 levels of nesting, 200 parts, and a window of 250 bars along any one path (the
  windows inside one another add up). A mistake is shown under the field with its column and what is allowed there.
- **In a row:** pick **an expression** in a row's left menu. With **is true** the row is the expression alone
  (true, false, or undecided as any row); with an operator it is a number compared like any other side
  (`mean(rsi(14), 50) > 60`). The field is checked as you type; the pen button opens the full editor.
- **The full editor (Expression):** a wide field whose **Suggestions** complete the word you type (Tab takes the
  first): the functions, the names, the indicators and your saved expressions. **Saved expressions:** **Insert
  $name**, **Delete** (pressed twice); **Save as** and **Save expression** keep this text under a name.
  **Use expression** puts it in the field; **Cancel** and Esc leave the field as it was. Under the text its gates and
  wires are drawn as you type, with their values on the last bar of the chart's symbol: the part at the caret is marked in
  the drawing, and a click on a block marks its text ([Schematic](learn:guide-indicators-and-analysis#schematic)).
- **Change it as a drawing:** the drawing in the full editor can be edited, and the text follows.

![The full editor: a text, and under it its drawing with an AND gate that has one empty input, a dashed ring, and the marked block's own line with its operator and its two inputs](img/schematic-editing.png)

  - **Add a block:** click an empty input (a dashed ring) or a wire. The list has only what fits there. Search it by a
    name or in words (**crosses**, **average**), or type a number or a piece of text as it is. On a wire,
    **On this wire** puts the block before what is there (a `not`, a `held`), and **Instead** replaces it.
  - **Connect:** drag from the dot at a block's right to an input; the inputs that take it light up. A number goes only
    where a number is read, and a true/false only where a condition is.
  - **The marked block's line,** under the drawing: **Change to** another operator or function that takes the same (`<` to
    `>=`), its inputs, **Add input** and **Remove** on a gate, and its lengths and levels. A saved expression is one
    block; **Write it out** puts its parts in its place.
  - **Remove block,** or Delete: its input stays empty and what fed it stays as a loose part, to wire elsewhere.
    **Remove the loose parts** clears them.
  - **Until every input is filled** the text does not change, and **Use expression** takes the text above the drawing. While
    the text is wrong the drawing waits for it.
  - **Undo** and **Redo** (Ctrl+Z, Ctrl+Y) go over the typing and the drawing together.
  - **Keyboard:** the arrows move between the blocks, and Tab goes on to the marked block's line, where everything the
    mouse does can be done.
- **Saved expressions:** write `$trend` in another expression. A screen or a watcher stores the text written out
  when it is saved, so a later change to `trend` changes none of them; one that names itself, directly or through
  others, is refused.
- **On the chart:** **Expression** (its own pane) and **Expression (on price)** draw one line of an expression; true
  and false are drawn as 1 and 0. Its **Expression** input is checked as you type and set when you leave it (a saved
  name is written out). Its row's **Logic analyzer** button shows a true/false one in
  [lanes](#the-logic-analyzer), its **Phase plane** button shows two of its numbers against each other
  ([Phase plane](learn:guide-indicators-and-analysis#phase-plane)), and its **Schematic** button draws it as gates and
  wires ([Schematic](learn:guide-indicators-and-analysis#schematic)). See [Expression](learn:expression).

### The Logic analyzer

![The Logic analyzer under AAPL's daily chart: a line for the rule, its firings, two conditions as one bus, a group in a color of its own, and an expression opened into its three conditions](img/logic-analyzer.png)

The Logic analyzer (LK9) shows a rule as an electronic one shows signals: one lane per condition under the chart, high
where it is true, aligned to the bars. It answers why a watcher fired on a bar, or why it did not. It only reads:
nothing in the rule, its log or its messages changes.

- **Open it:** the lanes button on a row of the [Watch board](#the-watch-board) (on that symbol), on a watcher in
  Alerts › **Watchers**, or beside an **Expression** indicator's name on the chart. The chart goes to the watcher's symbol
  and bars (a watcher of several symbols keeps the chart's). One rule at a time; in a grid it is on the active chart.
  A Python strategy's watcher has no rows, so its button is off. **×** closes it; it is not kept after a reload.
- **The lanes:** the **Rule** first and stronger, under it its **Firings**, then each group and its rows. The line is
  high where the condition is true and low where it is false; a red band is undecided (an indicator warming up, a missing
  value); nothing means that the rule has no such bar. The bar still forming is faint and counts for nothing yet.
  Zoomed out, a true bar stays at least one pixel wide. Settings › Chart › **Logic analyzer lanes** draws a true run as a
  **Filled block** instead ([Chart](learn:guide-settings#chart)).
- **At the left,** each lane's **1**, **0** or **–** on the bar under the pointer (else the last bar), its condition, and
  its values there: the side that moves, or both, `Price > SMA 20 (20.06 / 20.83)`.
- **Fold and open:** a click on a group folds its rows; a click on an expression opens its `and`, `or`, `not`, `at_least` and
  `score` into their parts (`then`, `held` and `within` stay one lane). At most 12 lanes show at once: **+ 3 more lanes**
  says how many are left out, and a click shows the next ones under the rule's own (**Back to the first lanes** after
  the last). Folding a group makes room too.
- **Name and color a lane:** the colored square at its left (**Edit lane**) opens a small editor. **Name** (up to 40
  letters) replaces the condition here only: the Watch board, the log and Telegram keep its own words, which show when you
  point at the name. An empty name brings them back. **Color** draws the lane in a color of your own; a group's color is
  its conditions' too, unless one has its own; **Reset color** returns to the default (the rule blue, the rest green).
- **Several lanes as one bus:** in the editor, check the lanes to **Combine into a bus with**. The bus stands under the
  rule in their place: a cell for each value, crossing where it changes, its lanes side by side in the rule's order from
  the left. **Value as** writes it as **Bits** (`101`), **Hex** (`5`) or a **Count** (`2/3`, how many are true); an
  undecided lane is an `x`, and the cell is red. A value with no room ends in `+`, or shows when you zoom in. A click on the
  bus's name opens it to its lanes; its editor adds and removes lanes, and **Split the bus** takes it apart. A lane is in
  one bus; the rule's own is in none. A bus counts as one of the 12 lanes.
- Names, colors and buses are saved at once, with the settings, for each watcher and each expression. An expression has
  the same ones on every chart, and keeps them when you change only its numbers; written otherwise, it starts plain.
  Resetting the settings leaves them.
- **The firings:** **▲** is in the log. **△** would have fired by the watcher's own settings, and is not in the log: a bar
  from before the watcher was made, while it was paused, or another symbol. **×** is a bar where the rule became true
  and did not fire; point at it for the reason: **re-arm, 1 of 3 false bars in a row**, **bar 2 of 3 of the cooldown**, or **true
  on 2 of 3 bars in a row** (Held for). An expression has no log: its **△** is each bar where it became true.
- **Another symbol** on the chart: the same rule is computed on it, so its firings are **△** only. **Another
  interval:** the lanes give way to **It reads 1D bars; this chart shows 1W** and **Show 1D bars** (which ends a bar replay, since it locks the
  interval). When the chart is adjusted
  otherwise, or hides extended hours that the rule reads, the header says so with **Match its bars**.
- **A [state machine](#state-machines)** (LK15) has one lane: its states. A cell is one stay in a state, with the state's
  name; it starts anew when the machine enters the same state again, and is red where the state is not known yet.
  **▲** and **△** stand where it entered a state that rings. At the left is the state after the close of the bar under the
  pointer; on a bar still forming, the one the last closed bar left it in.
- In a [bar replay](#bar-replay) the lanes and firings stop at the replay's bar. A number has no lanes: compare it
  (`rsi(14) < 30`).
- **Find its firings** (the magnifier in its header, for a watcher) goes from one firing to the next:
  [Find a condition](#find-a-condition).

### Find a condition

![Find over AAPL's daily chart: rsi(14) < 30 became true 55 times, the chart is on the 47th and its bar is tinted](img/find.png)

Where did a condition become true, over the symbol's whole history? **Find** (WV1) answers with a count and takes the chart
to each one.

- **Open it:** `Ctrl+F` on the chart (on the other pages, and beside an open page of the guide, `Ctrl+F` stays the browser's),
  **Find a condition** in the chart's right-click menu, or **Find a condition on the chart…** in the command palette.
- **Condition to find:** an [expression](#expressions) that is true or false: `rsi(14) < 30`, `cross_over(ema(9), ema(21))`, or a
  saved one by its `$name`. It is checked as you type; the pencil opens the full editor. A number alone has to be compared
  with something.
- **What is one time:** the bar where the condition *became* true. Ten bars in a row under 30 are one, on the first of them, as an
  alert would count them. The bar still forming does not count.
- **Go through them:** `Enter` (**Next one**) and `Shift+Enter` (**Previous one**). The first press goes to the newest. **47 of 55 ·
  20/01/2025** says where you are; the bars are tinted, the current one stronger. It does not go round: at the first and
  the last its button is off. Older bars load by themselves.
- Another symbol or interval asks the same question again. `Esc` or **Close Find** closes it; the condition stays until a reload.
- **A watcher's firings:** with a watcher open in [the Logic analyzer](#the-logic-analyzer), choose **Firings of** it instead of
  **Expression** (its magnifier does this too): the bars it fired on or would have, by its own re-arm and cooldown. It
  reads its own bars, so the chart has to show the same interval.
- **In a grid** Find works on the active chart.
- In a [bar replay](#bar-replay) it knows only the bars up to the replay's: **2 of 2 so far**. Nothing in it says whether the condition comes
  later.

### Bar replay

- **Replay:** hides the bars after a starting point, to practise reading the chart without seeing what came next.
  The first click asks for a start:
  - click a bar on the chart; or **Start date: none**, a calendar of the days that have bars; **Go to the last
    bar**; **Start at a random bar** (at least 50 bars from either end);
  - **Exit replay** (or **Replay** again) ends it.
- Once started: Play and Pause, **Next bar** (`Shift+→`), the speed (0.5 to 10 bars a second), the date at the
  cursor, and the Practice controls (the Strategies chapter).
- **Run until a condition** (the flag, WV1) opens [Find](#find-a-condition) over the chart. While it is open:
  - **Pause Play there** (on by default): Play runs at its speed and pauses on the bar where the condition becomes true.
    Play again goes on to the next. If it never does, the replay reaches the latest bar.
  - **Run to the next one** goes straight to that bar. If there is none before the latest bar, it says so and stays.
    It is not there during a practice, which moves bar by bar.
- Every chart's watermark reads **REPLAY** and the date of the last bar it shows, in place of the symbol: with the
  watermark setting off and on a grid's small charts too, sized to fit the chart.
- Indicators are computed only on the bars shown, so nothing leaks from the future. The other charts of the grid
  show only the bars that closed by then.
- While replaying, the intervals, the minute menu, the range buttons and the grid are locked, and the keys that go
  through the watchlist are off; changing the symbol ends the replay. A replay is not saved.

### Undo and redo

- **Undo** (`Ctrl+Z`) and **Redo** (`Ctrl+Y` or `Ctrl+Shift+Z`): the symbol, the interval, the indicators (added,
  removed, their settings, shown or hidden) and the drawings. Not the chart type, the scales or the settings.
  - Changes to the indicators, or to the drawings, within 0.6 s are one step, and so is a run of symbols you went
    through [from the keyboard](#the-watchlist); up to 100 steps per chart.
  - The history is in memory only, and opening a layout clears it.

### Several charts

![Four charts, with the crosshair and the time range in sync](img/several-charts.png)

- **Chart grid** menu (at the bar's right end, after the API dot): **One chart**, **Two charts side by side**, **Two charts stacked**, **Four charts**. A chart
  shown for the first time takes the active chart's symbol and the rest from the default chart (Settings ›
  Chart; without one, the active chart's interval and type, without its indicators); a chart a smaller grid hides
  keeps its state.
- **Sync symbol**, **Sync interval** (off at first): the other charts take the active chart's symbol or interval,
  now and on every change.
- **Sync crosshair**, **Sync time range** (on at first): the other charts show the crosshair's time as a vertical
  line, and follow a scroll or a zoom.
- **The active chart** has the outlined frame. A click in a chart, or `Alt+1` to `Alt+4`, makes it active; the
  toolbar, the sidebar, the shortcuts, undo and replay act on it. [A symbol's menu](#the-symbol-menu) puts it in any of
  the charts, or beside the only one.
- **Resize the chart columns** and **Resize the chart rows:** drag the line between the charts (or `←` `→`, `↑` `↓`
  on it) to give one chart more room, from a quarter to three quarters of the grid; a double-click puts it back at
  Settings › Chart's split (half at first). The split is remembered.
- **A small chart** of a grid (narrower than 600 px or lower than 420 px, or Settings › Chart's sizes) has a one-line legend: the symbol,
  interval, market dot, close and change (its tooltip names the symbol in full), the bar's open, high, low and
  close while the pointer is on the chart, and no symbol watermark (a replay's date stays). The lines over the
  price fold into one button
  (**1 indicator**, **2 indicators, 1 compared**) that opens them. One chart alone always has the full legend.

### Layouts

- **Layout** (`Unnamed  Saved`): the open layout's name and its state: **Loading…**, **Saving…**, **Saved** or **Not
  saved**. On a narrow window a long name is cut (its tooltip has it in full) and only **Not
  saved** is written. A layout is saved a second after every change and when the page is hidden. A window opened on a
  page saves just what you chose in it, on top of the chart you went on changing in the other window.
  - **Save layout** (`Ctrl+S`): saves now.
  - **Rename…**: a new name for the open layout (**Layout name**, **Rename layout**).
  - **Make a copy…**: saves a copy (`<name> copy` unless you change it) and opens it.
  - **Open layout…**: every layout with its symbol, interval and number of charts. Opening one saves the current
    one first, ends a replay and clears undo. **Delete layout** asks first, and is off for the open layout.
  - **Save as default chart:** the active chart's interval, type, line source, scale and indicators become what a
    new chart opens with (Settings › Chart); **Undo** in the message takes it back. **Reset default chart** (once
    one is saved) goes back to the app's default.
- **What a layout holds:** the grid, the active chart and the sync options; for each chart its symbol, interval,
  type, scales (%, log, auto, ADJ), compared symbols, earlier periods, indicators with their settings, pane heights and visible
  range. Not the drawings (kept per symbol), ETH and SPR, Gaps and Forecast, the theme or the settings.
  A chart left on its newest bar opens on its newest bar again, with the same zoom and the same room after it; one
  scrolled back opens on the bars it showed. With **Sync time range** the other charts follow the active one.
- When two windows edit one layout, the last to save wins.

### The right end of the toolbar

- **A long run's chip**, on every view, left of the API dot: while a
  [leaderboard](learn:guide-strategies#the-leaderboard) or a [robustness
  check](learn:guide-strategies#the-robustness-check) runs, a long run of the Planner's Compare or Withdraw tab (it
  goes on when you leave the Planner) or the [backfill](learn:guide-data#the-backfill), a chip with its name and its
  share done ("Leaderboard 34%"; on the chart, under 1,680 px, the share alone), its name and the time left in its tooltip. A click goes to its screen (the
  backfill's: the chart's Data quality tab). When it ends while you are on another screen, a toast says it is done,
  with **Show**, which goes to its results.
- **The API dot**, on every view: green when the backend answers (it is named **API**, or **API offline data** when
  it serves the committed fixtures only; its tooltip gives the backend's version), red with the words **API down**
  when it does not answer, and amber with a number while that many background services are late or do not work. A
  click opens [the Status page](learn:guide-troubleshooting#the-status-page), which says which and what to do. When
  the server does not answer, a note over the page says so too, with **Retry**
  ([The server does not answer](learn:guide-troubleshooting#the-server-does-not-answer)).
- **Chart grid** and **Layout** (the chart only): see [Several charts](#several-charts) and [Layouts](#layouts).
- **Hide amounts** (`Alt+Shift+M`, on every view, in a dialog too): every amount of yours is written `••••`, so the
  screen can be shown or shared: the money and the units in the Portfolio, Today, the Agents, the Planner, a position's
  size, a backtest and the chat, on the wall, a day's page, a symbol's page and in the window that explains a number, in titles,
  messages and a chart's axis too. Percents, weights and market prices stay.
  A field with an amount shows what it holds only while you type in it. It stays on, after a restart too, until you
  press it again; resetting or importing the settings leaves it on; while it is on, its button is lit with a crossed eye, and on every page but the chart, in a window of
  1,440 px and wider, it says **Amounts hidden**. A file you export holds the full numbers, and a message says so. A
  page you print is printed as the screen shows it. Telegram's messages are not changed.
  In a free text (an answer of Claude's, a note of yours) an amount is known by the currency or the unit beside it: a
  number that stands alone stays. The chart draws no average cost line while the amounts are hidden, as its axis would
  say the price. A day note's own field shows its text while you write it.
- **Switch to light theme** (or dark): flips between the Light and Dark themes; Settings has the others.
- **Show keyboard shortcuts** (`?`): the shortcuts dialog (below).
- **Demo steps** (the ticked list), on every view (on the chart under 1,440 px in the **More** menu), or `Ctrl+K`: a window
  with what waits for you to check
  ([The demo steps](learn:guide-getting-started#the-demo-steps)). Again closes it.
- **Notifications** (the bell), on every view, with the unread count: the
  [notification centre](#the-notification-centre) (below).
- **Claude chat** (`Ctrl+/`), on every view (on the chart from 1440 px wide; the rail's **Show claude chat** below):
  the [chat with Claude](learn:guide-skills#the-chat-panel); on the chart its side panel tab, on another view a drawer
  over the page.
- **Settings:** the Settings dialog (below): the app's settings, not only the chart's.
- **Enter fullscreen:** the whole page fullscreen (like `F11`); the button then exits.
- **Take a snapshot** (the chart only): **Copy image** (`Alt+S`) or **Download PNG** of the active chart: its
  panes, axes and drawings, without the crosshair, under a title band with the symbol, name, interval, exchange
  and the last bar's prices. The file is named `SYMBOL_interval_YYYY-MM-DD.png`. **With the background** (off at
  first, then as you left it, in this browser) puts the chart's background under the image as the screen shows it
  (also for `Alt+S` and the chart's **Copy chart image**); off, the image is on the theme's plain colour (a
  **Regime** tint is in it either way: it is drawn with the bars).
- **More** (`⋯`, the chart only, under 1,440 px): what the window's width leaves out of the bar (Narrow windows,
  in [The top toolbar](#the-top-toolbar)).

### The notification centre

![The notification centre open from the bell: a watcher, a follow-up, a paper account's note, a failure and an alert](img/notification-centre.png)

The bell keeps what happened, newest first, for **Keep notifications (days)** (365, Settings › Notifications), in
`app.db`, whatever the channels say and whether or not the app was open: the **alerts** and **watchers** that fired,
the **follow-ups**' check-ins and exits, the **paper accounts**' notes (fills, the kill switch, a board's change), the
real portfolio's rules that were crossed (**Portfolio**: a name and a percent, no amount), a **failed backup**, a [background service](learn:guide-troubleshooting#the-status-page) that is late or does not work, and the app's own failures and toasts with **Undo** or **Show** (**App**). Its number is the
unread messages, also in front of the window's title; every window shows the same, a few seconds apart.

- **Show:** All, or one kind.
- **Mark all read**; **Clear all** (asks first, and cannot be undone).
- The newest 200 are listed, of all or of the kind **Show** picks; when older ones are kept a line at the end says so,
  and an older alert is on [the page of its day](#a-day).
- **A message:** its kind, its symbol, when, its words; a dot while unread. A click marks it read and goes where it
  happened: the symbol's chart (a follow-up: its Alerts tab), Agents, the Portfolio's Risk or Holdings tab, the Settings
  section of a failed backup, the Status page, or the view a toast was shown on. Undo itself stays in the toast.

## Chart settings

The gear (**Settings**) holds every chart's time zone, candle colours, last-price line and volume, grid lines,
crosshair, legend values, view, session breaks and countdown, the default chart, the theme and the chart
background: see [Settings](learn:guide-settings#chart).

## The drawing toolbar

![The drawing toolbar](img/drawing-toolbar.png)

- **Cross cursor:** no tool; also ends the eraser and the zoom box.
- **The tool groups** have a main button, which draws with the group's last tool, and a small arrow (**... : all
  tools**) that lists them all. A second click on the active tool turns it off. A finished drawing hands back to
  the cursor unless **Stay in drawing mode** is on.
- **From the keyboard:** the toolbar is one `Tab` stop; `↑` `↓` move along it, `Home` and `End` go to its first and
  last button, and `→` opens a tool group's list. The sidebar's icons work the same way.
  - **Trend line tools:** **Trend line** (`Alt+T`, two points), **Ray** (from the first point through the second,
    on to the edge), **Extended line** (both ways), **Horizontal line** (`Alt+H`), **Horizontal ray**,
    **Vertical line** (`Alt+V`), **Parallel channel** (three points).
  - **Gann and Fibonacci tools:** **Fib retracement** (`Alt+F`, two points), **Trend-based Fib extension** (three).
  - **Patterns:** **XABCD pattern** (five points), **ABCD pattern** (four), **Head and shoulders** (seven).
  - **Forecasting and measurement tools**, each a two-point box with a label:
    - **Price range** (the change and its %), **Date range** (bars and time), **Date and price range** (both, and
      the volume), **Return** (the change and its compound rate a year);
    - **Statistics:** the bars inside feed the Statistics tab (returns and their distribution);
    - **Volume profile:** two clicks pick the first and last bar; the volume profile of those bars (as in the
      Structure menu) is drawn over the span and stays with the drawing. Its settings have its **Rows** and
      **Value area** %, at first [Settings › Chart](learn:guide-settings#chart)'s;
    - **Trade plan** (three points: entry, target, stop): long or short, the target and stop in %, the reward to
      risk ratio; it feeds the Trade plan tab.
  - **Geometric shapes:** **Rectangle**. **Annotation tools:** **Text** (a new text opens its settings to type it).
  - **Icons:** arrows, trending up or down, check, cross, alert, info, flag, star, bell, lightning, placed with one
    click.
- **Eraser (click a drawing to remove it):** stays on until clicked again or `Esc`; a locked drawing is spared.
- **Anchored VWAP (click a bar to anchor it):** the next click on a bar adds an
  [Anchored VWAP](learn:avwap) from that bar (to the second on intraday bars); `Esc` cancels, and drawing waits
  meanwhile. Its settings' **Pick on chart** moves it to another bar.
- **Zoom in (drag a box):** one box, which fills the chart with those bars and prices (the price axis leaves auto).
- **Magnet mode**, with **Weak magnet (near a price)** (snaps a point to the bar's open, high, low or close when it
  is within 20 px) and **Strong magnet (always)**. Both also snap the time to the bar.
- **Stay in drawing mode:** keeps the tool for the next drawing.
- **Lock all drawings** and **Hide all drawings** (`Alt+Shift+H`): for this session only.
- **Remove objects** (**Nothing to remove** on an empty chart): remove the drawings, the indicators, or both, after
  a confirmation and with Undo. When drawings have [alerts](#alerts), the question names them: **Remove … and N
  alerts**, or **Remove …, keep the alerts** (paused until the drawings are back); it is asked whatever Settings ›
  General › Confirm says. **Remove N Claude drawings…** (when the chart has some) removes only the drawings
  applied from [the chat's proposals](learn:guide-skills#proposals), on this symbol, as one undo step.
- While drawing, `Shift` keeps a line at 45° and `Esc` cancels. `Del` deletes the selected drawing.
- **A selected drawing** shows a small toolbar: its colour, line width and style (not for text), its settings
  (also a double-click on the drawing), **Add alert** (a horizontal line or ray, a trend line, a ray, an extended
  line, a parallel channel or a rectangle: [Alerts](#alerts)), Lock and Delete. Deleting a drawing that has an
  alert asks first, whatever Settings › General › Confirm says: **Delete both**, **Delete … only** (the alert is
  paused, and the drawing's Undo brings it back) or **Cancel**. The settings show each point's price rounded to the
  symbol's tick; a dragged point keeps its exact price until one is typed. Under **Style**, **Save as my default**
  makes this look (colour, line width and style, a rectangle's fill, a text's size) the tool's: its next drawings
  start with it, those already made keep theirs. Without a default, a new drawing starts with the look you last
  gave one of the same tool; with one, the last look you gave still wins until **Use my default**, which puts this
  drawing on your default and forgets the last look. **Reset to app default** forgets it and puts this drawing back on
  the app's look, with **Undo** ([Settings › Indicators & drawings](learn:guide-settings#indicators-drawings)).
- Drawings are saved per symbol and shown on every interval of it, since their points are times and prices.

## The chart area

- **The legend**, top left: the symbol's name, interval and exchange; the market dot (**Market open** or closed, by
  the regular trading hours; holidays are not known); the open, high, low and close of the bar under the crosshair
  (or of the last bar, live when the price streams) and its change against the previous bar's close. Below: the
  sector and industry, and **Vol** with its unit (`Vol … USD` for a coin's daily bars, `BTC` for its minutes).
  - Badges when they apply: a halt, **ESPP** or **RSU** on the employer's stock (Planner › Equity), Alpaca and
    Yahoo disagreeing on the symbol's dividends or splits (it opens the Data quality tab), the edit pencil of a
    synthetic symbol; and the **News marks** button (below). A grid's small chart keeps only the market dot and the
    halt.
  - **Your note** on the symbol, when it has one: on one line under the legend, cut with …; a click opens it to
    edit (**Edit the note on …**). The note dialog (also from the Symbol details and the watchlist) holds up to
    500 characters, Hebrew or English: **Save note**, **Delete note** or **Cancel**. Notes are kept in `app.db`
    (the backup holds them) and are yours only: Claude does not read them.
- **An indicator's row** (and an oscillator's in its own pane): its values at the crosshair, and four buttons:
  **Hide** (or Show), **Edit settings**, **Learn** (its learn page) and **Remove** (with Undo). Holding the pointer
  over a row fades the other indicators.
- **News marks** (the button in the legend): marks over the bars with unusually many headlines (US stocks and
  ETFs, not on seconds); a click under a mark opens the News tab at that bar. Off at first.
- **Events and your trades** on the bars ([The calendar](#the-calendar) has the dates): **E** earnings, **D** a
  dividend on its ex-date, **S** a split, **H** a half day (the market closes early), each over the bar that holds
  its day (on intraday bars the day's first bar; a half day and earnings after the close on its last). Your
  decision journal's fill is an arrow at its fill price and its exit a square, green when the trade won and red
  when it lost (blue while open); the paper accounts' entries and exits too when Settings › Chart says so (off at
  first); and your real trades from [the ledger](learn:guide-portfolio#the-ledger-elsewhere) (on at first), with a
  dotted **cost** line per account that holds the symbol. A click on a trade's marker opens its row (Trade plan › Journal, or Agents › Accounts › Journal); a click
  on an event's opens its month in the calendar. A date with no bar (a holiday, a weekend, a gap in the data) has
  no marker: it is never moved to another bar. An event after the last bar is the **chip** by the legend instead,
  e.g. **Earnings in 5 days** (its date and source in its tooltip). Which ones show: Settings › Chart › **Markers
  on the bars**; the Object tree hides a whole group.
- **The mouse:** the wheel zooms, a drag scrolls, a drag on the price axis stretches it (and turns **auto** off), a
  double-click on it fits it again. `Alt+R` resets the view. **Scroll to the latest bar** appears when the newest
  bar is off screen, and older bars load as you scroll back.
- **The navigator**, the strip under the time axis: every loaded bar as a line of closes, and the visible window
  as a box (**Visible bars**). Drag the box to move the chart, drag one of its edges to zoom, click beside it to
  jump there; the chart's own zoom and scroll move the box. The box's first and last dates show while the pointer
  is over the strip. Dragging to the left end loads older bars, and the strip grows with them. In a replay it ends
  at the replay's bar, so nothing after it shows. With the box focused, `←` and `→` move it a quarter of its width,
  `Home` goes to the first bar and `End` to the latest. A grid's small charts have none; Settings › Chart ›
  **Navigator under the chart** turns it off.
- **Right-click** anywhere on a chart (on a drawing, it selects it first, and the menu starts with **Add alert on**
  the drawing when it can have one): **Create alert at** the price under the pointer, or on an alert's line **Edit**,
  **Pause** and **Delete** it ([Alerts](#alerts)), **Simulate a sale of** the symbol while a real account holds it ([Simulating a
  sale](learn:guide-portfolio#simulating-a-sale)), **Reset chart view**, **Add indicator**, **Find a condition** ([Find](#find-a-condition)), **Place cursor A here** and **B here** ([the cursors](#data-window); **Remove the cursors** while one stands), **Forecast from this bar** (the
  fan as it would have been drawn on that past bar, to compare with what followed), **Forecast from the last bar**
  (once a past bar's forecast is shown), **Copy price** (with the price under the pointer), **Background of this
  chart…** (below), **Copy chart image**,
  **Download CSV: bars** (every loaded bar, up to a replay's bar, with each visible indicator's values: a [CSV
  file](#csv-files); also in the command palette), the logarithmic, percent and **Indexed to 100** scales, **Save as default chart** and **Reset default chart** (see
  [Layouts](#layouts)), and **Remove all indicators…**.
- **Background of this chart…** (in the right-click menu) gives one chart a background of its own, also with one
  chart alone: the tiles of Settings › Appearance › **Chart background**, with **As in Settings** first (the
  chart follows Settings' background, as it does at first). It is kept in the layout, so a saved layout opens
  with each chart's background; a new chart of a grid starts with **As in Settings**, and **Save as default chart**
  does not carry it. **Dim**, **Blur**, the picture of **My image** and **Market pulse** stay Settings' for every
  chart, and the **Ticker tape** stays on the active chart only.
- **The notes under the legend** on intraday bars: how far back the bars go and where older ones come from (a
  click opens the Data quality tab); and, for the last bars, that they are **provisional** (drawn faded): Yahoo's
  bars and the live price fill the time until the SIP's bars arrive 15 minutes later, a coin's until Alpaca's
  minute bars arrive a minute later. They are replaced by the final bars, which can differ
  ([How late each one is](learn:guide-data#how-late-each-one-is)).
- **Press / to add an indicator** shows until the first indicator is ever added.

## The bottom bar

![The bottom bar](img/bottom-bar.png)

- **1D, 5D, 1M, 3M, 6M, YTD, 1Y, 5Y, All:** show that span, and set the interval that suits it: 1D on 1m, 5D on 5m,
  1M on 30m, 3M on 1h, 6M on 4h, YTD and 1Y on daily bars, 5Y on weekly, All on monthly. 1D and 5D count trading
  sessions. Older bars load until the span is covered. Locked during a replay.
- **Go to date:** a calendar (**Previous month**, **Month**, **Year**, **Next month**) whose days with loaded bars
  can be picked; the chart scrolls to that day.
- **The clock:** the time now in the chart's time zone, and its offset from UTC.
- **%** (**Percent scale**): the price axis in % from the first bar on screen. **100** (**Indexed to 100 scale**):
  the same, with the first bar on screen at 100 (with Compare, every line starts there). **log** (**Logarithmic
  scale**): equal distances for equal ratios. Only one at a time; a click on the active one goes back to prices. On
  a spread with a value at or below zero the three are off (the button's tooltip says why): they need prices above
  zero. Compare is off there too (its lines start together on those scales), and so are the three in the palette.
- **auto** (**Auto-fit price scale**): the axis follows the bars on screen.
- **ADJ** (**Adjust history for dividends**): on, past prices are lowered by the dividends paid since, so returns
  include them; off, the prices traded. Splits are always adjusted.
- **ETH** (**Extended trading hours**): the pre-market and after-hours bars (04:00 to 20:00 New York, the hours
  outside the session shaded). Only on 1m to 30m bars of US stocks and ETFs whose source has them.
- **SPR** (**Bid-ask spread pane**): a pane with the quoted spread (time-weighted, in cents and basis points), from
  the SIP's quotes. Only on seconds bars.
- %, 100, log, auto and ADJ are saved with the layout; ETH and SPR in this browser.
- **The badge** at the right end: **Live** (the IEX stream's state, when there is one). The backend's state is
  the dot in the top bar (below).
- **Charts by TradingView**, last: the chart library's attribution, a link to its site (the notice and the licence
  are in [Settings › About](learn:guide-settings#about)). Hidden when the chart is narrow.

## The sidebar

![The watchlist and the sidebar's rail](img/sidebar.png)

- **The rail** of icons on the far right opens a tab; a second click on the open tab closes the panel. It shows the
  pinned buttons, by group (UT2):
  - **Market:** **Watchlist**, **Data window**, **Object tree**, **Alerts**, **Scan**, **Desk**
    ([The day-trade desk](learn:guide-desk));
  - **Analysis:** **Statistics**, **Forecast**, **Volatility**, **Regime**, **Risk**, **Trade plan**, **Equity compare**, **Phase plane**, **Schematic**, **News** ([The
    analysis tabs](learn:guide-indicators-and-analysis#the-analysis-tabs));
  - **Strategy** (the Strategies chapter); **Data:** **Data quality** and **Gaps**
    ([Data quality](learn:guide-data#data-quality), [Gaps](learn:guide-data#gaps)); **Claude:** **Claude chat**;
  - **Learn pages:** the list of this guide's chapters and the learn pages; **Pages:** **Open today**
    ([Today](#today)), **Open portfolio** ([The real portfolio](learn:guide-portfolio)), **Open calendar** ([The calendar](#the-calendar)), **Open screener** and **Open watch board**.

  At first the rail pins **Watchlist**, **Data window**, **Alerts**, **Trade plan**, **Strategy**, **News**,
  **Claude chat**, **Learn pages**, **Today**, **Portfolio** and **Calendar**, so it fits a 1280×800 window without scrolling.
![The rail with its names, and More tabs open](img/rail-names.png)

- **More tabs** (the `…` at the rail's foot): the buttons that are not pinned, by group; a pick opens the tab or the
  page, and a tick marks the open tab. More tabs looks pressed while its tab is open. Every tab also opens from
  `Ctrl+K`.
- **Show names** (the `«` at the foot): the rail widens to about 180 px with each button's name and its group's
  heading, and the chart narrows beside it; **Hide names** goes back to the icons. ChartLab keeps the choice. Below
  1,024 px the rail stays icons only.
- **A right-click on the rail** lists every button with a tick on the pinned ones: a pick pins or unpins it, and the
  list stays open for several. **Settings › General › Side panel tabs** does the same, and orders the pinned
  buttons inside their group ([General](learn:guide-settings#general)).
- **Resize the side panel:** drag its left edge (or `←` `→` on it); a double-click returns it to its first width.
  Each tab keeps its own width (UT3): **Strategy** opens at half the window, the other tabs at 320 px, and a tab
  you drag stays as you left it. From 1,024 to 1,099 px the panel stays beside the chart, at most 280 px wide, with
  no wide tab and no split; below 1,024 px it floats over the chart and closes with `Esc` or a click outside.
- **Widen the panel** (the `⤢` in a tab's header) makes the tab half the window; **Narrow the panel** returns it to
  the panel's width. From 600 px wide, **Strategy**, **Scan**, the **Journal** and the leaderboard lay out in two
  columns.
- **Open below** (in a tab's header) lists the other tabs: a pick shows it under the open one, and picking it again
  takes it away. A `Shift`+click on a rail button does the same. The rail marks both tabs, and a click on the lower
  one's button closes it. Drag the line between them (or `↑` `↓` on it) to share the height; **Close** in the lower
  tab's header, or `Esc` on its header or line, closes it. Below, the watchlist shows its rows without the symbol's card. ChartLab keeps both tabs and the line across a reload.
![Strategy at half the window, the watchlist below it](img/sidebar-split.png)

- The `?` in a tab's header opens its section of this guide.

### The watchlist

- **Watchlist** menu (the list's name, e.g. **Default**): the lists, then **Create a new list…**, **Rename this
  list…**, **Add a section…** and **Delete this list…** (after a confirmation; the symbols stay in the app).
  Two lists are made once, at the first start: **Sectors** (a section per US sector and the Tel Aviv 35 shares) and
  **Tel Aviv funds** (ten Tel Aviv ETFs and bond funds: TA-125, TA-35, the S&P 500 in shekels and hedged,
  Tel-Bond 60, Tel-Gov). Deleted, they do not come back. A **Holdings: <account>** list per real account holding
  symbols with bars follows [the ledger](learn:guide-portfolio#the-ledger-elsewhere): read-only, so its rename,
  sections, delete and add are off, and **Copy to a new list…** makes an editable copy.
- **Watchlist columns** (the columns icon): tick the columns the open list shows; the menu stays open for several,
  **Reset columns** goes back to the first four. Each list keeps its own, with its sort (in `app.db`, so the backup
  holds them). Besides **Last 20 days (sparkline)**, **Last price**, **Change** and **Change %** (on at first), the
  [screener's](#the-screener) fields, on each symbol's last closed daily bar: **Gap %**, **Volume**,
  **Volume ÷ 20-day mean**, **From 52w high %**, **From 52w low %**, **ATR %**, **Volatility pct.**, **Regime**,
  **Sector** and **Age (days)**. Their values come in one request for the whole list, computed in the background the
  first time (**…** meanwhile) and refreshed every few minutes; a value of a bar behind the others' of its calendar
  is shown muted, its tooltip saying why. A narrow panel scrolls the columns sideways.
- **Add symbol to the watchlist** (`+`): a symbol search that adds to the open list.
- **Where a price comes from:** hold `Alt` and click **Last price**, **Change** or **Change %**: a window beside it shows the closes it is
  made of, with their day and provider, and says when one is old ([the
  whole of it](learn:guide-portfolio#where-a-number-comes-from)). The row is not charted by that click.
- **The table:** the symbol and the columns picked. A click (or `Enter`) charts the symbol. A column's title sorts
  the rows within each section: up, again down, a third time back to the list's own order; an empty value is last
  either way. Unsorted, drag a row onto another to move it before it, or onto a section's title to move it there
  (sorted, dragging is off).
  - **From the keyboard:** while the list is on screen, `Space` goes to the next symbol and `Shift+Space` to the one
    before; `Alt+↓` and `Alt+↑` do the same, also after a click on a toolbar's button. On a row, `↑` `↓`, `Home` and
    `End` move too. The row's highlight moves at once and the chart follows when you stop. The order is the one on
    screen, one section after the other, and it ends at the first and the last symbol. In a field `Space` types, and
    after a click in a panel that scrolls it pages the panel. The keys are off in a [bar replay](#bar-replay).
  - A note icon after the symbol marks one with [a note](#the-chart-area); its tooltip shows the note.
  - Right-click a row: [the symbol's menu](#the-symbol-menu), then **Set as the ESPP stock** or **Set as the RSU
    stock** (**Clear the … stock** once it is; Planner › Equity), remove it, or move it to another section (a synthetic
    symbol also has Edit and Delete); right-click a section's title: rename it, or remove it (its symbols stay).
- **Day's change** tiles: the list's symbols coloured by the day's change (full colour at ±3 %); a click charts
  one, a right-click opens its menu. Settings turns them off.
- **Symbol details** (the active symbol, folds with a click): the last price and currency, the change, the market's
  state and exchange, and where the price sits in the day's range and the 52-week range; then your note with the
  day it was last changed, **Add note** or **Edit note**, and **Open its page** ([the page of the
  symbol](#the-page-of-a-symbol)).

### Several symbols

One action on several symbols at once, the same in four lists: the watchlist, the [screener's](#the-screener) result,
the [Movers](learn:guide-markets#movers) and the Portfolio's [holdings](learn:guide-portfolio#holdings-and-cost). The cards of
[the wall](#the-wall) are picked in the same way.

- **Pick:** `Ctrl`+click a row to add it, or to let it go again; `Shift`+click picks every row from the last one you
  picked to it. A row's checkbox (**Select AAPL**) shows when the pointer is on the row, and on every row while one is
  picked. In the watchlist `Ctrl+Space` picks the row the keyboard is on. A plain click still opens the chart.
- **Selected symbols**, the bar under the list, says how many are picked. It opens under the rows, so none of them
  moves. After an action the rows stay picked for the next one; **Clear the selection** lets them go, and so does
  another list. A symbol held in two accounts counts once, and a holding with no bars cannot be picked.
  - **Compare** draws them against the chart's own symbol, up to three, in place of the lines that were there. **Undo**
    in the message brings those back.
  - **Add to…** puts them at the end of one of your watchlists, or in a **New watchlist…**, which then opens. A list
    that has them all is off (**already there**); one that has some gets the others.
  - **Alerts…** creates one [alert](#alerts) on each, together: all of them or, when one is refused, none. **Undo** in
    the message deletes them all.
    - **% move from yesterday's close:** a **Move %** and its **Direction**, each symbol from its own close.
    - **% from the price now:** a level at the same **Distance** above or below each symbol's price. The table shows the
      price now and the level each one rings at; the levels are fixed when you create the alerts.
    - **One condition for all:** one indicator condition, such as RSI 14 crosses below 30, on the **Bars** you pick.
    - **Trigger** is **Only once** or **Every time** (**Every day** for a % move), for all of them. Telegram and the rest
      follow [Settings › Notifications](learn:guide-settings#notifications). ChartLab keeps 100 alerts at most: when these
      do not all fit, the dialog says so and creates none.
  - **Wall** (the grid) shows them alone, as small charts, on [the wall](#the-wall).

    ![Create alerts on several symbols: % from the price now, with the level each one rings at](img/several-alerts.png)

### The symbol menu

A right-click on a symbol opens the same menu in every list: the watchlist, Today, Markets, Sectors, the Screener, the
Watch board, Scan, the agents' recommendations, positions and trades, the Portfolio's holdings, [the wall](#the-wall) and the
market's rows on [a day's page](#a-day). From the keyboard:
`Shift+F10` or the Menu key on the symbol.

- **Open on the chart**.
- **Open in chart 2 (MSFT)**, one for each other chart of the grid, named by the symbol it shows; with one chart, **Open
  beside the chart** puts a second one beside it. Off during a bar replay, and not there while **Sync symbol** is on
  (every chart would take the symbol).
- **Open its page** opens [everything the app has of it](#the-page-of-a-symbol): what you hold, why, and what you did. Off
  while a bar replay of this symbol is on.
- **Create alert…** opens the [alert's dialog](#alerts) on this symbol, over the page you are on, with its last price as
  the level.
- **Add note…** or **Edit note…:** [your note](#the-chart-area) on it.
- **Add to Default** (the open watchlist's name) puts it at the end of the list; not there when the list has it, or is
  an account's holdings. From the Portfolio only the symbol goes, no quantity and no cost. A watchlist is not part of
  the ledger: Claude can read it without the switch in Settings › Keys & privacy.
- **Copy SPX** copies the name as it is shown.

Elsewhere, and on a symbol the chart cannot open, the browser's own menu opens.

### The quick look

Rest the mouse on a symbol's row for a moment, anywhere on the row, and a small card opens beside it: the symbol's name
and what it is, its last price and the day's change, its closes of the last three months, its next earnings, dividend
or split in the coming three months, and [your note](#the-chart-area) on it. It works in every list the symbol menu
does, on the maps' tiles and on the market strip.

![The quick look of NVDA beside its row in the watchlist](img/quick-look.png)

- `Alt+Q` opens it on the focused row, and closes it. `Esc` closes it too, and so do leaving the row, a click and a
  scroll. A card you closed does not open again before the mouse leaves the row.
- It never covers its own row, and a click goes through it to what is under it.
- Nothing is asked of the server for a row the mouse only passes over.
- **Settings › General › Quick look after a rest on a symbol’s row** turns the mouse's opening off; `Alt+Q` stays.

### Data window

![The Data window with cursors A and B on AAPL's chart: 75 bars between them, and each value at A, at B and B − A](img/cursors.png)

- The bar under the crosshair (or the last bar): its time, open, high, low, close, change and volume, then every
  indicator's values.
- **Two cursors, A and B** (WV2), as on an oscilloscope: **Place cursors A and B** puts them on the bars in view, a quarter
  in from each side; **Place cursor A here** and **B here** in the chart's right-click menu put one on the bar under the pointer (it also
  opens this tab); **Place the cursors A and B** is in the command palette.
  - **The table:** every value above at A, at B, and **B − A**: a price also in percent, a value in percent in points (`pp`).
    Over it, the two dates, the bars between them and the time.
  - **Move one:** drag its line on the chart (it goes from bar to bar, and the chart does not pan), type its date, or use the arrows
    beside it (**Cursor A one bar back**, **forward**).
  - **Draw A over B** draws the time from A to B again, from B on: [an earlier period](#an-earlier-period-over-the-chart).
  - They stay on their dates on another symbol, on another interval and in every chart of a grid; one whose date has no bar there says so. **Remove the
    cursors** (here, or in the right-click menu) takes them off, and so does a reload.

### Object tree

- **Indicators** on the active chart, each with **Hide** (or Show), **Settings of** and **Remove** (with Undo).
- **Drawings** of the symbol, newest first: a click selects one on the chart, a double-click opens its settings,
  and each has Hide, Lock and Remove.
- **Markers:** **Calendar events (E, D, S, H)**, **Journal trades**, **Paper account trades** and **My real trades
  and cost**, each with **Hide**
  (or Show) for every chart, until the app is reloaded ([The chart area](#the-chart-area)).

### Scan

The opening-range (ORB) scan of the open watchlist, or of the universe (DT6, [learn page](learn:orb-scan)). A row
**matched a rule**; it is not a buy and not advice. Paper only.

![The Scan tab on the open watchlist: one row matched](img/scan.png)

- **Side:** **Long** (a 5m close above the range) at first, **Short** or **Both**; **Universe** scans the universe
  instead of the open watchlist (up to 200 symbols); **Scan now** scans again. While the entry window is open the
  tab scans again at each 5m bar's close.
- Each row: the symbol (a click charts it), its state, the range's edge (**Level**), the last closed 5m close with
  its age, the **Distance** to the level, and the **Rel. volume** (the volume since the open over the mean of the
  last 20 days in the same span). Most traded first.
- The states: **Not open yet**, **Range forming**, **Waiting** (with its distance), **Matched the rule** (the bar
  and its price), **Expired** (no trigger by the entry window's end, 15:30, or the early close's), **No data** (no
  bar of today: a halt, a thin stock or no data; the summary says the scan is partial). "Closed beyond, volume too
  low" while a close beyond the range fell short of the volume multiple.
- **Alert me** (a row not matched yet) sets an ORB alert on it for today's session ([Alerts](#alerts)).
- Left out: symbols that are not US stocks or ETFs, and those under the liquidity minimum ($5M a day at first).
- **Survivorship:** the universe holds today's listed symbols only; stocks delisted since are missing, so a setup
  looks better on it than it was.
- The range, the volume multiple, the ranking and the liquidity minimum are in
  [Settings › Day trading](learn:guide-settings#day-trading).

## Today

![Today](img/today.png)

**Today** after the views, the rail's **Open today** on the chart (or `Alt+Shift+0`, `Ctrl+K` › **Open today**, the
address `#/today`) opens one page of what you have, what is
ahead, and what changed in your own things since the last look, in cards with their rows and the page that holds the
rest. A row opens where its item lives. Information, not advice.

What is, always shown (with no portfolio or goal yet, **Add an account** and **Add a goal** open where to start):

- **Portfolio:** the value in shekels, then on every day you hold something the last session in one line with its day: the
  portfolio's change in shekels and percent, and the holding that moved it most (by shekels; a click opens the
  **Holdings** tab). Under it a chart: **Value** (at first), the value against the money put in, or **Growth**, the
  time-weighted growth beside the S&P 500 with its dividends, both 100 on the first day shown; over **1M**, **1Y** or
  **All**. It ends today: a transaction typed ahead is in the value above it, and a line says so. They are [the Performance tab's](learn:guide-portfolio#value-and-returns) own numbers, and the choice is kept.
  Then the ledger's transactions added since the last look, and the holdings that moved most (**Open portfolio**). A file
  you imported is one line, **Imported 84 transactions**, with its name and account; a click on it opens its
  transactions. Of those you typed the newest 5 are shown, and **12 more transactions** opens the rest. Claude reads the ledger only with Settings › Keys & privacy's switch on.
- **Coming up:** the next 14 days of what you hold (earnings, dividends' ex dates and splits; a Model portfolio holds
  nothing) and of the market: the days off and the half days of New York and Tel Aviv, the Bank of Israel's decisions,
  the main US releases and the tax dates. The nearest 8, and **Show 2 more** opens the rest. Lines under them say
  which dates are still being read, which holdings have no dates to read (a pension fund), and which kinds are not known
  for all of these days. A Tel Aviv security's dividends have no source here. **Open the calendar page** opens
  [the month](#the-calendar), which has the watchlists' symbols.
- **Goals:** each [dated goal](learn:guide-portfolio#goals) in one row: its odds by history, as the Goals tab has them, what
  serves it of its amount, and the months left; one with no odds says why (**Open goals**). They come after the rest of
  the page and are read again every 10 minutes.

What is new since the last look:

- **What fired:** the alerts, watchers and follow-ups that fired (a row opens its chart; **Open alerts**), and the real
  portfolio's rules that were crossed (a row opens the Portfolio).
- **Paper accounts:** each account's equity, its change since the last look, and its fills (a fill opens the account
  at that row; **Open accounts**).
- **Journal:** the Trade plan decisions that closed, with their outcome and R (a row opens the decision; **Open the
  journal**).
- **Calendar:** today's and tomorrow's events of the watchlists that **Coming up** does not show already (a symbol's opens
  its chart, a market's the calendar; **Open calendar**).
- **Proposals:** the agent's proposals waiting for an answer, **New** since the last look (**Open proposals**).
- **Data problems:** a symbol's failed backfill or corporate actions, and a failed backup (a row opens the chart's
  Data quality, a backup Settings › Storage; **Open data quality**).
- **Movers:** the watchlists' symbols that moved most from the previous close, up to 8, each with its company's name
  and a line of its last 20 closes (a row opens its chart).
**Customize** picks the cards and their order: a tick shows a card, the arrows beside it move it up or down, and **Reset
the cards** puts them back as they were at first. Each change is kept at once in the settings, so every window has it. A
hidden card silences nothing: the alerts still reach you, and while **Data problems** is hidden one line above the cards
says how many there are. With every card hidden, **Choose the cards** opens Customize. **Mark all as seen** below is only about what is new.

In December one more line stands above the blocks when a sale by the 31st would lower this year's tax: how many holdings
and how many days are left, with no amount. It opens [the year-end list](learn:guide-portfolio#the-year-end-list).

From 30 days before a half-year's tax report (31 January and 31 July; the days are in Settings › Tax) another line says
how many sales it is for and how many days are left, with no amount. In the last 7 days, and once it is late, it is a
warning. It shows only when an account with no Israeli tax withheld sold in that half-year, and goes when the half-year
is marked as reported in [the tax papers](learn:guide-portfolio#papers-for-the-tax-return), which it opens.

When the day to look at a [thesis](learn:guide-portfolio#theses) again has come, a line asks whether what you wrote still holds
and names the symbols, only the ones you still hold. It opens the **Holdings** tab, and goes when you press **Still holds**,
edit the thesis or pick a later day.

**Last session** opens [the page of the last day](#a-day) New York traded. **Since** says where the look starts. **Mark all as seen** moves it to now: the next look shows only what changes
after it, in every window (it is kept in the settings). Until the first Mark all as seen, Today looks a day back. The
cards of what is new that have nothing new are folded into one line after the rest, **Nothing new in:** and their names,
each opening that card's page. The rest of the page reads again every minute.
Today can be the page the app opens on: [Settings › General](learn:guide-settings#general) › **Start-up view**.

## A day

![The page of a day: what the portfolio made, what moved it, the market, and what you did](img/day.png)

One page of everything the app has of one day, any day up to today. It opens from a square of the Portfolio's
[Day by day](learn:guide-portfolio#value-and-returns) (or its **Open a day** field), from a day's number in
[the calendar](#the-calendar), from **Open the day's page** under a day's note in
[the Journal](learn:guide-indicators-and-analysis#journal), from **Last session** on [Today](#today), from a transaction on
[a symbol's page](#the-page-of-a-symbol), and from a transaction in the window that says
[where a number comes from](learn:guide-portfolio#where-a-number-comes-from). Its address
holds the day (`#/day/2026-11-19`), so Back returns to the day you looked at before, and a bookmark opens the same day.
Information, not advice.

- **Previous day** and **Next day** go to the nearest day with a session, a transaction (of any account), a decision or a
  note.
  **Day** goes to any date up to today. The day in progress says **so far** and reads again every minute.
- **Your portfolio:** what the day made in money and percent, its square's own numbers: money you put in or took out is
  said, and is not a gain or a loss. A click on either with `Alt` held says [where it comes
  from](learn:guide-portfolio#where-a-number-comes-from). **Account** and **Currency** are the Portfolio's: a change here changes them there
  too. **Open performance** goes back to the squares. A day a fund's balance was typed on can hold the gain of months,
  and says so.
- **What moved it:** a line for each holding (its dividends and commissions in it) and each fund, for conversions and
  interest, for the accounts' fees and taxes, and for the dollar's move on what is held in dollars, the largest first.
  They add up to the day exactly. **Its close** is the holding's own move in its currency; it is empty when it had no
  close that day.
- **The market:** whether New York and Tel Aviv were open, the indexes and coins of [Markets](learn:guide-markets), and
  the largest moves among the other symbols in your watchlists **today** (the lists of that day are not kept). A symbol
  with no close on the day is left out, and the line under them says how many have one. A click opens the chart at that
  day.
- **What fired:** the alerts, watchers and follow-ups kept from that day. A day older than the oldest message kept says
  **Not kept** and not that nothing fired. How long they are kept is
  [Settings › Notifications](learn:guide-settings#notifications) › **Keep notifications (days)**.
- **What you did:** the day's transactions, the [Trade plan](learn:guide-indicators-and-analysis#trade-plan) decisions recorded
  on it, as they were recorded, and the decisions that ended on it.
- **Events and headlines:** the day's events, and the headlines from the close before to the day's own close, so one
  after the close is of the next session. Headlines are kept only for US stocks and ETFs whose news was downloaded; the
  rest are named.
- **Your note:** the Journal's note of that day; **Save note** keeps it.
- **Paper accounts' trades** and **Known later** are folded at the end, each with its count. Known later is what nobody
  knew on the day: how its decisions ended and what you wrote on them after it, each with its date.

## The page of a symbol

![The page of a symbol: its price and chart, what you hold, why and what you did, and what watches it](img/symbol.png)

One page of everything the app has of one symbol. It opens from **Open its page**: in the menu of a right click on a
symbol in any list, under the symbol's details below [the watchlist](#the-watchlist), and in
[Ctrl+K](#keyboard-shortcuts-and-the-command-palette), as **AAPL · its page** under **Symbol pages**, after the
symbols and the actions. Its address holds the symbol (`#/symbol/AAPL`), so
Back returns to the symbol you looked at before, and a bookmark opens the same one. Its numbers are those of the pages
they come from; the page computes nothing of its own. Information, not advice.

- **Previous symbol** and **Next symbol** go over the open watchlist in its own order; their tip says which list and which
  symbol. **Change symbol** finds any other. The chart stays on its own symbol until you click the page's chart.
- **At the top:** the price, the market it trades on, its next known event, and its closes (candles on **1M** and **3M**)
  over the range you pick. The line **Cost** is your average cost over all your accounts; it is not drawn when
  [the amounts are hidden](learn:guide-settings#keys-privacy). A click on the chart opens the full one.
- **What you hold:** a row for each account, with the numbers of
  [Portfolio › Holdings](learn:guide-portfolio#holdings-and-cost), and a total of the real accounts when there are
  several. A **Model** account is marked and never in the total. A symbol you sold in full shows what it made while you
  held it, the line of [What made the profit](learn:guide-portfolio#decisions); one you never held says **Not held**. A
  sale you dated ahead of its day counts already, as in Holdings, and the page says so.
- **Thesis:** why you bought it and what would make you sell. **Write**, **Edit**, **Still holds** and **Delete** are
  [the Portfolio's own](learn:guide-portfolio#theses).
- **What you did:** your transactions in it and the [Trade plan](learn:guide-indicators-and-analysis#trade-plan) decisions
  you recorded on it, the newest first. A transaction opens [the page of its day](#a-day), a decision opens itself.
  Transactions are edited in the Portfolio.
- **Your note:** the symbol's note, the same one its menu edits.
- **Alerts and watchers:** the symbol's own, the active ones first, then the watchers of a whole list or universe that
  cover it, which open [the watch board](#the-watch-board). **What fired** lists the messages
  [the notification centre](#the-notification-centre) still keeps on it, and says since when it keeps them.
- **Events:** the known ones of the next three months. **Headlines:** those of
  [the News tab](learn:guide-indicators-and-analysis#news), which reading them here does not mark as seen.
- **Paper accounts' trades** and **Saved backtests** are folded at the end, each with its count. They are not your money.

A long part shows its 5 newest and a **Show all** button with the count. While a [bar replay](#bar-replay) of a symbol is
on, its page waits until the replay ends, so it does not say what came after; the pages of other symbols open as usual.

## The calendar

![The calendar](img/calendar.png)

The rail's **Open calendar** (or `Ctrl+K` › **Open calendar**, `Alt+Shift+6`, the address `#/calendar`) opens a
page of dated events: what the market does, and what the watchlists' symbols do. Information, not advice.

- **What is on it**, each event with its source:
  - **Holidays** and **Half days** (an early close and its time) of the NYSE and of Tel Aviv, each from its calendar,
    about a year ahead. Tel Aviv's are marked **Tel Aviv closed**. A Friday there is always shorter, so it is no half
    day. A closure that was not planned, an election day say, is not known ahead;
  - **US macro:** the Fed's rate decisions, the CPI, the jobs report, GDP and PCE inflation, at New York's time (**NY**).
    The dates come from the published schedules of the Fed, the Bureau of Labor Statistics (**BLS**) and the Bureau of
    Economic Analysis (**BEA**), read on the day each event names. They may move; ChartLab does not ask again until its
    file is renewed, once a year. There is no forecast and no result;
  - **BoI decisions:** the Bank of Israel's interest-rate decisions, published at 16:00, from the Bank's schedule;
  - **Tax dates:** 31 January and 31 July, when a half-year's sales with no Israeli tax withheld are reported ([the tax
    papers](learn:guide-portfolio#papers-for-the-tax-return)). They are the same for everyone: the calendar does not say
    whether you have such sales;
  - **Earnings:** your date (the News tab's, **Your date**) and Yahoo's calendar (**Yahoo, unofficial, may move**,
    and **estimated** when Yahoo gives only a window); your date replaces Yahoo's in the same quarter;
  - **Dividends** (on the ex-date: the amount per share then, and the day it pays when known) and **Splits**
    (`4-for-1`, a reverse one `1-for-10`) from Alpaca, for US stocks and ETFs only.
- **Previous month**, **Next month** and **This month** move the month; **Month** and **Agenda** show it as a grid
  or a list of its days. Today is marked.
- **Watchlist:** **Every watchlist** (the symbols of all of them) or one list; the kind boxes (**Earnings**,
  **Dividends**, **Splits**, **Half days**, **Holidays**, **BoI decisions**, **US macro**, **Tax dates**) show or hide each kind. With one list, an
  exchange's days off show only when the list has a symbol it trades.
- A month outside what is known says so, **known from** a day **to** a day, for the holidays, the BoI's decisions and the US releases (from
  January 2027). A day's page says the same.
- **Export .ics** downloads the events the calendar shows (the same watchlist and kinds) from today to **Export
  ahead** (**3 months**, **6 months**, **1 year** at first, or **2 years**; kept for the next time), as an `.ics`
  file that Google Calendar, Outlook or the phone's calendar can import; an event without a time is a whole day,
  one with a time lasts as [Settings › Dates & time](learn:guide-settings#dates-time) says. It is a copy: a later
  change in ChartLab is not sent to it.
- **A click on a day's number** (in the list, on its heading) opens [the page of that day](#a-day), up to today.
- **A click on an event** opens its symbol on the chart at that day (a market event: the chart's symbol), like
  Go to date.
- Dividends, splits and Yahoo's dates are read once a day in the background; a symbol not read yet says so, and its
  events fill in by themselves. An event without a known date is not shown.

## The screener

![The screener](img/screener.png)

**More tabs** › **Screener** at the rail's foot (or `Ctrl+K` › **Open screener**, `Alt+Shift+7`, the address `#/screener`) filters a
watchlist or the trading universe on each symbol's **last closed daily bar**, on dividend-adjusted prices: no live
price, and nothing from a bar still forming (on an ex-dividend day its Change % differs a little from the
watchlist's, which is on raw prices). Values of the past, not advice.

- **Screen:** **The trading universe** (the app's symbols) or **Watchlist: …** (one of yours). The research universe
  is not offered.
- **Start from** fills the rows with one of four ready-made screens: places to look, not rules that were found to pay.
  Nothing runs until **Run screen**, every row can be changed, the symbols screened stay as they were, and **Undo** in the message brings your own rows back:
  - **Near the year’s high:** less than 5% under the highest price of the last 252 bars.
  - **Unusual volume:** more than twice the mean volume of the 20 bars before.
  - **A dip in an uptrend:** RSI 14 under 30, with the price over its 200-day mean.
  - **Quiet before a move:** a volatility in the lowest tenth of the symbol's past year. It says that the price is calm, not
    which way it will move, or that it will.
- **Groups and rows.** A row is a **field**, an operator (**>**, **<**, **crosses above**, **crosses below**, **=**,
  **is one of**) and a number or another field, as in the strategy editor; **bars ago** reads a field earlier.
  Each group passes when **all of these (AND)**, **any of these (OR)** or **an odd number of these (XOR)** of its
  rows hold, and a symbol passes when **every group** does. **Add row**, **Add group** and the **×** buttons build
  them.
- **Gates (LK7).** A group can also ask for **at least so many of these** (**Group 1 at least**, 2 **of 3**) or for **a
  score of these reaches** a number (**Group 1 score**, 2.5 **of 3.50**): each row then has its **weight**, and the
  weights of the rows that hold are added up. A weight may be negative, for a row that speaks against. A gate
  is decided as soon as an undecided row cannot change it; one that could never pass, or always would, is not saved.
- **stays true until (LK7).** A row that is below or above a number can keep holding until another one: `RSI 14 < 30`,
  **stays true until >** 35 turns true under 30 and stays true, at 33 too, until RSI is over 35. It ends the flicker of
  a value that moves around one number. It looks back 100 bars for the last bar outside the two numbers; with none, the
  row is undecided. Changing the row's number to one past the second moves that one along; another operator takes it
  off.
- **The fields:** **Price** and its **Age (days)**, **Change %** (the close against the previous close), **Gap %**
  (the open against the previous close), **Volume** and **Volume ÷ 20-day mean** (over the 20 bars before), **From
  52w high %** and **From 52w low %** (252 bars), **ATR %** (ATR 14 over the close), **Volatility pct.** (as the
  strategy screener's), **Regime** and **Sector** (picked by name); and any indicator output with its parameters,
  on **daily bars** or on **1W** or **1M** closed bars (as on the chart). VWAP, Opening range, Order flow and Pivots
  are not offered: they have no honest value on a daily bar.
- **Run screen** runs in the background (the top bar shows it; **Stop** keeps the symbols it reached, marked
  stopped). The result: a row per symbol that passes, with a line of its last 20 closes and every value its rows read;
  a header sorts by its column (again: the other way); a symbol opens its chart, and a right-click on it [its
  menu](#the-symbol-menu). **Add to …** puts the symbols shown in the watchlist on the
  chart's side. **Download CSV** saves the rows in the order shown, a column per value headed by its label and
  key (`Change % (change_pct)`), as a [CSV file](#csv-files) named after the screen.
- **Left out**, with the reason: no data, too young for a field (it names the bars it needs), an indicator with no
  value on the last bar, no volume, or a **stale** last bar (older than the newest of the run's symbols on the same
  exchange calendar). A symbol whose row is decided false is counted, not listed; an empty value is never read as
  false. **Download CSV** under the list saves it with each reason.
- **Watch this screen:** a [watcher](#watchers) of the same groups on the same symbols, told when a symbol starts
  to pass.
- **Saved screens:** **Name** and **Save screen** keep the groups and the source (a name that exists is replaced,
  with Undo); **Saved** loads one with its last whole run and when it was computed. The `⋯` beside them (**Saved screen
  actions**) renames the open one to the name typed in **Name** (**Rename to “…”**) or deletes it (**Delete “…”**, with
  Undo). They are in `app.db` (so in the backup) and in the settings file's **Export…**/**Import…**, merged by
  name; the results stay out of the file.

## The watch board

![The Watch board: a watcher's row with its state, conditions met, the condition that blocks it with its distance in price, σ and ATR, the last price and its age, and the opened row with its conditions](img/watch-board.png)

**More tabs** › **Watch board** at the rail's foot (or `Ctrl+K` › **Open watch board**, `Alt+Shift+8`, the address `#/board`, or
**Open the board** in Alerts › Watchers; it can also be Settings › General's start view) shows every active
[watcher](#watchers) × symbol as its last check left it, live: a row changes the moment a check or a price changes it,
with nothing to refresh. Values of closed bars and of trades that already arrived, not advice.

- **The columns:** **Watcher**; **Symbol** (a click opens it on the chart at the watcher's bars, with the indicators its
  rows read; a right-click, [its menu](#the-symbol-menu)); **State**: **Met**, **Not met**, **Fired** (its last check fired), **Cooling down (N bars left)**,
  **Paused** or **No data** (the reason is in the row's tooltip and its conditions), with **re-arms after N more
  false bars** while a re-arming watcher waits, **true now, held after N more bars** while a watcher with **Held for**
  waits, and **warming up** while its indicators have no value yet; a [state machine](#state-machines)'s own state with
  the bars left in it (**Pullback (17 bars left)**), after **Fired** on the check that entered it, or **Not known yet**;
  **Conditions** (**N of M** rows that hold, and **needs N more** when that is not the number of rows that miss, as in
  an "any of these"; **Strategy** for a Python strategy's watcher, which has its state only);
  **Blocking**, the condition that keeps the rule from holding, with its value; **Distance**, how far that condition
  is; **Last price** in the symbol's tick, with its age (the live price when there is one, else
  the last closed bar's close); **Feed**: **Live** (traded on the stream), **Polled** (past the stream's 30 symbols),
  **Delayed** (no live source) or **Nightly** (the research universe); **Last check** and **Next check** (when the
  next bar closes; **due** once that time has passed and the bar is not in yet); **Telegram**: **OK**, **Quiet
  hours**, **Daily cap reached**, **Error**, **Off**, **Not set up**, **Offline**, **Muted** (this row), or **Not on
  for this watcher** (its channels leave Telegram out).
- **The distance** is how far the value still has to move, on closed bars only: `6.00 · 1.50σ · 0.70 ATR` is 6 in the
  condition's own units, 1.5 of its typical one-bar moves, and 0.7 of ATR 14 (only when both sides are prices). **σ** is
  the root mean square of the last 60 one-bar changes of the gap between the two sides, so it compares an RSI with a
  price; it says how far, not how likely. A condition with fewer than 61 bars, a clock, a counter or a flag (`hour`,
  `count`, `bars_since`, the Calendar indicator, the Squeeze's **on**) has no σ, and neither has an indicator on a
  longer interval against a number, since it moves only when its own bar closes. An **=**, **is one of**, a sector and a regime have
  no distance (—); a crossing already past says **must cross back first**; a row that holds **until** a second number is
  measured against that one.
- **Blocking** is found over the whole rule: the fewest conditions that still have to change, and among those choices
  the nearest; the farthest of them is the one that blocks. So **any of these (OR)** needs its nearest row, **at least so
  many** the nearest ones that are short, and **a score** the fewest that complete it. Inside a `not` (or with a negative
  weight) a condition blocks by holding: it is written **not …**, with the distance until it stops, or **clears on the
  next bar** for a crossing on this one. A condition with no
  distance that has to change is the one named. **None: the rule holds**, **Held for N more bars**, **No single
  condition** (an odd number, XOR: any row's change will do) and **It can never hold** (a score no rows reach) say why
  there is none.
- **Closest to firing** (the default order): the fewest conditions still needed first, then the distance in σ (those
  without one after), then **Paused** and **No data**. A header sorts by its column (again: the other way).
  **Watcher** and **State** filter the rows (**Clear filters** when none is left).
- **A row's state** (a click on it) shows its conditions under the table: each row's group, its value (a sector or a
  regime by its name) and threshold, whether it holds, its distance (negative: the margin of one that holds) and the same in
  % of the threshold. A group that is not a plain AND has a line of its own with what it holds now (**at least 2 of 3**: 1).
  An expression's `and`, `or`, `not`, `at_least` and `score` are opened under it into their parts; `then`, `held` and
  `within` stay one line that tells how far along they are (**1 of 2 steps, 4 bars left**). The one marked **Blocks** is the
  row's blocking condition. A state machine's conditions are the rows out of its state, each with where it goes
  (**→ Pullback: low <= @level**), and above them how long it has been there, where its time limit leads and **what it
  remembers**. On the bar that moved it, their values are shown and nothing is counted: they are read from the next bar on.
- **Logic analyzer** (the lanes button) opens the row's rule under its chart, a lane per condition with every
  firing: see [the Logic analyzer](#the-logic-analyzer).
- **Phase plane** (the scatter button) shows two of the rule's numbers against each other on that symbol, with the region
  where the rule is true: see [Phase plane](learn:guide-indicators-and-analysis#phase-plane).
- **Schematic** (the circuit button) draws the rule as gates and wires with their values on that symbol, or a state
  machine as its states: see
  [Schematic](learn:guide-indicators-and-analysis#schematic).
- **Pause** and **Resume** stop and start one symbol of a watcher: a paused row is not checked, and on Resume it takes
  its state at the next check without firing on what it missed. **Mute** and **Unmute** hold every Telegram
  message of that row, its follow-up's check-ins and exit too: its firings are still logged and shown, and their
  follow-ups still run and show in [Follow-ups](#follow-ups).
- **Columns** hides or shows a column (kept in this browser). **Download CSV** saves the rows shown, in their order,
  every column in full precision, as a [CSV file](#csv-files).
- The prices move at most every **Board prices every (s)** seconds (Settings › Notifications, 2); the other columns
  move at each bar close. The board is kept in `app.db`, so it shows the last values at once after a restart.

## The wall

![The wall: each symbol of a list as a small chart, with its price, today's change and its change over the range](img/wall.png)

Every symbol of a list as a small chart of its daily bars, side by side, so a list is looked over in a minute instead of
symbol by symbol.

### Opening the wall

- **From a list:** the **Wall** button of the watchlist (a small grid above it), of the Portfolio's
  [holdings](learn:guide-portfolio#holdings-and-cost), of the [screener's](#the-screener) result and of the
  [Movers](learn:guide-markets#movers) opens the wall on that list. The **Wall** button of the bar under a list opens it
  on the [rows you picked](#several-symbols) alone.
- **By itself:** the rail's **More tabs**, the page menu in the top bar, or `Ctrl+K` and **wall**. It opens on the list it was
  left on, or the first time on the watchlist shown. Its address is `#/wall`.
- **List** changes the list on the wall: your watchlists, each account's holdings and **All holdings**, the screener's
  result, and the day's movers up and down in the US and Tel Aviv (30 of them; the card on Markets shows five).

### Reading a card

- **At the top:** the symbol, its last price (live where it streams) and **today's** change.
- **Under it:** the company's name and the change over the range, from the last close at or before the day that far back to the
  price now, with dividends reinvested. A symbol younger than the range says **Since** and its first day instead: a change over less
  time would not be set beside the others.
- **The chart:** candles at 1M and 3M; at 6M, 1Y and 5Y a line of the closes, in the colour of the change over the range. A
  long line is drawn through some of its days, and its highest and lowest close are always among them.
- **Cost:** a line at the average cost of a unit, over all your real accounts, on a symbol you hold. When the cost is beyond the
  card's prices, **Cost ↑** or **Cost ↓** says on which side, so the chart is not squeezed for it. The cost is what you paid
  and the chart is with dividends reinvested, so on a long range an old close can be under the price of that day. **Hide
  amounts** hides the line. There is none on a Model portfolio, nor where the cost is known in another currency only.
- During a [bar replay](#bar-replay) the replayed symbol's card keeps its chart and its change over the range back until the replay
  ends, so the wall does not show what comes next. Its price today stays, as in the watchlist.
- A click opens the symbol's daily chart. A right-click opens [its menu](#the-symbol-menu) and resting on it [the quick
  look](#the-quick-look), as in every list. `Ctrl`+click, or the box at the card's corner, [picks it](#several-symbols).

### Range, order and scale

- **Range:** 1M, 3M, 6M, 1Y or 5Y, for all the cards.
- **Sort:** the list's own order, **Change today**, **Change over** the range (highest first) or **Name**. The cards are put in order
  by the prices as they are read (**Watchlist prices every**, in Settings), not at each trade, so a card does not move from under the pointer.
- **Same scale:** off, each chart fills its card, so a quiet symbol and a wild one look as high. On, every chart is drawn in percent
  from the range's start (the dashed line) on one scale, the widest of the list's: how much each one moved can then be compared by
  eye. A pair whose price reached zero or less has no percent, and its card says so.
- **Card size:** **Small**, **Medium** or **Large**: about 30, 20 or 12 cards on a screen of 1920 × 1080, fewer in a narrow
  window.
- The list, the range, the order, the scale and the size are kept in this browser. A list is cut at its first 200 symbols, and
  the page says so. Only the charts on the screen and just past it are read; the others are read as you scroll to them.

## CSV files

A **Download CSV** button beside a table saves it as a file Excel opens as it is (UTF-8 with a byte-order mark,
commas, CRLF line ends): the chart's bars, a backtest's trades and equity, the decision journal, a paper account's
trades and journal, the alerts' log, the screener's results, the leaderboard and the ranking (the Planner's tables
too, see its chapter).

On the [Portfolio](learn:guide-portfolio#the-tables-in-a-file-or-in-excel) a second button, **Copy for Excel**, puts the same
table on the clipboard, to be pasted into an open sheet.

- **The rows on screen:** a filter or a sort on screen is the file's too (the journal's **Only** and **Tag**, the
  leaderboard's sector, the screener's order).
- **Every number at full precision**, as the backend computed it, never rounded to the screen's two decimals, with
  no thousands separators or symbols; fractions stay fractions (0.0125, not 1.25%). An empty cell is a missing
  value.
- **Times:** a daily, weekly or monthly bar is its date (`2026-12-12`); a moment is ISO 8601 in UTC
  (`2026-12-12T14:30:00Z`), with the exchange's time zone in the **exchange_tz** column.
- **The symbol** is the data's own (`^GSPC` where the screen says SPX), so a file can be matched with others.
- **The headers** are the API's English field names; a text cell that starts with `=`, `+`, `-` or `@` gets an
  apostrophe, so it never runs as a formula.
- **The file's name** says what and when: `AAPL_1D_bars_2026-12-13.csv`, `AAPL_1D_trades_<strategy>_<day>.csv`,
  `screener_<screen>_<day>.csv` (the day of the download; `heikin-ashi` when the chart's bars are Heikin Ashi's,
  whose **adjusted** and **transform** columns say what the bars are).

## Charts on the pages

The charts outside the main chart (a backtest's equity and its rolling statistics, a portfolio's value and
performance, the research pages' lines, Israel over time on Markets, the Planner's charts and the forward record's
rolling Sharpe) share one frame:

- **The readout:** a line of its own above the plot reads the point under the pointer (its date and every series'
  value, through the same number formats as the tables); without the pointer it reads the last point. A thin line
  marks the point read.
- **Zoom:** drag across the plot to show that range; hold **Ctrl** (**⌘** on a Mac) and turn the wheel to zoom
  around the pointer (a plain wheel still scrolls the page). The value axis fits the range shown. **Reset zoom**
  beside the readout shows the whole again, and so does new data. The efficient frontier and the rotation map read
  the pointer but do not zoom; a printed report has neither the zoom nor the buttons.
- **Download PNG** saves the chart as it is drawn, zoom included, with its title and its legend above it, on the
  current theme's background, as `<title>_<date>.png`.

The numbers do not change: the frame only draws the same series.

## Keyboard shortcuts and the command palette

- **Show keyboard shortcuts** (`?`) lists every shortcut, as does
  [Keyboard shortcuts](learn:guide-reference#keyboard-shortcuts) in the Reference chapter. `Esc` also cancels a
  drawing in progress.
- **The command palette** (`Ctrl+K`, even in a text field) opens on **Recent**, the last five commands you ran, then the
  views and the chart's actions. **Search commands** finds, as you type:
  - the indicators on the chart (edit, learn, hide, remove);
  - chart commands: every interval (seconds included), chart type (Baseline too), grid and sync, range, scale
    (%, indexed to 100, log, auto) and ADJ, Create alert, Find a condition on the chart, Place the cursors A and B and
    Draw an earlier period over the chart;
  - view commands: the theme, every sidebar tab, the other views (and each of them **in a new window**), **Hide my amounts**,
    **Explain mode**, the **Demo steps** and the shortcuts;
  - every learn page and guide chapter, every symbol, and every indicator to add.
  - every [indicator template](learn:guide-indicators-and-analysis#indicator-templates), with Replace or Add, and
    Save indicators as template;
  - after those, **Symbol pages** ([the page](#the-page-of-a-symbol) of a symbol you typed), **Tabs** (the tabs of Sectors, Planner, Agents and the Portfolio, and the Portfolio's sections) and
    **Settings** (every section and every setting; Enter opens Settings on it);
  - then what you saved, each kind under its own heading: **Notes** on symbols (found by their
    text too), **Watchers**, **Saved screens**, **Saved runs**, **Layouts**, **Watchlists** and **Saved expressions**.
    Your decision journal and your theses are not searched.
  - From **Symbol pages** on, each heading shows ten at most: type more of the name for the others.
- **The calculator** in the palette: type a sum and the first line is its result, which `Enter` copies.
  - Arithmetic with brackets and powers, and percents: `15% of 2400`, `250 + 17%` (292.50), `(120 - 95) / 95`.
  - A symbol is its last price: `aapl*100`, `5000$/tsla`. Beside the result are the price it used and its date.
  - Shekels and dollars: `500$ in ₪`, `aapl*100 in ₪`. The rate is the one of
    [Settings › Market data](learn:guide-settings#market-data), the Bank of Israel's or Yahoo's, and it is shown with
    its date.
  - A sum it cannot work out says why, such as dollars and shekels together with no currency asked for. What you type is
    read as a sum and never run as code.
