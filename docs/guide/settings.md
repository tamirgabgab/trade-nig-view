# Settings

The gear (**Settings**, in the top bar) holds how ChartLab looks and what it opens with: the theme, the chart's
colours, how numbers, dates and money are written, and **my defaults**, the values a form opens with that you saved yourself. Every change
applies as you make it.

![The Settings dialog](img/settings.png)

## Where the settings are kept

The settings are one document in `app.db`, so they are in the daily backup ([Backups](learn:guide-data#backups))
and survive a cleared browser; this browser keeps a copy, so the app opens in your theme at once and still works
when the backend is down. The first time, the settings this browser already had are moved in.

Two windows can change settings together: each keeps the fields it changed (the same field: the last one saved).
The background picture of **My image** stays in this browser only (it is large).

## Search, reset, export and import

- **Search settings:** type part of a setting's name; each match shows its name and section, and a click opens
  that section. One that differs from the app's default also has its own **Reset**, with **Undo**.
- **Changed only**, beside the search: every setting that differs from the app's default, in every section, each with its
  **Reset**. With a word typed, only the changed settings it finds. Opening a section turns it off.

  ![Settings with Changed only ticked](img/settings-changed.png)

- **The sections**, down the left: **General**; then **Display**: **Appearance**, **Chart**, **Numbers**, **Dates & time**
  and **Currency**; **Data & analysis**: **Day trading**, **Market data**, **Calculations**, **Backtests** and **Quant**;
  **Money**: **Planner**, **Equity**, **Portfolio** and **Tax**; **Automation**: **Agents**, **Claude** and
  **Notifications**; **Defaults & app**: **Indicators & drawings**, **My defaults**, **Storage**, **Keys & privacy**,
  **Phone** and **About** (↑ and ↓ move between them; a short window scrolls the list). A dot after a section's name says that
  something in it differs from the app's defaults, which also happens when an update changes a default. The header's
  `?` opens the section of this chapter that is shown.
- **Reset section** (every section but My defaults, Phone and About): that section's settings back to the
  app's defaults; the line beside it counts the ones that differ. **Undo** in the message puts them back. Indicators &
  drawings keeps its favourites, the recently added indicators and my defaults.
- **Reset all:** every setting back to the app's defaults, with **Undo**. My defaults are kept: each has its own
  **Delete**.
- **Export…:** saves `chartlab-settings.json`, the settings and my defaults (not your layouts, drawings or
  watchlists: those are in the `app.db` backup).
- **Import…** (**Import settings from a file**): reads such a file and applies it; a file that is not JSON, or a
  value out of range, is refused with the reason and nothing changes.

## General

- **Start-up view:** where ChartLab opens: **Chart** (the default), **Markets**, **Sectors**, **Planner**,
  **Agents**, **Watch board** (NT6), **Today** (UT5), or **Last view** (the one open when you closed it). **Sectors opens on**, **Planner opens on** and
  **Agents opens on:** the tab each page opens on, its first by default, or **Last tab**. An address or a link
  (`#/planner/withdraw`, say) always opens its own place.
- **Agents opens on the newest model’s profile:** on (the default), Agents moves to the profile of the model you
  saved last when the shown profile has none; off, it stays on the profile you left.
- **Restore the last session (symbols, intervals, grid):** on (the default), ChartLab opens as you left it; a
  symbol that no longer exists gives way to the start-up symbol, with a message. Off, it opens one chart on the
  **Start-up symbol** (a known symbol: type it and pick from the list) and **Start-up interval** (AAPL and 1D by
  default); your indicators and drawings stay. A bar replay never comes back.
- **Ask before:** **Never (Undo only)**, **Bulk removals only** (the default: Remove all drawings or indicators),
  or **Always (single removals, resets and loads too)**: removing one indicator, drawing or alert, deleting a
  default of mine, one setting's **Reset**, **Reset section** and **Reset all**, and the Planner's **Reset inputs** and
  scenario loads ask first. **Undo** stays in the message either way. Permanent deletes always ask.
- **Messages stay:** 3, 5 (the default), 8, 10 or 15 seconds, or **Until closed** (a × closes it). A message with
  **Undo** or **Show** stays at least 5 seconds.
- **Sounds:** short tones, off by default, each with its own switch: **Alert fired** (two rising tones), **Long
  run finished** (two falling tones) and **New recommendations** (one tone). **Volume**, and **Test sound** to
  hear it. The paper accounts' events have none.
- **Browser notifications (while ChartLab is hidden):** **Alerts**, **Paper accounts** and **New
  recommendations** (on by default) and **Long runs finished** (off), shown only while ChartLab's window is minimised or
  its tab is not the open one, and no other ChartLab window is on screen. **Allow notifications** asks the browser once;
  if it was refused, allow them in the site's settings (the icon left of the address; a window of its own has them in
  its `⋯` menu); the switches keep their state meanwhile. With several windows open, one of them rings.
- **Quick look after a rest on a symbol’s row:** on (the default), resting the mouse on a symbol's row in any list opens
  [its card](learn:guide-chart#the-quick-look). Off, only `Alt+Q` on the focused row opens it.
- **Market strip:** **Show it in the pages’ top bar** (on by default), and its symbols, **Symbol 1** to **Symbol 4**
  (SPX, BTC and USDILS at first): type a known symbol to replace one or add a fourth, or empty a field to take it off.
  See [the market strip](learn:guide-chart#the-market-strip).
- **Side panel tabs** (UT2): **Names beside the rail’s icons** (as the rail's **Show names**), then each group of
  the rail with a tick per button: the ticked ones are on the rail, the others under its **More tabs**. **Move … up**
  and **Move … down** order the pinned buttons inside their group. A right-click on the rail pins and unpins too.

## Appearance

![Settings › Appearance](img/settings-appearance.png)

- **Theme:** **Dark**, **Light**, **Midnight**, **Graphite**, **Amber terminal**, **Paper**, **High contrast**
  (all the text at 7:1 or more, brighter borders) and **True black** (black panels, for OLED screens), each with a
  small preview of a chart in it. **Follow Windows** (off at first) shows the **By day** preset (**Light** or
  **Paper**) while Windows is in light mode and the **At night** one (any dark preset) while it is in dark mode,
  switching as Windows does; picking a swatch or pressing the top bar's sun/moon picks by hand again. The sun/moon
  always switches to the other family's preset: **By day**'s or **At night**'s. With **Amber terminal** picked
  (or as **At night**'s preset), **Terminal mode** (off at first) makes it a terminal while it is on screen: the
  numbers in a monospace font (unless **Numbers font** names another) and the chart's candles and volume in amber,
  a rising candle hollow and bright and a falling one filled and dim. Gains and losses written as numbers keep
  their colours, and the numbers font and candle colours you picked come back when it is off.
- **Accent:** **Theme's own** (the default: amber on Amber terminal, terracotta on Paper, blue on the rest),
  **Blue**, **Purple**, **Teal**, **Amber**; a blue saved before it reads as **Theme's own**. **Text size:** 90,
  100 (the default), 110, 125 or 140 %. **Chart text:** **Follow text size** (the default) or a fixed 10 to 16 px for the
  chart's axes and labels.
- **Font:** **System** (the default), **Segoe UI**, **Calibri**, **Arial**, **Verdana** or **Tahoma**, used if
  this computer has it (the system's font otherwise); the chart follows it. **Numbers font:** **Same as the
  text** (the default), **Monospace**, **Consolas** or **Cascadia Mono**, for the numbers in tables, cards, the
  watchlist, the legend and number fields.
- **Density:** **Compact** (the default) or **Comfortable**: taller controls (32 px), table rows, menu items and
  watchlist rows; the text keeps its size.
- **Motion:** **Follow the system** (the default), **Reduced** (no animations, animated backgrounds stand still)
  or **Full** (animations even when the system asks for less).
- **Focus ring:** **Thin** (the default) or **Bold**, the outline that shows where the keyboard is.
- **Gain and loss colors:** **Green up, red down** (the default), **Red up, green down** or **Blue up, orange
  down**: candles, tables, cards, the watchlist and its heatmap, Markets, the legend and the Market pulse change
  together. Errors stay red, and candle colours set under **Chart** keep their place on the chart. **Gain and
  loss text:** **Normal** or **Bold**. **Correlation colors:** **Blue and orange** (the default) or **Purple and
  teal**; with blue and orange gains, correlation takes purple and teal by itself.
  - **My colors** is the fourth choice: **Gains** and **Losses** open a colour picker each, and +1.23% and −1.23%
    beside them show how the two will look. They colour what is written: gains and losses in percent and in money, in
    every table and card, and the tinted cells of the heatmap and of Sectors. The candles, the volume and the rest of
    what a chart draws stay green and red, or the colours set under **Chart**.
  - A colour that would be hard to read on the theme is made lighter or darker by itself, so each theme may show a
    slightly different shade. A line says when the two are hard to tell apart, or when one is close to the
    correlation colours.
  - **Reset colors** goes back to the theme's green and red. A change of exactly zero has no colour.
- **Chart background:** tiles in groups, each a small picture of the background; a click puts it on the chart
  at once (the arrows move between the tiles). **Plain:** **Solid** and **Gradient**. **Patterns:** **Topo lines**,
  **Dots** (a fine dot grid), **Blueprint** (a faint grid in the accent colour), **Grain** (a soft paper texture)
  and **Hatch** (thin diagonal lines). **Picture:** **Ghost history** (the symbol's weekly closes as a soft
  silhouette, cut at a replay's cursor: decorative, the whole history stretched to the chart's width, not on its
  time axis) and **My image** (a picture of yours, picked with **Choose an image…** (then **Replace the image…**)
  and dropped with **Remove image**, with **Dim** and **Blur**, kept in this browser and never uploaded).
  **Animated:** **Drifting candles**, **Ticker tape** (the watchlist's prices in a band under the volume, left of
  the price scale, on the active chart only; none in a replay) and **Aurora**, which pause when the tab is hidden
  or a replay plays and stand still when motion is reduced (**Motion**). **Data, from the chart's own bars:**
  **Regime**, the Market Regime indicator's tint behind the bars at its defaults: blue where the variance-ratio
  test finds a trend, orange where it finds mean reversion, nothing where it finds no evidence. It follows the
  bars' time axis on every chart of a grid, has no legend line, stops at a replay's cursor, and is not drawn
  while the Regime indicator is shown on the chart (one tint, not two; hidden, it gives the tint back). A chart
  can have its own instead, kept in the layout: right-click it › **Background of this chart…** ([The chart
  area](learn:guide-chart#the-chart-area)). **Behind Today and Markets too** (off at first) lays it behind those
  two pages as well, half as strong (an image at most 6 %) and only between their cards, which stay as they are;
  the still ones only (**Gradient**, the patterns and **My image**): the others stay on the chart, and Settings
  says so.

  ![Settings › Appearance › Chart background](img/settings-backdrops.png)
- **Symbol watermark:** the symbol and interval written large behind the bars (not on a grid's small charts). A
  synthetic symbol always says so, and a bar replay writes **REPLAY** and the date shown, on or off.
- **Market pulse (tint by the latest change):** a faint green or red tint by the last change, against the
  previous bar's close (daily and longer) or the previous day's last close (intraday).
- **Watchlist heatmap:** the day's-change tiles under the watchlist: **Off**, **Subtle**, **Normal** (the default)
  or **Strong**, how strongly a big move tints its tile.

## Chart

![Settings › Chart](img/settings-chart.png)

- **Candles: Up** and **Down** colours; **Reset colors** returns to the theme's. Under Appearance's **Terminal
  mode** they wait, greyed, until it is off.
- **Last price line:** the dotted line and label at the last price.
- **Volume:** the volume histogram under the price. **Quiet volume (lower and fainter)** draws it in the bottom
  15 % instead of 20 %, fainter.
- **Grid lines:** **Both** (the default), **Horizontal**, **Vertical** or **Off**.
- **Crosshair:** **Free** (the default), **Magnet to close** (it sticks to the bar's close) or **Magnet to OHLC**
  (to the nearest of its open, high, low and close).
- **Legend values:** **Prices and change** (the default), **Prices only** (O H L C) or **Change only**.
- **Bars at opening:** how many bars a chart shows when it opens or resets its view (50 to 1,000; 150).
- **Right margin (bars):** the empty room after the last bar (0 to 50; 5). A forecast still widens it.
- **Session breaks (intraday):** a thin dashed line, in the grid's colour, before each day's first bar on
  intraday intervals (up to 4h). The day is the exchange's (crypto: UTC); with ETH the line is at the pre-market.
  Off at first.
- **Countdown to the bar's close:** a second label under the last price on the price axis, `mm:ss` or `h:mm:ss`
  until the bar closes, from 1m to 1D, while the market is open (crypto: always). Off at first.
- **Navigator under the chart:** the strip under the main chart with every loaded bar and the visible window as a
  box ([The chart area](learn:guide-chart#the-chart-area)). On at first; a grid's small charts never show it.
- **Logic analyzer lanes:** **Waveform line** (the default), a line that is high while a condition is true and low while
  it is false, or **Filled blocks** ([The Logic analyzer](learn:guide-chart#the-logic-analyzer)).
- **Markers on the bars** ([The chart area](learn:guide-chart#the-chart-area)): **Earnings (E)**, **Dividends, on
  the ex-date (D)**, **Splits (S)** and **Half days (H)** (on at first), **My journal's fills and exits** (on) and
  **The paper accounts' entries and exits** (off), **Alert lines** (on, [the active price
  alerts](learn:guide-chart#alerts)), **My real trades and average cost** (on, [the
  ledger](learn:guide-portfolio#the-ledger-elsewhere)'s trades and a cost line per account), with a box per real
  account under it to hide that account's.
- Every one of these applies at once to every open chart, as the candle colours do.

**Grid of charts** (see [Several charts](learn:guide-chart#several-charts)):

- **Split, columns** and **Split, rows:** where the line between the charts sits (25 % to 75 %; 50 %), for a line
  never dragged and after a double-click on it.
- **Small chart (a one-line legend, no watermark):** on, a chart of a grid under **Small chart under width (px)**
  (400 to 1,000; 600) or **Small chart under height (px)** (300 to 800; 420) is small; off, never.

**Volume profile** (the Structure menu's and the drawing's, see [Volume profile](learn:volume-profile)):

- **Profile rows** (8 to 100; 24) and **Value area %** (50 to 95; 70) of the visible range's and the sessions'
  profiles, and of a new **Volume profile** drawing. A drawing keeps its own, set on its settings (**Rows**,
  **Value area**): a change here never moves a drawing already made.
- **Visible range profile width %:** the most of the chart's width the visible range's histogram takes (10 to 50;
  25).

**New chart:** what a chart opens with when it is shown for the first time (a new chart of the grid, or the chart
at start-up with **Restore the last session** off). An open chart and a saved layout do not change.

- **Extended hours (ETH)** (off) and **Adjusted for dividends (ADJ)** (on).
- **Default chart:** its interval, type, line source, scale and indicators (with their settings), saved from a chart
  with **Save as default chart** (here, in the chart's right-click menu or the Layout menu). A new chart takes the
  active chart's symbol and the rest from it (with **Sync interval** on, the active chart's interval); at start-up
  it opens on the start-up symbol and interval. Its fields can be edited here (**Default chart interval**, **Chart
  type**, **Line source**, **Scale**) and an indicator removed from it (**Remove**). An indicator the app no longer
  has, or a setting out of its limits, is dropped quietly. Without one, a new chart copies the active chart's
  interval and type, with no indicators.
- **Reset default chart:** no default chart again (it asks first under **Ask before: Always**); **Undo** in the
  message puts it back. **Reset section** and **Reset all** reset it too.

## Numbers

How every number on the screen is written, and the numbers in the notes the backend writes (an agent's journal,
the Planner's and Sectors' notes); a note already written stays as it is. Only how a number is shown changes:
what is computed, saved, sent and exported keeps its full precision. The defaults are the app's usual look.

![Settings › Numbers with its preview](img/settings-numbers.png)

- **Preview**, at the top: a table of every kind with 2.345, −2.345, 1,234,567.891 and 0, written as the settings
  say; it changes as you change them, and so does the rest of the app.
- **Digits after the point** of each kind: **Percent** (returns, changes and fractions shown as a percent),
  **Money**, **Ratio** (Sharpe and the like), **Number**, **Basis points** and **Quantity**: 0, 1 or 2 (2 at
  first; the screen never shows more). **Statistic** (p, Brier, R², QLIKE) and **₪/$ rate**: 0 to 4 (3 at first).
  A count is always whole; a crypto quantity keeps 4 significant digits and volume is compact (45.23M).
- **Prices:** **By the symbol’s tick** (at first: a price has the digits its symbol trades in) or **Fixed digits
  for every price**, with **Price digits** 0 to 8, on the chart's axis, crosshair and legend too.
- **Rounding:** **Half away from zero** at first (2.345 → 2.35), **Half to even (banker’s)** (2.345 → 2.34),
  **Up (ceiling)**, **Down (floor)** or **Toward zero (truncate)**. It rounds the decimal you would read, so 1.005
  is 1.01, not the 1.00 of a binary float. A value that rounds to zero has no sign.
- **Thousands separator:** **Comma (1,234)**, **Narrow space (1 234)** or **None (1234)**. The decimal point is
  always ".".
- **Negative numbers:** **Minus (−1.23)**, **Brackets ((1.23))**, or **Red only, where coloured**: a gain or a
  loss in its colour drops the minus (the colour says it); every other negative number keeps it, and so does the
  backend's text.
- **Large numbers:** **In full** at first, or **Compact from 10K**, **100K**, **1M** or **1B**: money, numbers,
  quantities and counts from that size are written as 1.23M. Prices, percents and statistics are always in full.
- **Zero:** **With digits (0.00)** or **Bare (0)**. Only a value that is exactly zero is bare; one that rounds to
  zero keeps its digits. A missing value is always "—".
- **Plus sign on gains (+1.23%):** the "+" before a positive change, return or P&L.
- **Color gains and losses:** a gain in green and a loss in red (the theme's up and down text colours), in the
  tables, the cards, the watchlist, the legend and Markets; off, they are in the text colour.

## Dates & time

How every date and time is written: the chart's crosshair and time axis, the legend, the Data window, the
calendars and the typed dates, the tables, the alerts and the news. Only how they are shown changes: what is
saved, sent and exported stays a date (`YYYY-MM-DD`) or a UTC time. The defaults are the app's usual look.

![Settings › Dates & time with its preview](img/settings-dates.png)

- **Preview**, at the top: a day, a month, a bar's time (with and without its weekday), an event three minutes
  old and the clock, written as the settings say.
- **Date format:** **DD/MM/YYYY (20/11/2026)** at first, **YYYY-MM-DD (2026-11-20)**, **MM/DD/YYYY
  (11/20/2026)** or **Month’s name (20 Nov 2026)**. A month follows it (11/2026, 2026-11, Nov 2026). A typed date
  is read the same way, and `YYYY-MM-DD` always is. The time axis keeps its short labels (the month's name, the
  day's number); the crosshair's label follows the format.
- **Clock:** **24 hours (16:30)** or **12 hours (4:30 PM)**, everywhere, the time axis too.
- **Week starts on:** **Sunday** or **Monday**, in the calendars and in a backtest's day-by-day squares when the
  run trades at weekends (a week of Monday to Friday has no Sunday row).
- **Seconds:** **Clock, and events off the minute** (at first: the bottom bar's clock, and an event's time when it
  is not on the minute), **Clock and every event** (a fired alert, a headline, a save, an agent's run), or
  **Nowhere (second bars keep theirs)**: the bars of a seconds interval always show them.
- **Relative times on events (3 min ago, up to a week):** an event's time as "just now", "3 min ago", "5 h ago"
  or "2 days ago"; from a week on, its date. Hovering shows the full time. Off at first.
- **Time zone** of the time axis, the legend, the clock, replay and the calendars: **Asia/Jerusalem** at first,
  **Exchange (the symbol’s own)**, **UTC** or another city. Daily bars are dates and do not move.
- **Calendar export: a timed event lasts (minutes):** how long an event with a time of day (an early close, a
  Bank of Israel decision) lasts in the calendar's **Export .ics** file (5 to 240; 30). An event without a time is
  a whole day.

## Currency

How the shekel, the dollar, the euro and the pound are written, on the screen and in the notes the backend writes,
and which currency the totals of the summary cards are shown in.

![Settings › Currency with its preview](img/settings-currency.png)

- **Preview**, at the top: 1,234 and −1,234 in shekels, dollars, euros, pounds and pence, and **A card’s total**:
  ₪12,345 as a summary card shows it (at 3.70 ₪ per $).
- **Shekel sign:** **₪** at first, **ILS** or **NIS**. **Dollar sign:** **$** at first or **USD**. **Euro sign:**
  **€** at first or **EUR**. **Pound sign:** **£** at first or **GBP**. A code is spaced from the number
  (ILS 1,234.00); a sign is not (₪1,234.00). A London price quoted in pence (GBp) is written with a p after it
  (1,234.50p).
- **Sign’s place:** **Before the number (₪1,234.00)** at first, or **After the number (1,234.00 ₪)**. The minus
  stays first (−₪1,234.00, −1,234.00 ₪) and brackets go around both ((1,234.00 ₪)).
- **Home currency:** **Shekels (as kept)** at first, or **Dollars (shekel totals converted at the day’s rate)**: the shekel totals of the summary cards (the
  Market plan's, the Equity plan's and a paper account's) are shown in dollars at the run's last rate (an
  account's: its rate of the day). Display only: what is stored, sent and exported stays in shekels.
- **Totals in both currencies on the summary cards:** the other currency in brackets after each card's total,
  `₪12,345.00 ($3,336.49)`. Off at first; tables and charts keep one currency.

## Day trading

How the Trade plan's [History tab](learn:guide-indicators-and-analysis#setup-history) reads a setup's past, and
the [Plan tab](learn:guide-indicators-and-analysis#trade-plan)'s session clock and exit rules. What the setup is and
what it costs are set on the tab itself.

![Settings › Day trading](img/settings-day-trading.png)

**Setup history:**

- **Interval confidence:** the Wilson interval of the hit rate, 80 % to 99.9999 % (95 % at first). It is widened
  further by the number of configurations tried on the symbol (Šidák).
- **Recent window, intraday (days)** (60 at first) and **Recent window, daily (days)** (365): the recent sample the
  tab sets beside all the history.
- **Near the break-even (points)** (5) and **Well above or below (points)** (15): how the distance between the hit
  rate and the break-even is graded.
- **Firings a cell needs** (20): a regime and volatility cell with fewer shows only its count.
- **Warn when neither exceeds** (40 %): the share of firings that hit neither level above which the tab warns.

**Session clock** (the Plan tab's Same time of day):

- **Same time of day, ± bars** (2): the past paths start within this many bars of the entry's place in its session.
- **Flat by:** **The close (early closes too)** at first, or **My time**, with **My flat-by time** as HH:MM on the
  exchange's clock (New York; UTC for coins), the earlier of it and an early close. The History tab then closes its
  firings at that time too, and no firing enters in the bar that ends after it; with the close it counts as before.

**Exit rules** (the Plan tab's):

- **Target with a stop rule (R)** (2): the target a stop rule offers.
- **Stop beyond the winners' MAE, percentile** (90) and **Target at the firings' MFE, percentile** (50): what
  From history reads in the History tab's last Run.
- **Stop at least × the spread** (3): a stop closer to the entry than this many spreads at that time of day is
  refused.

**Sizing** (the Trade plan's [Check](learn:guide-indicators-and-analysis#check)); a limit in % and
in $ takes the stricter, and 0 turns a limit off:

- **Account** ($10,000 at first) and **Cash** (0: all of it): what the tab sizes on with Settings as its account.
- **Max loss a trade %** (1 %) and **$**, **Position cap %** (25 %) and **$**, **Largest order $** ($25,000),
  **Cash buffer %** (5 %).
- **Least reward to risk** (1.5) and **Oldest price to size on** (15 minutes).
- **Kelly share %** (50 %): the share of Kelly at the low end of the hit rate's interval.
- The evidence ladder: **Moderate** and **Strong** firings (30, 100), widest interval (30 %, 15 %) and highest PBO
  (50 %, 20 %), **Recent firings to agree** (10), and each level's **share of the max loss** (**Thin** 25 %, moderate 50 %,
  strong 100 %).
  Moderate never asks more than strong.
- **Correlation, daily returns** (60 days) and **Smallest slice of a list** (2 % and $500).

**Pre-trade check:**

- **Day's risk at the stops** (3 %, and $ off), **Trades a day** (5).
- **Entries from** and **Entries until** (09:45 and 15:30, HH:MM on the exchange's clock; an early close moves the
  end as much).

**Scan** (the [Scan tab](learn:guide-chart#scan)):

- **Opening range (minutes)** (15) on 5m bars, and **Volume multiple** (0: off, at first): a trigger bar's volume over
  the range bars' mean.
- **Rank by** (**Relative volume** at first, or **Dollar volume today**) and **Relative volume over (days)** (20).
- **Liquidity minimum** ($5,000,000 a day; 0: off): the mean daily dollar volume of those days.
- **Scan the universe (not the open watchlist)** (off).

**Alerts** (what a new alert starts with; an alert keeps the values it was made with):

- **Re-arm distance** (0.2 %): how far the price must come back before an alert can fire again; **% move** (3 %):
  a new % move alert's move from yesterday's close.
- **Flat-by alert, minutes before** (5): Alert my plan's flat-by alert rings this early.
- **Opening bell, minutes after the open** (0).

**Alert checks** (how often the backend and the screen look):

- **Price check every** (15 seconds), **Indicator check every** (60 seconds) and **An Every alert again after**
  (60 seconds): the backend's checks of the prices, the indicators and an Every alert's cooldown.
- **Screen refresh every** (5 seconds): how often the screen reads the firings.
- **Firings kept in the history** (200; a lower number drops the oldest at the next firing) and **Delete dated
  alerts after, days** (7).

**News** (the [News tab](learn:guide-indicators-and-analysis#news)):

- **MOVING** (3 % from yesterday’s close): a headline whose day moved at least this much either way is marked
  MOVING.
- **New and earnings headlines, days back** (7): how far back a headline can be New, and the earnings headlines
  shown under the earnings date.
- **Earnings headlines shown** (3) and **Bars with headlines listed** (30).
- **Show news marks on the chart** (off): a mark on each bar with a headline.
- **Tags shown** (all ten): which keyword tags the tab shows beside each headline; hiding one never changes a count.

**Probabilities** (the [Odds tab](learn:guide-indicators-and-analysis#odds)):

- **Coverage, lower** (80 %) and **Coverage, higher** (90 %): the two coverages of the conformal
  ranges; the lower stays under the higher.
- **Calibration** (**Auto (Platt on few points)**): **Isotonic**, **Platt**, or Auto: Platt under **Platt below,
  calibration points** (500), isotonic from there.
- **Least events** (target or stop, for a probability; 50): fewer of the rarer outcome and the tab says how many
  are missing, with no probability.
- **Least residuals** (for a range; 100): the same for a conformal range.
- **Least points at an end** (in an isotonic end block; 20): the isotonic map's lowest and highest blocks pool with their
  neighbour until each holds this many calibration points, so a few top scores that all hit do not map to a certain
  100% (or a few bottom ones to 0%).
- **Beats with confidence** (the combined model beats the constant with this confidence, %; 95): the Odds tab says
  **Beats the constant** only when a Diebold-Mariano test puts the skill's lower bound above 0 at this one-sided
  confidence, else **Cannot tell yet** (DT17).

**What would change it** (the Odds tab's [why card](learn:odds-why)):

- **Close searched, σ√h** (4): the last close is searched this many
  sigma times the square root of the holding time either side, to one tick.
- **Wicks up to, times** (4) and **Range's tolerance** (0.01): the last bar's wicks are
  searched from 0 to this multiple, to this tolerance.
- **Grid points each side** (40, before the bisection): finer finds a narrower flip and takes longer; with no flip
  on the grid the tab says none, with no number.

**Journal** (the Trade plan's [Journal tab](learn:decision-journal)):

- **Reliability bins** (10): how many equal bins your probabilities are split into.
- **Decisions a bin needs** (5) and **Decisions a Brier score needs** (20): under these, **Not enough yet** and no
  number. They change only how the journal is scored, never a recorded decision.
- **Decisions a tag needs** (5): under it a tag, a paper strategy or an hour of the Journal tab's
  [Lessons](guide-indicators-and-analysis#journal) says **too few**, with no number, and stays out of the family test.

**Journal tags** (the tags of [Record decision](guide-indicators-and-analysis#check) and of the
[Journal tab](guide-indicators-and-analysis#journal)): three groups, **Setup**, **Mistake** and **Emotion**, each
starting with four examples. Each tag's name is its own field (**Rename** it there; it is saved when you leave the
field, and the decisions holding it keep it), the number beside it is the decisions holding it, and **×** deletes it
(Undo in the message puts it back with its decisions). **New … tag** and **Add** add one to the group. Saved at
once, beside the journal, not with the other settings.

**Desk** (the [Desk tab](learn:guide-desk)):

- **Require a History Run before a decision** (on): the desk's Record decision records nothing until the History
  tab's Run is of this drawing.
- **No "entered" on a BLOCK** (on): while the pre-trade check blocks, the desk records the decision only as
  skipped.
- Both are the desk's own: the Check tab asks for neither, and a decision recorded from either place is the
  same record.
- **Desk steps shown:** a checkbox for each of the eleven steps (all on). A hidden step is not listed on the desk
  and is not counted as skipped.

## Market data

Where the bars come from and how fresh they are kept. Every field applies at once, except the providers and
Offline, which apply after a restart of ChartLab (a note says so while what is set differs from what runs). A
field left empty takes `.env`'s value, shown beside it.

![Settings › Market data](img/settings-market-data.png)

- **Providers, in order:** Yahoo, Alpaca and Tiingo, each with whether its key is in `.env`: **No key needed**,
  **Key set**, or **No key:** and how to set it (`.\scripts\alpaca-keys.ps1`, or `TIINGO_API_KEY` in `.env`). The
  key itself is never shown, sent or exported. A provider without a key stays off. Tick a provider to use it and
  order them with **↑** and **↓** (one at least). **Use .env’s order** goes back to
  `DATA_PROVIDERS`.
- **Offline (the committed fixtures only):** as `OFFLINE=1` ([Offline mode](learn:guide-data#offline-mode)); with
  `OFFLINE=1` in `.env` it is on whatever this says.
- **Watchlist prices every:** 3, 5, 10, 15, 30 or 60 seconds (60 at first).
- **Minute bars cached** (60 s, 10 to 300): how long 1s, 1m and 5m bars are served from the cache before the
  source is asked again. **Other bars cached** (minutes, `REFRESH_TTL_S` at first) and **Bank of Israel series
  kept** (hours, `MACRO_TTL_S` at first), each with **Use .env’s** to go back.
- **Headlines every** (5 minutes): how often the backend asks for news, and the chart for headlines.
- **Background checks every** (15 minutes, 5 to 60): how often the backend's threads look for a new closed session
  to start Relations, Ranking and the research agent's nightly run by themselves; from the next look.
- **Backfill from:** **1h bars from**, **5m bars from** and **1m bars from**, the first year of each interval's
  [backfill](learn:guide-data#the-backfill) (2016 at first); bars already kept stay.
- **Dollar rate source:** **Bank of Israel (Yahoo after its last day)** at first, or **Yahoo (Bank of Israel
  before Yahoo’s first day)**; under it, the rate now with its day and source. The Market plan, Withdraw, Compare
  and the Equity plan use it: a plan never edited follows this, and takes it as its own on its first edit; a plan
  saved before keeps the source it had (Reset the plan to follow this). A run records its source: the Market plan's
  net-value card says which. Paper accounts and Evaluation keep the Bank of Israel's official rate.

## Calculations

How a run's numbers are computed. A change applies to the runs asked after it: a run on screen keeps the values it
was computed with, and its results name them ("Idle cash earns 2.00% a year …", "The volatility, Sharpe and Sortino
computed with …"). Each run records the values it used, so a saved research or leaderboard opens as it was.

![Settings › Calculations](img/settings-calculations.png)

- **Metrics of a run:**
  - **Annualisation:** **Measured from the bars (365.25 days)** at first (the bars a year measured over the
    run's calendar span), **365 days**, or **252 trading days** (365 for a coin), times the bars a day.
  - **Risk-free rate, a year** (%, 2 at first, 0 to 20): what money earns without risk. It is taken off each bar's
    return before the Sharpe and the Sortino.
  - **Idle cash earns this rate** (on at first): the capital a strategy keeps out of the market earns it, day by day.
    A rule that never trades then earns the rate and has no Sharpe: it did nothing the rate does not do. Off, idle
    cash earns nothing, and a leaderboard run and a paper account take no rate at all.
  - **Standard deviation:** **Sample (n − 1)** at first, or **Population (n)**.

  They move the volatility, the Sharpe and the Sortino of a new backtest, research and evaluation. The rate and its
  interest also move the return, and go with a new leaderboard run and a new paper account or agent (its rate is
  frozen in it at its start). A rule's entries and exits never move.

- **VaR levels:** one to three of 80 %, 90 %, 95 %, 97.5 %, 99 % and 99.5 % (90 %, 95 % and 99 % at first): the
  confidences the [Risk tab](learn:guide-indicators-and-analysis#risk) offers.
- **Resampling and holdout:**
  - **Luck check draws** (200, 500, 1,000 at first, 2,000, 5,000 or 10,000) and **Seed** (0): the
    [luck check](learn:guide-strategies#luck-and-skill)'s resamples; the same seed gives the same result.
  - **Held out** (%, 30 at first, 10 to 50): the last part of the history that Ideas and a new leaderboard run
    never fit on.
  - **Trades a leaderboard row needs** (30, 10 to 200).
  - **Cuts risk: fall against holding's** (%, 50 at first, 10 to 100): the deepest fall a model that "cuts risk" may
    have, as a share of holding's ([the leaderboard](learn:guide-strategies#the-leaderboard)). A run keeps the share
    it started with: a change judges the next run, never the rows already seen.
  - **Robustness check: Sharpe left** (%, 50 at first, 10 to 100): how much of its Sharpe a leaderboard row must keep to
    pass a test of [the robustness check](learn:guide-strategies#the-robustness-check). A check keeps the share it was
    made with.

## Backtests

What the run forms open with: the Strategy tab, Practice and a new agent. A form follows these until one of its
costs is typed; its **Save as my default** writes them here and **Reset to app default** puts the app's back.

![Settings › Backtests](img/settings-backtests.png)

- **Capital and costs:** **Capital** (100,000.00 at first), **Commission** (% a fill, 0.05 %), **A coin’s
  commission** (% a fill, 0.25 %, used on a coin), **Slippage** (bps, 0), **Commission a unit** and **Commission a
  fill** (0), **Measured spread** (**Quoted (bid-ask)**) and **Auction fills** (off). See
  [Costs](learn:guide-strategies#costs).
- **A new strategy:**
  - **Sizing** (**A share of the equity (%)** at first) and **Sizing value** (100): what a new strategy's rules
    open with; a saved strategy keeps its own.
  - **Profile at start-up:** the profile the Strategy tab opens on: **Position** at first, **Day**, **Swing**,
    **Long-term**, or **The last one** (the one used last). An open strategy draft keeps its own.

## Quant

The residual s-score of Sectors › [Residuals](learn:guide-research#residuals) and of the Odds tab's source, the
covariance, optimum and constraints of Sectors › [Portfolio](learn:guide-research#portfolio) and
[ETF lab](learn:guide-research#etf-lab), the tests on a family of strategies, Agents ›
[Ranking](learn:guide-agents#ranking), the Statistics tab's seasonality and the research universe's depth.

![Settings › Quant](img/settings-quant.png)

- **Residual s-score:** **Regression window** (days, 60 at first, 20 to 500; Relations' residuals and Ranking read it too), **Shortest half-life** and **Longest
  half-life** (days, 2 and 30: the band where the s-score is shown; the Odds tab's residual source reads daily bars on
  every plan, an intraday plan's hour the day closed before its session) and **Candidate beyond |s|** (1.25: the rows
  marked in bold). A change that would put the shortest half-life above the longest is not kept. More in [Residual mean
  reversion](learn:residual-mean-reversion).
- **Portfolio:** **Covariance** (**Ledoit-Wolf** at first, **Sample**, **EWMA** or **Yang-Zhang × shrunk
  correlation**), **Expected return** (**Bayes-Stein** at first, or **Sample**), **Covariance window** (days, 252, 60
  to 1,000), **EWMA decay λ** (0.94, 0.5 to 0.999) and **Risk aversion λ** (3, 0.1 to 100). The paper accounts' ERC
  and HRP weights do not read these. More in [Portfolio optimization](learn:portfolio-optimization).
- **Constraints** (QB2b): **Most in one symbol** (of the book, 0.25; above 0 to 1, raised to 1/N), **Gross limit
  (L1)** (× the book, 1.6; 1 to 5: 1 is long-only, 1.6 a 130/30 book), **L2 penalty η** (in average variances, 1;
  0 to 100: 0 is the mean-variance optimum at the risk aversion, a large η 1/N) and **Turnover cost τ** (in average variances, 0.5; 0 to 100).
  The paper accounts' **Capped minimum variance** weighting keeps its own cap of 25%. More in [Constrained
  portfolios](learn:constrained-portfolios).
- **Family of strategies** (QB3): **FDR method** (**Benjamini-Hochberg** at first, or the stricter
  **Benjamini-Yekutieli**), **False discovery rate q** (0.10; 0.001 to 0.5), **SPA and StepM level α** (0.05; 0.001 to
  0.5) and **Mean block** (days, 21; 1 to 252: the bootstrap's mean block, scaled to bars on intraday data). A
  sweep's points, a leaderboard run's rows on each symbol and the ETF lab's settings are each tested as one family
  against their benchmark with Settings › Calculations' draws and seed; the Odds tab's sources take the same FDR
  against the constant. More in [Tests on a family](learn:multiple-testing).
- **Relationships** (QB5, Sectors › [Relations](learn:guide-research#relations)): **Matrix of** (**Returns** at first,
  or **Residuals (QB1)**), **Matrix window** (504 days; 126 to 1,260), **Map nodes** (50; 10 to 200), **Break window**
  (63 days; 21 to 252), **Range coverage** (0.95; 0.8 to 0.995), **Range history** (756 days; 252 to 2,520),
  **Range needs at least** (126 days; 63 to 504, at most the range history: fewer days and a stock has no range),
  **Factor window** (504 days; 126 to 2,520), **Factor regression needs at least** (60 days; 30 to 504) and
  **Significant factor from |t|** (2; 1 to 4: the factor exposure's bold rows and its sentence). A change of the
  range and factor windows marks the stored run as old and starts a new one within 15 minutes; the two factor
  regression fields show at the card's next load. More in [Relationships](learn:relationships).
- **Ranking** (QB8, Agents › [Ranking](learn:guide-agents#ranking)): the horizons tested (**1 d** to **63 d**, 1, 5, 10
  and 21 at first; one to six), **Board horizon** (10 days: one of them), **IC needs at least** (30 stocks a day; 10
  to 500), **Quantiles** (5; 2 to 10), **Cost a side** (10 bps; 0 to 100), **Candidates with odds** (20; 1 to 100),
  **Board size** (10; 1 to 50, at most the candidates with odds), **Most correlation** (0.7; 0.1 to 1), **Regime trend**
  (63 days; 5 to 252), **Stop** (1 σ√h; above 0 to 5) and **Target** (1.5 σ√h; above 0 to 10: under 1.5 times the
  stop, DT5 blocks every candidate on its least reward to risk). The false discovery rate is the family's q above. The
  board's horizon stays one of the horizons, and a board size above the candidates with odds (or candidates under the
  board) moves the other field along. **Calibration bins** (10; 5 to 20): a candidate's probability interval counts
  the past predictions in its bin. More in [Cross-sectional ranking](learn:cross-sectional-ranking).
- **Event studies** (NT5, Sectors › [Events](learn:guide-research#events)): the horizons studied (**1 bar** to
  **63 bars**, 1, 5, 10 and 21 at first; one to six), **Default horizon** (10 bars: one of them, shown first and the one
  **Watch this** follows) and **Occurrences at least** (20; 2 to 1,000: under it a horizon shows its count only). The
  test uses the family's q and mean block above and Settings › Calculations' draws and seed.
- **Research agent** (NT7, Agents › [Research agent](learn:guide-agents#research-agent)): **Holdout** (30 % of the bars; 10 to 50: the
  newest bars the search never sees, set by the first run on a set, side and horizon and kept after), **Candidates a run** (1,000; 50 to 10,000), **Finalists to the holdout** (20; 2
  to 100), **Proposals a run at most** (5; 1 to 20), **Horizon** (10 bars; 1 to 252), **Conditions a candidate at
  most** (3; 1 to 4: every single condition first, then pairs, triples and fours) and **Pairs** (60 % of the
  candidates left after the singles; 0 to 100: the larger ones take the rest). **Run every night** (off)
  runs the agent once a day after the close on the **Nightly set** (the research universe or the trading universe),
  and **Telegram on new nightly proposals** (on) sends what it proposes.
- **Seasonality** (the Statistics tab's [Seasonality](learn:seasonality)): **A cell needs at least** (30 days; 10
  to 200: fewer and a cell has no interval and no test), **Turn of the month** (3 days after; 1 to 5: the month's
  last trading day and that many of the next) and **Marked under Holm p** (0.05; 0.001 to 0.2: its own level, not
  the family's). The tab says which values it used.
- **Research universe** (QB4): **Daily bars from** (the year, 2016 at first; 2016 to 2025): the members of the S&P
  500 since then and how far back Sectors › [Universe](learn:guide-research#universe) loads their daily bars. A later
  year loads less and skips the members that left before it; an earlier one downloads the members again from it.

## Planner

What a new Planner plan starts with (DEF8); a saved plan keeps its own. **Save as my default** on a plan's form
writes here, and **Reset to app default** puts the app's values back.

![Settings › Planner](img/settings-planner.png)

- **Worlds:** **Worlds** (1,000) drawn by Compare and Withdraw, **Retire worlds** (500), **Seed**
  (1; the same seed gives the same worlds), **Block, months** (12) and **Background from worlds** (0: always): a run
  of this many worlds or more goes to the background with progress and Cancel.
- **Inflation:** **Inflation source** (**Assumed**, or **Actual CPI (from 1994)**), **Inflation mean** (%, 2.5),
  **Inflation σ** (%, 0) and **Inflation persistence** (0).
- **Taxes** (%): **Early study-fund tax** (47). The gains and dividend rates are in [Tax](learn:guide-settings#tax).
- **Study fund** and **Provident fund:** each one's **Ceiling** (₪18,854 and ₪81,711), **Management fee**
  (0.55 % and 0.64 %) and **Deposit fee** (0).
- **Retirement:** **Retirement age** (67) and **Provident fund at retirement** (**Lump sum** or **Annuity**).
- **What counts as better:** a new scenario's **Objective** (**End value**) and its parameters: **Discount rate %**
  (2), **Weight of what is left** (0.5), **Risk aversion γ** (2), **Drawdown penalty λ** (1) and **Slope over last
  years** (5). A saved scenario keeps its own (see [What counts as better](guide-planner#what-counts-as-better)).

## Equity

What a new Equity plan and a chart's first Equity compare panel open with, and how the Equity results are shown
(DEF9). The Planner's Equity tab follows these until one of its fields is typed; its **Save as my default** writes
them here and **Reset to app default** puts the app's back; **Reset inputs** puts every field back on them. A plan
already set keeps the values typed in it; the stocks, the salary and the savings are always the plan's own.

![Settings › Equity](img/settings-equity.png)

- **A new plan:** **Salary growth** (0 % a year at first), **Credit points** (2.25), **Start, years back** (5) and
  **Start month** (January): the first ESPP offering and the first RSU grant start then (1 January five years
  ago), **Compared index** (SPY), **National Insurance and health on the work income** (on) and **Cost linked to** (the
  share's currency, or the CPI: what the law moves a lot's cost by until the sale). The real portfolio's employer shares and
  goals use this **Cost linked to** too.
- **ESPP:** **Contribution** (15 %), **Discount** (15 %), **Offering, months** (6), **Hold, years** (3, under
  **After a number of years**), **The $25,000 a year limit** (on), **Leftover** (carried), **Track** (section 102 with a trustee),
  **The 24 months start at** (the purchase) and **ESPP sale** (at the end of the 24 months).
- **RSU:** **Grant** (10,000), **Grants** (5), **Vest, years** (4), **Cliff, months** (12), **Hold, years** (3),
  **Grant in** (a value), **Vests** (every quarter) and **RSU sale** (at the end of the 24 months).
- **Worlds:** **Worlds from** (simulated), **Drawn months** (block bootstrap), **Equity worlds** (1,000), **Equity
  seed** (1), **Equity block, months** (12), **Years from the start** (10), **Stock mean** (7 % a year), **Stock
  volatility** (30 % a year) and **Estimate the stock from its history** (on: the two above are used only when it
  is off). A run of the Worlds always goes to the background, as before.
- **Tax and Market:** **Assumed CPI** (2 % a year): after the known tax years, National Insurance's limits (from 2027) and the tax amounts (from 2028) move by it, in a new run of an Equity plan and in the year's tax, which
  names the CPI it used; the Worlds keep each world's own CPI. **A new Market plan adds the Equity sales** (off):
  a Market plan made after it is on (**Reset inputs** on the Market tab) has **Add the Equity tab's sales as
  deposits** on.
- **The chart's Equity compare:** the panel's **Discount** (15 %), **Lookback, months** (6), **Capital rate** (25
  %), **Marginal rate** (47 %), **Amount** (10,000), **Compare 24 months start at** (the purchase), **Unit** (%) and
  **Net of tax** (on); the Sweep's **Sweep months back** (60: a date axis runs from this many months before the
  last bar to it), **Sweep step** (5 trading days), **Sweep holding, months** (24) and **Sweep metric** (ESPP −
  regular). A chart's panel takes them the first time it opens; a chart that opened one, and a saved layout, keep
  their own. The panel's **Save as my default** and **Reset to app default** write them.
- **Display:** **Show the concentration line** (on) at **Concentration line %** (10 %) on the Worlds'
  concentration charts, **Worlds values first** (**Real**) and **Equity opens on** (**ESPP**, or **RSU**,
  **Together**, **Worlds**, or **The last one shown**, remembered in this browser).

## Portfolio

The real portfolio's rebalancing plan, its tax and its risk (XY14 and XY15). An account's fee and tax exemption are
its own (**Fees & tax** on the Portfolio page); the rates, the capital gain's base and the loss rules are in
[Tax](learn:guide-settings#tax).

![Settings › Portfolio](img/settings-portfolio.png)

- **Rebalancing plan:** **Smallest trade** (₪1,000) and **Largest fee** (1% of the trade): a planned trade below
  the one, or whose fee is a larger share, is left out.
- **Risk:** **VaR level** (95%), and the rules' thresholds: **One holding above** (20%), **One currency above**
  (70%), **One sector above** (40%), **One holding's share of the VaR above** (30%), **The five largest together
  above** (60%) and **A group farther from its target than** (5 percentage points).
- **Messages:** a switch for each rule of the [Risk tab](learn:guide-portfolio#risk) and for the ledger's health. On at
  first: **Largest holding**, **US assets** and **Ledger health**; off: **Largest currency**, **Largest sector**,
  **Largest share of the VaR (Normal)**, **The five largest together** and **Farthest from its target**. A rule that was
  crossed writes one message and writes again only once it was below its threshold by **Again only once below by** (1
  percentage point, and never more than half the threshold; the US assets below $57,000). **A typed balance or price is
  old after** (90 days) is for the ledger's health. **Telegram too** (off): its message says only that a rule was
  crossed, with no amount, security or account.
- **Theses:** **Review a thesis after** (12 months): how long until [Today](learn:guide-chart#today) asks whether a
  [thesis](learn:guide-portfolio#theses) still holds, when you pick no day of your own.
- **Goals:** **Odds a goal should have** (80%), for the monthly deposit the [Goals tab](learn:guide-portfolio#goals) shows,
  and **Cautious yearly growth above prices** (3%), the average its cautious odds take when the past's was higher.

## Tax

Every tax choice in one place: the real portfolio's **Income & tax** tab uses them at once, and the Planner in its
next run. Everything here is an estimate, not tax advice.

![Settings › Tax](img/settings-tax.png)

- **Rates:** **Gains tax** (25%) and **Dividend tax** (25%). A new Planner plan opens with them; a saved plan keeps
  its own. **Interest tax, dollars** (25%) and **Interest tax, shekels** (15%) are what the real portfolio's interest on cash
  pays: dollars count as linked to a currency, and shekels as not linked.
- **A sale's gain:** **Capital gain** in the real portfolio: **By the law (the CPI or the dollar)** at first, or
  **Nominal**.
- **Surtax:** your taxable income of each year without the real portfolio (a salary, rent, other capital income), from
  next year's, **Income in 2028** in 2027, back to 2022's. Above the yearly threshold (₪721,560 from 2024 to 2027) every shekel
  pays 3%, and from 2025 capital income that is itself above it 2% more.
  - **An empty year** takes the last income typed before it, and its field says of which year. Before the first one typed the
    surtax is not counted, and the screens say so.
  - **0** is a year with no other income, and the years after it take it too until another is typed.
  - **With an income,** the year's tax counts the surtax, also after the year is over. This year's is also in a simulated sale, the
    rebalancing plan and the value if sold.
  - **Next year's** moves [Now, or wait](learn:guide-portfolio#now-or-wait) alone until 1 January, and only once this year has an
    income. Then it is the year's, with nothing to type again.
- **A study fund above its ceiling:** **Tax a study fund’s nominal gain above its ceiling, not the real one** (off). Off, the
  Planner's savings vehicles pay 25% on the gain above prices, as the law says; ticked is stricter. On ₪10,000 above the
  ceiling for 10 years at 7% a year with prices up 2.5% a year, it is ₪2,418 of tax and not ₪1,718.
- **A year's losses:** the **Loss rules**, in one click or rule by rule:
  - **Strict:** a loss counts against the same year's gains only: no dividend tax comes back and nothing is carried
    on. Turn off **Set losses against gains** and no loss counts at all: every gain is taxed whole.
  - **By the law** (at first): Income Tax Circular 10/2025. A loss from abroad is spent first on gains and dividends
    from abroad, then a loss is set against the year's gains and its dividends taxed in Israel, what an Israeli fund
    paid out takes no loss, and the rest is carried on.
  - **Lenient:** the year's losses are one pool against every gain and dividend, an Israeli fund's payouts too. It
    can show less tax than the law.
- **The six rules:** **Set losses against gains**, **Losses from abroad go first against income from abroad**, **Set
  losses against dividends too**, **Also against what Israeli funds paid out**, **Carry the rest to later years** and
  **Credit foreign tax only on the part of a dividend the losses left**. The last one is off in all three modes: all the
  tax withheld abroad on a year's dividends stands against Israel's tax on what the losses left of them. Ticked is stricter:
  of ₪10,000 with ₪1,500 withheld abroad and a loss of ₪4,000, Israel takes ₪600 and not ₪0. Changing one makes the mix **Custom**; a rule that depends on another is grey while that one is off.
- **A loss bought back:** what a loss is to the tax when units of its symbol were bought near the sale, in any of your
  accounts: **Counted as any other**, **Counted, and marked “At risk”** (its rows then say the tax without it too) or
  **Not counted**. **Near: days before or after the sale** is 7 at first (0 to 60; 0 is the same day). Choosing Lenient,
  By the law or Strict sets it to the first, the second or the third. No official text found names a number of days:
  the assessing officer looks at why the sale was made (section 86), so the days are your own caution, and a purchase
  after them does not make a loss safe. Only the real portfolio has it, for every year: with **Not counted** an
  earlier year's tax may rise.
- **A sale of the year’s last days:** **Your bank counts a sale by** is **Not known** at first. Ask your bank whether it reports a
  sale on 31 December by **The day of the trade** or by **The day it settles**. The answer changes only the last day shown and its
  warnings ([the tax year](learn:guide-portfolio#the-tax-year), the year-end list, Simulate sale), and never an amount: ChartLab
  counts a sale in the year of its trade.
- **Year-end list:** **Smallest saving listed** (₪100 at first): the
  [year-end list](learn:guide-portfolio#the-year-end-list) shows a holding that saves at least this and more than its
  fee, and **Now, or wait** one that waiting changes by this.
- **Now, or wait:** what [its table](learn:guide-portfolio#now-or-wait) takes for the later sale, beside next year's income above. No other amount reads these.
  - **Longest wait shown, in days** (365 at first).
  - **Yearly rate for an advance put off:** empty, the Bank of Israel's last rate.
  - **Yearly inflation until a later sale** (0 at first): raises the cost of a holding in shekels until then.
- **Half-year report:** for sales with no Israeli tax withheld ([the tax
  papers](learn:guide-portfolio#papers-for-the-tax-return)). **Losses the half-year advance counts**:
  - **By the guidance** (at first): the losses not used yet, of these accounts and of earlier years. A loss at a bank that
    withholds tax is not counted, and the papers say how much it would take off the advance with the assessing officer's
    approval.
  - **Lenient:** those losses too, as if approved.
  - **Strict:** only the losses of the same half-year.

  A loss the rules above do not count is not counted here either. **Remind in Today: days before the report** is 30 at
  first (0 to 90; 0 is no reminder).
- **What they reach:** the tax by year of the real portfolio with all that stands on it (a simulated sale, the value if
  sold, the rebalancing plan), and of a Planner plan taxed every year (its result says which rules it used). Where no
  year is closed: with **Set losses against gains** off, Withdraw forgets a month's loss before the next month's sale (the sales of one month still
  count as one), and at each new year when **Carry the rest to later years** is off; a plan taxed once at the end does not change. The rules and their arithmetic:
  [Tax by year](learn:tax-years).

## Agents

What a new paper account, a new board and the paper service start with. An account already started keeps its own
definition, and a board made before keeps its numbers: a change here applies to what is made after it.

![Settings › Agents](img/settings-agents.png)

- **A new account:** **Account capital** (₪100,000.00 at first) and **Portfolio target volatility** (10 %, a
  portfolio's and a paper agent's risk-parity weighting); **Limits of** a profile (**Position** shown first) and
  its [limits](learn:guide-agents#limits-and-the-kill-switch), each on or off. **Start account**, **Start
  portfolio** and **New agent** open with these (a portfolio takes the strictest of its profiles' limits); their
  **Save as my default** writes them here and **Reset to app default** puts the app's back.
- **Recommendations:** **Recommendations a board** (5, 1 to 20): each ticket is sized on the capital over this
  count; **Board capital** ($100,000.00) and **Board target volatility** (10 %, the board's risk-parity
  portfolio); **Show the meta-label filter** (on): off, no ticket shows the filter's line, the Filter card is
  hidden and nothing is computed for it.
- **The paper service:** **Checks every (seconds)** (30): how often the service and the Accounts tab look again;
  **Background always, from the Windows sign-in** (on, NT1): the hidden backend
  ([Running the live accounts](learn:guide-agents#running-the-live-accounts)) runs around the clock, every day, so
  alerts reach [Telegram](#notifications) while ChartLab is closed. Off, **Background from** (15:00) and
  **Background hours** (9) are its weekday hours. The task takes the change when it is installed again with
  `.\scripts\install-agents.ps1`.
- **Meta-label filter:** **Events a model needs** (50), **Events a variable for GAM** (10), **Up to GAM above** (12)
  and **Down to linear below** (8): the [filter](learn:guide-agents#the-meta-label-filter)'s minimums. Each EPV field
  is held between the others (down ≤ GAM ≤ up). Other values make another filter, kept beside today's.

## Claude

Which Claude model and effort each task asks with, how long an answer may be, the chat's limits, and a monthly
budget. The key stays
in `.env` and never leaves the backend; this section only says whether one is set.

![Settings › Claude](img/settings-claude.png)

- **Each task:** a **Model** (Claude Opus 5.5 at first, Sonnet 5.5 or Haiku 5.5) and an **Effort** (medium at first;
  low, medium, high, xhigh or max) for **Strategy text to rules**, **Ideas**, **Research**, **Leaderboard**,
  **Agent reviews**, **Why this ticket** and **Chat** (the [chat panel](learn:guide-skills#the-chat-panel)). The
  picker by each Claude button starts at its task's and can change them for one answer; **Why** and the chat ask
  with their task's.
- **Longest answer** (16,000 tokens, 4,000 to 21,000): an answer cut at this length is billed, counted and says
  so.
- **Chat** (from the next answer): **Tool calls an answer** (8, 1 to 20; past it Claude answers from what it read),
  **Proposals an answer** (5, 1 to 10), **Research runs a day** (10, 0 to 50: the runs the chat starts on a UTC
  day) and **Conversations kept** (200, 20 to 1,000: a new conversation past it deletes the oldest; a line under
  the field says how many the next one deletes).
- **Monthly budget:** **Stop Claude above a monthly budget** (off at first) and **Budget a month** ($20.00 when
  turned on, $1 to $1,000). Once the month's estimated spend reaches it, no call goes to Claude until the next
  month or a higher budget. Below it, the month's spend, by task and by model.
- **The meter:** under every Claude button, "This month: $0.42 of $20.00 · 7 calls". Each answer's cost is
  estimated from list prices as it comes back and kept in `app.db`; an answer of a model the app does not price
  makes the sum "at least". The month is the calendar month of [Dates & time](#dates-time)'s zone (UTC when it is
  the exchange's).

## Notifications

Telegram, and where each kind of alert rings (NT1, ADR 0162). The bot's token and your chat id live only in `.env`
(`.\scripts\telegram-setup.ps1` sets them: paste the token from BotFather into Notepad, then send your bot a
message; the script finds the chat and sends a test). This section never shows them.

![Settings › Notifications](img/settings-notifications.png)

- **Telegram:** its state (**Not set up**, **Set up and sending**, **quiet hours now**, **the last message failed**
  with the reason, or off with `OFFLINE=1`), the last message's time, and today's sent, waiting, stale, unconfirmed
  and refused messages. **Send alerts to Telegram** (on); **Send a test message** sends one now (no quiet hours, no
  limit). Messages go only while the backend runs: [Agents](#agents)' **Background always** keeps one running.
- **Quiet hours:** **Quiet hours** (on), **Quiet from** (00:00) and **Quiet to** (07:00), in
  [Dates & time](#dates-time)'s zone. What rings meanwhile waits and goes as one summary when they end;
  **Drop what rings in quiet hours** (off) drops it instead.
- **Limits:** **Messages a day** (50, 1 to 1,000): at the limit one message says so, and the day's other alerts are
  not sent (they stay in the Alerts tab). **Stale after (hours)** (6, 1 to 48): a message not sent by then is not sent (quiet hours are not counted).
  A message whose answer was lost is **unconfirmed** and never sent again, so nothing arrives twice.
- **ChartLab's own messages:** **Say when ChartLab is back after a gap** (on) and **Gap of (minutes)** (30): after
  the backend was off or the computer slept this long, one message says for how long and how many alerts are
  active. **A daily "alive" message** (on) at **Alive message at** (08:00).
- **Watchers** (NT2): **Watcher × symbol pairs** (1,000, 10 to 10,000): a save over it is refused; **Re-arm after
  (bars)** (3, 1 to 50): a new watcher's re-arm; **Research check at** (06:00, this zone): when the research
  universe's watchers run after each NYSE session ([Watchers](learn:guide-chart#watchers)); **Board prices every
  (s)** (2, 1 to 30): how often the [Watch board](learn:guide-chart#the-watch-board)'s prices move.
- **Follow-ups** (NT4, [Follow-ups](learn:guide-chart#follow-ups)): **Follow every watcher's firings** (on) and the
  default plan (**Side**, **Horizon**, **Counted in**, **Benchmark**, **Stop**, **Target**, **Exit condition**: None or
  When the rule turns false), used by every watcher without its own; **Check-ins after** (1h, 1d, 1w: up to six
  delays of a count and m, h, d or w, in trading time; the exit always sends one); **Record's fewest trades** (20);
  **Keep closed (days)** (0: forever); the half spread assumed a side where Alpaca measures none (outside the regular
  hours too), **US** (0.02%), **TASE** (0.10%) and **Crypto** (0.05%); the benchmarks, **US** (SPY), **TASE**
  (^TA125.TA) and **Crypto** (BTC-USD); **Money amounts in messages** (on: a unit's profit after the returns).
- **Notification centre** (UT4, [The notification centre](learn:guide-chart#the-notification-centre)): **Keep
  notifications (days)** (365, 1 to 365): older messages are deleted. The centre keeps every message whatever the
  channels below say.
- **Channels:** for each kind of alert (**Price**, **Indicator**, **Time of day**, **Opening bell**, **% move**,
  **ORB trigger**, **Correlation break**, **Alert my plan**, **Drawing**, **Watcher**, **Follow-up**: its check-ins,
  Telegram only, and none for a row muted on the [watch board](learn:guide-chart#the-watch-board)) **App** (the message in the app),
  **Sound**, **Browser** and **Telegram**, all on at first. App, Sound and Browser also need [General](#general)'s
  own switches. A new alert's **Send to Telegram** starts from its kind's.

A message is plain text in English: the symbol, what was met, the price and its time, how late, and "Condition met,
not a recommendation; paper only." Telegram is reached only at `api.telegram.org`, only by the backend.

## Indicators & drawings

![Settings › Indicators & drawings](img/settings-tools.png)

- **Drawing tools:** **Magnet** (Off, **Weak** near a bar's price, **Strong** always a bar's price) and **Stay in
  drawing mode**, the same switches as the [drawing toolbar](learn:guide-chart#the-drawing-toolbar). They, the
  last tool of each toolbar group and the Icon tool's icon are kept in `app.db`.
- **Recent symbols in search** (0 to 20; 10): how many of the symbols last opened on the chart
  [symbol search](learn:guide-chart#symbol-and-compare) lists first; a smaller number drops the oldest at once, and 0
  keeps none and records nothing.
- **Favourite indicators:** the ones starred in the [indicators dialog](learn:guide-indicators-and-analysis#the-indicators-dialog),
  also kept in `app.db` with the recently added ones.
- **My indicators:** an indicator's **Save as my default** (its
  [settings panel](learn:guide-indicators-and-analysis#indicator-settings)) keeps its inputs and its lines' style
  (colour, width, line style, shown or hidden); only what differs from the indicator's own defaults is kept and
  listed. A new one of that indicator, from Indicators, the command palette or the chart menu, opens with them;
  one already on a chart, in a saved layout or in the default chart keeps its own values. Each entry's inputs and
  lines can be changed here, within the indicator's limits, or **Delete**d (with **Undo**).
- **My drawing tools:** a drawing's **Save as my default** keeps its colour, line width and line style, a
  rectangle's fill and a text's size; the next drawing of that tool starts with them, and the drawings already
  made keep theirs. Each entry can be changed here or **Delete**d (with **Undo**).

With nothing saved, each list says where to start. A value out of an indicator's limits is not saved.

## My defaults

A form's **Save as my default** keeps its current values as the ones it opens with; **Reset to app default**
forgets them and puts the app's own back in the form. The app's defaults never change: yours are a layer above
them, checked against the same limits. This section lists what you saved, to read, change or **Delete** (with
**Undo**); with nothing saved it says where to start.

- **Risk tab** ([Risk](learn:guide-indicators-and-analysis#risk)): **Position**, **Side** and **Confidence**.
- **Setup history** ([the History tab](learn:guide-indicators-and-analysis#setup-history)): **Setup**,
  **Opening range (minutes)**, **Commission** (%), **Slippage** (bps) and **Spread**.
- **Exit rules** ([the Plan tab](learn:guide-indicators-and-analysis#trade-plan)): **Stop rule**, **Stop distance** (%)
  and **K × ATR(14)**.
- **Trade plan** ([the Plan tab](learn:guide-indicators-and-analysis#trade-plan)): **Account** and **Risk** (%), what a
  new plan opens with.

The Strategy tab's costs are saved in [Backtests](#backtests).

The indicators' and the drawing tools' my defaults are in [Indicators & drawings](#indicators-drawings).

## Storage

The backups of `app.db` and `bars.db` ([Backups](learn:guide-data#backups)): the newest of each, how many are kept
and where, the second folder, a warning when the last one failed or is two days old, and **Back up now**. Every
field below applies at once.

![Settings › Storage](img/settings-storage.png)

- **On disk:** the size of `app.db`, `bars.db` and the backups.
- **Clear the bars cache:** the bars that can be downloaded again go; Yahoo's intraday bars older than Yahoo still
  serves stay (only a [backup](learn:guide-data#backups) has them), and so do the daily bars of a symbol that stopped
  trading, the strategies, accounts, settings, order flow, auctions, news and every other table. It asks first (unless **Ask before** is **Never**), and
  **Undo** in the message puts the bars back until ChartLab is restarted. `bars.db` keeps its size until the next
  start; the space then goes to new bars.
- **Back app.db up:** **When a day old** at first, or once a day from an hour (**From 03:00**).
- **Keep daily** (7), **Keep weekly** (4) and **Keep monthly** (12): the `app.db` backups kept.
- **Back bars.db up:** **Weekly** at first, **Daily**, **Monthly** or **Never**; **Keep bars.db backups** (2).
- **Second backup folder:** where each `app.db` backup is copied too, best on another disk or a folder OneDrive
  syncs. It must be a full path, outside the data folder, and writable: one that is not is refused with the reason
  and the folder saved before stays. Empty: `BACKUP_DIR` from `.env`. Beside it, whether the copies there are
  **encrypted**; `.\scripts\backup-password.ps1` sets the password ([Backups](learn:guide-data#backups)).
- **Encrypt the old copies:** shown when a password is set and the second folder still has copies made before it. Each
  one is deleted only after its encrypted copy was opened and compared; one that fails stays, and the reason is shown.
- **Memory a request may use** (2 GB): a run that would need more is refused before it starts.
- **Bars a strategy run reads** (250,000): a new backtest, research run, sweep, walk-forward, Ideas or setup
  history reads its newest bars up to this and records the number; a saved run keeps its own.
- **This browser:** what ChartLab keeps in this browser (each `chartlab.*` key and its size), and **Forget local
  layout state**: the panels' widths, the folds and the last Equity worlds result go (never the settings, the
  layouts or `app.db`), with **Undo**; under **Ask before** = Bulk removals or Always it asks first.

## Keys & privacy

![Settings › Keys & privacy](img/settings-privacy.png)

- **Keys:** each key ChartLab can use (**Alpaca market data**, **Anthropic (Claude)**, **Tiingo**, **Telegram
  bot**, **Backup password**), what it is for, and **Set** or **Not set** with the command that sets it (`.\scripts\alpaca-keys.ps1`
  for Alpaca, `.\scripts\telegram-setup.ps1` for the bot's token and chat id, `.\scripts\backup-password.ps1` for the backups; the others are a line in `.env`). A key lives only in `.env` on this computer: no screen, export, diagnostics or log shows it.
  [Market data](#market-data) shows the same state beside each provider.
- **What leaves the machine:** each place the backend sends something, its host, what is sent and when, and the
  key it uses: Yahoo Finance, Alpaca's market data and stream, Tiingo, the Bank of Israel, Anthropic and Telegram
  (the alert messages you set up, at `api.telegram.org`). Claude is
  sent a task's prompt (symbols, numbers and your own words where the task takes them) only when you ask; a prompt
  is checked against the keys before it goes. A chat sends your questions, the screen's context while **This
  screen** is on, and the answers of the tools Claude calls, which include your journal's notes and the paper
  accounts; each call shows in the conversation. Nothing else leaves the computer, but for what a [phone you
  paired](learn:guide-phone) reads from it, over your own private network.
- **Let Claude read my real portfolio:** off at first. On, the chat and the MCP server (Claude Desktop) get the
  portfolio's read tools: accounts, holdings, transactions without their notes, value and returns, allocation, risk,
  income and tax, and the rebalancing plan and a simulated sale (computed, nothing written). Off, those tools do not exist in either; the
  skills never read the ledger. Claude Desktop reads its list of tools when it connects: restart it (with
  ChartLab running) after turning this on. Off, the portfolio tools' answers earlier in a conversation are withheld
  from its next turns, but what Claude wrote from them stays in it: start a new conversation to leave that out. Nothing writes to the ledger either way ([The real
  portfolio](learn:guide-portfolio#the-ledger-elsewhere)).
- **Log level:** **As .env says** (`LOG_LEVEL`, INFO at first), **DEBUG**, **INFO**, **WARNING** or **ERROR**,
  for the backend's log in the terminal (ChartLab's lines and the server's request lines); it applies at once, with
  no restart. No level logs a key.

## Phone

![Settings › Phone](img/settings-phone.png)

The way in for a phone that reads ChartLab and changes nothing ([On the phone](learn:guide-phone)). Before
`.\scripts\phone-setup.ps1` ran, its command. After it: **Show a code**, which pairs one phone within five minutes, and
**Paired phones**, each with when it was last seen and **Disconnect**.

## About

![Settings › About](img/settings-about.png)

- **Versions:** ChartLab's, Python's and Lightweight Charts', the **Commit** of the code that runs (its first 12
  characters), the **app.db schema** (the version of `app.db`'s layout, [Upgrades and
  rollback](learn:guide-data#upgrades-and-rollback)), and the **Data folder** (`app.db`, `bars.db` and the backups
  are in it).
- **Copy diagnostics:** copies, to paste into a bug report, the versions, the commit, `app.db`'s schema version, the operating system, the data folder,
  which keys are set (yes or no, never a key), Offline and the providers, the log level, and every setting that
  differs from the app's defaults. The last change is saved first; a saved document this version cannot read is
  said so (`settings_readable`), with the defaults in its place.

The chart library's attribution: "TradingView Lightweight Charts™ — Copyright (c) 2025 TradingView, Inc.", a link to
**tradingview.com** and its licence (**Apache License, Version 2.0**). The charts draw no logo of their own; the
licence asks for this notice and the link where you can see them, here and as **Charts by TradingView** at the
bottom bar's right end (ADR 0101).
