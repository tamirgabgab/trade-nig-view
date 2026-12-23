"""The guide's text for round FL1 (chart.md); every old text must be found exactly once."""
import re
G = '/home/user/trade-nig-view/docs/guide/'
def sub(name, pairs):
    p = G + name; s = open(p, encoding='utf-8').read()
    for a, b in pairs:
        assert s.count(a) == 1, (name, s.count(a), a[:90])
        s = s.replace(a, b)
    open(p, 'w', encoding='utf-8').write(s)

sub('chart.md', [
# Views: the title, a page in its own window
("""  Portfolio): the open page's icon and name. A click opens a menu of the five pages; the open one is ticked.
""", """  Portfolio): the open page's icon and name. A click opens a menu of the five pages; the open one is ticked.
- **The window's title:** on the chart, the symbol with its last price and the day's change (`NVDA 834.34 +2.85% ·
  ChartLab`), so the price is seen on the taskbar and in Alt+Tab; on a page, the page's name. Unread notifications
  put their number in front (`(3) …`), as on the bell. It never holds an amount or a holding of yours.
- **A page on a second screen:** `Ctrl+K`, type **new window** and pick a page (**Open portfolio in a new window**):
  it opens in a window of its own, to be put on another screen, and the chart stays where it was.
"""),
# Search: names, recent, pairs
("""- **Symbol search** (the ticker, e.g. `AAPL`): opens the search. Typing any letter or digit on the chart opens it
  too, with that key already typed.
""", """- **Symbol search** (the symbol, e.g. `AAPL`): opens the search. Typing any letter or digit on the chart opens it
  too, with that key already typed.
  - An index, a future, a currency or a coin goes by one short name on every screen: SPX for Yahoo's `^GSPC`, BTC for
    `BTC-USD`. The search finds it by both.
"""),
("""  - **Recent:** with the box empty, the last 10 symbols you charted come first, newest on top (saved in `app.db`);
    **Clear recent** in the footer empties the group.
""", """  - **Recent:** with the box empty, the last 10 symbols you charted come first, newest on top (saved in `app.db`),
    without the ones you only passed [from the keyboard](#the-watchlist); **Clear recent** in the footer empties the
    group.
"""),
("""    synthetic symbol (`SYN:AAPL_SPY`, shown as `AAPL/SPY`), drawn as a line; typed again, it opens the saved one. An
    exact ticker wins (`BRK-B` is Berkshire, not BRK minus B). More in
""", """    synthetic symbol (`SYN:AAPL_SPY`, shown as `AAPL/SPY`, by its legs' short names: `SPX/QQQ`), drawn as a line;
    typed again, it opens the saved one. An exact ticker wins (`BRK-B` is Berkshire, not BRK minus B). More in
"""),
# Alerts from a list
("""- **Alert** (`Alt+A`): **Create alert on** the active chart's symbol.
  - **Watch:** **Price**, or any output of an indicator on the chart (not on a second interval), or one of the
    clock's kinds (below).
""", """- **Alert** (`Alt+A`): **Create alert on** the active chart's symbol, or on any symbol from [its
  menu](#the-symbol-menu).
  - **Watch:** **Price**, or any output of an indicator on the chart (not on a second interval; only for the chart's
    own symbol), or one of the clock's kinds (below).
"""),
("""  - The groups and rows as in the [screener](#the-screener), the gates and **until** too. The fields are a daily bar's, so on other bars only
    **Price** (the bar's close) is offered with the indicators; OBV and Anchored VWAP (they read the whole history),
""", """  - The groups and rows as in the [screener](#the-screener), the gates and **stays true until** too. The fields are a
    daily bar's, so on other bars only
    **Price** (the bar's close) is offered with the indicators; OBV and Anchored VWAP (they read the whole history),
"""),
# Replay, undo
("""- While replaying, the intervals, the minute menu, the range buttons and the grid are locked; changing the symbol
  ends the replay. A replay is not saved.
""", """- While replaying, the intervals, the minute menu, the range buttons and the grid are locked, and the keys that go
  through the watchlist are off; changing the symbol ends the replay. A replay is not saved.
"""),
("""  - Changes of the same kind within 0.6 s are one step; up to 100 steps per chart.
""", """  - Changes to the indicators, or to the drawings, within 0.6 s are one step, and so is a run of symbols you went
    through [from the keyboard](#the-watchlist); up to 100 steps per chart.
"""),
# Several charts, layouts
("""- **The active chart** has the outlined frame. A click in a chart, or `Alt+1` to `Alt+4`, makes it active; the
  toolbar, the sidebar, the shortcuts, undo and replay act on it.
""", """- **The active chart** has the outlined frame. A click in a chart, or `Alt+1` to `Alt+4`, makes it active; the
  toolbar, the sidebar, the shortcuts, undo and replay act on it. [A symbol's menu](#the-symbol-menu) puts it in any of
  the charts, or beside the only one.
"""),
("""  saved**. A layout is saved a second after every change and when the page is hidden.
""", """  saved**. A layout is saved a second after every change and when the page is hidden. A window that has shown only
  pages saves none, so a page on a second screen does not undo what you did on the chart.
"""),
("""section of a failed backup, or the view a toast was shown on. Undo itself stays in the toast.""",
 """section of a failed backup, or the view a toast was shown on. Undo itself stays in the toast."""),
("""unread messages; every window shows the same, a few seconds apart.
""", """unread messages, also in front of the window's title; every window shows the same, a few seconds apart.
"""),
# The watchlist
("""  (sorted, dragging is off).
  - A note icon after the symbol marks one with [a note](#the-chart-area); its tooltip shows the note.
  - Right-click a row: **Add note…** (or **Edit note…**), **Set as the ESPP stock** or **Set as the RSU stock**
    (**Clear the … stock** once it is; Planner › Equity), remove it, or move it to another section (a synthetic symbol
    also has Edit and Delete); right-click a section's title: rename it, or remove it (its symbols stay).
- **Day's change** tiles: the list's symbols coloured by the day's change (full colour at ±3 %); a click charts
  one. Settings turns them off.
""", """  (sorted, dragging is off).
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
"""),
("""  day it was last changed, and **Add note** or **Edit note**.

### Data window
""", """  day it was last changed, and **Add note** or **Edit note**.

### The symbol menu

A right-click on a symbol opens the same menu in every list: the watchlist, Today, Markets, Sectors, the Screener, the
Watch board, Scan, the agents' recommendations, positions and trades, and the Portfolio's holdings. From the keyboard:
`Shift+F10` or the Menu key on the symbol.

- **Open on the chart**.
- **Open in chart 2 (MSFT)**, one for each other chart of the grid, named by the symbol it shows; with one chart, **Open
  beside the chart** puts a second one beside it. Off during a bar replay, and not there while **Sync symbol** is on
  (every chart would take the symbol).
- **Create alert…** opens the [alert's dialog](#alerts) on this symbol, over the page you are on, with its last price as
  the level.
- **Add note…** or **Edit note…:** [your note](#the-chart-area) on it.
- **Add to Default** (the open watchlist's name) puts it at the end of the list; not there when the list has it, or is
  an account's holdings. From the Portfolio only the symbol goes, no quantity and no cost. A watchlist is not part of
  the ledger: Claude can read it without the switch in Settings › Keys & privacy.
- **Copy SPX** copies the name as it is shown.

Elsewhere, and on a symbol the chart cannot open, the browser's own menu opens.

### Data window
"""),
# Today
("""- **Movers:** the watchlists' symbols that moved most from the previous close, up to 8 (a row opens its chart).
""", """- **Movers:** the watchlists' symbols that moved most from the previous close, up to 8, each with its company's name
  and a line of its last 20 closes (a row opens its chart).
"""),
# The screener
("""- **until (LK7).** A row that is below or above a number can keep holding **until** another one: `RSI 14 < 30`, **until
  >** 35 turns true under 30 and stays true, at 33 too, until RSI is over 35. It ends the flicker of a value that moves
  around one number. It looks back 100 bars for the last bar outside the two numbers; with none, the row is undecided.
  Changing the row's number to one past **until** moves it along; another operator takes it off.
""", """- **stays true until (LK7).** A row that is below or above a number can keep holding until another one: `RSI 14 < 30`,
  **stays true until >** 35 turns true under 30 and stays true, at 33 too, until RSI is over 35. It ends the flicker of
  a value that moves around one number. It looks back 100 bars for the last bar outside the two numbers; with none, the
  row is undecided. Changing the row's number to one past the second moves that one along; another operator takes it
  off.
"""),
("""  stopped). The result: a row per symbol that passes with every value its rows read; a header sorts by its column
  (again: the other way); a symbol opens its chart. **Add to …** puts the symbols shown in the watchlist on the
""", """  stopped). The result: a row per symbol that passes, with a line of its last 20 closes and every value its rows read;
  a header sorts by its column (again: the other way); a symbol opens its chart, and a right-click on it [its
  menu](#the-symbol-menu). **Add to …** puts the symbols shown in the watchlist on the
"""),
("""- **Saved screens:** **Name** and **Save screen** keep the groups and the source (a name that exists is replaced,
  with Undo); **Saved** loads one with its last whole run and when it was computed; **Rename**; **Delete** (with
  Undo). They are in `app.db` (so in the backup) and in the settings file's **Export…**/**Import…**, merged by
  name; the results stay out of the file.
""", """- **Saved screens:** **Name** and **Save screen** keep the groups and the source (a name that exists is replaced,
  with Undo); **Saved** loads one with its last whole run and when it was computed. The `⋯` beside them (**Saved screen
  actions**) renames the open one to the name typed in **Name** (**Rename to “…”**) or deletes it (**Delete “…”**, with
  Undo). They are in `app.db` (so in the backup) and in the settings file's **Export…**/**Import…**, merged by
  name; the results stay out of the file.
"""),
("""- **The columns:** **Watcher**; **Symbol** (a click opens it on the chart at the watcher's bars, with the indicators its
  rows read); **State**: **Met**, **Not met**, **Fired** (its last check fired), **Cooling down (N bars left)**,
""", """- **The columns:** **Watcher**; **Symbol** (a click opens it on the chart at the watcher's bars, with the indicators its
  rows read; a right-click, [its menu](#the-symbol-menu)); **State**: **Met**, **Not met**, **Fired** (its last check fired), **Cooling down (N bars left)**,
"""),
# CSV
("""- **The headers** are the API's English field names; a text cell that starts with `=`, `+`, `-` or `@` gets an
""", """- **The symbol** is the data's own (`^GSPC` where the screen says SPX), so a file can be matched with others.
- **The headers** are the API's English field names; a text cell that starts with `=`, `+`, `-` or `@` gets an
"""),
# Palette
("""- **The command palette** (`Ctrl+K`, even in a text field): **Search commands** finds, as you type:
""", """- **The command palette** (`Ctrl+K`, even in a text field) opens on **Recent**, the last five commands you ran, then the
  views and the chart's actions. **Search commands** finds, as you type:
"""),
("""  - view commands: the theme, every sidebar tab, the other views, the shortcuts;
""", """  - view commands: the theme, every sidebar tab, the other views (and each page **in a new window**), the shortcuts;
"""),
])

sub('markets.md', [
("""- A click on any symbol on the page charts it and switches to the Chart view.
""", """- A click on any symbol on the page charts it and switches to the Chart view; a right-click opens [its
  menu](learn:guide-chart#the-symbol-menu).
"""),
("""- **A symbol** in the table: charts it.

## Breadth
""", """- **A symbol** in the table: charts it. Beside it, a line of its last 20 daily closes, whatever the period.

## Breadth
"""),
])
sub('research.md', [
("""  **Breadth**, **Residuals**, **Portfolio**, **ETF lab**, **Relations**, **Universe**, **Events** and **Agent**.
""", """  **Breadth**, then under **Quant** **Residuals**, **Portfolio**, **ETF lab**, **Relations** and **Universe**, and under
  **Studies** **Events** and **Agent** (a window narrower than 1280 px shows only the lines between the groups).
"""),
("""- A click on a symbol's name charts it and switches to the Chart view.

## Returns
""", """- A click on a symbol's name charts it and switches to the Chart view; a right-click opens [its
  menu](learn:guide-chart#the-symbol-menu).

## Returns
"""),
])
sub('portfolio.md', [
("""Planner's tax engine counts it. A symbol outside the universe is kept and marked **No bars**; its **Prices** button
""", """Planner's tax engine counts it. A click on a symbol charts it, and a right-click opens [its
menu](learn:guide-chart#the-symbol-menu). A symbol outside the universe is kept and marked **No bars**; its **Prices** button
"""),
])
sub('agents.md', [
("""  - **Closed trades:** entry and exit, the return and the reason, newest first;
""", """  - **Closed trades:** entry and exit, the return and the reason, newest first (here and in the two tables above, a
    symbol charts it, and a right-click opens [its menu](learn:guide-chart#the-symbol-menu));
"""),
("""  notification while the tab is hidden, once **Allow browser notifications** has been granted (in the
""", """  notification while the window is hidden, once **Allow browser notifications** has been granted (in the
"""),
])
sub('settings.md', [
("""- **Search settings:** type part of a setting's name; each match shows its name and section, and a click opens
  that section.
- **The sections**, down the left: **General**, **Appearance**, **Chart**, **Numbers**, **Dates & time**, **Currency**, **Day trading**,
  **Market data**, **Calculations**, **Backtests**, **Quant**, **Planner**, **Equity**, **Portfolio**, **Tax**, **Agents**, **Claude**, **Indicators &
  drawings**, **My defaults**, **Storage**, **Keys & privacy** and **About** (↑ and ↓ move between them; a short
  window scrolls the list). The header's `?` opens the section of this chapter that is shown.
- **Reset section** (every section but My defaults and About): that section's settings back to the
  app's defaults. **Undo** in the message puts them back. Indicators & drawings keeps its favourites, the recently
  added indicators and my defaults.
""", """- **Search settings:** type part of a setting's name; each match shows its name and section, and a click opens
  that section. One that differs from the app's default also has its own **Reset**, with **Undo**.
- **Changed only**, beside the search: every setting that differs from the app's default, in every section, each with its
  **Reset**. With a word typed, only the changed settings it finds. Opening a section turns it off.
- **The sections**, down the left: **General**; then **Display**: **Appearance**, **Chart**, **Numbers**, **Dates & time**
  and **Currency**; **Data & analysis**: **Day trading**, **Market data**, **Calculations**, **Backtests** and **Quant**;
  **Money**: **Planner**, **Equity**, **Portfolio** and **Tax**; **Automation**: **Agents**, **Claude** and
  **Notifications**; **Defaults & app**: **Indicators & drawings**, **My defaults**, **Storage**, **Keys & privacy** and
  **About** (↑ and ↓ move between them; a short window scrolls the list). A dot after a section's name says that
  something in it differs from the app's defaults, which also happens when an update changes a default. The header's
  `?` opens the section of this chapter that is shown.
- **Reset section** (every section but My defaults and About): that section's settings back to the
  app's defaults; the line beside it counts the ones that differ. **Undo** in the message puts them back. Indicators &
  drawings keeps its favourites, the recently added indicators and my defaults.
"""),
("""  default of mine, **Reset section** and **Reset all**, and the Planner's **Reset inputs** and scenario loads ask
  first. **Undo** stays in the message either way. Permanent deletes always ask.
""", """  default of mine, one setting's **Reset**, **Reset section** and **Reset all**, and the Planner's **Reset inputs** and
  scenario loads ask first. **Undo** stays in the message either way. Permanent deletes always ask.
"""),
("""  recommendations** (on by default) and **Long runs finished** (off), shown only while ChartLab is in a background
  tab. **Allow notifications** asks the browser once; if it was refused, allow them in the site's settings (the
  icon left of the address); the switches keep their state meanwhile.
""", """  recommendations** (on by default) and **Long runs finished** (off), shown only while ChartLab's window is minimised or
  its tab is not the open one. **Allow notifications** asks the browser once; if it was refused, allow them in the
  site's settings (the icon left of the address; a window of its own has them in its `⋯` menu); the switches keep
  their state meanwhile. With several windows open, one of them rings.
"""),
])
sub('getting-started.md', [
("""- `.\\scripts\\install-shortcut.ps1` puts a **ChartLab** icon on the desktop. A double-click updates the app (below),
  starts it and opens the browser at http://localhost:5173. It is one process: the backend serves the page beside its
  API, and builds the page again first when an update changed it (a few seconds). Closing its window stops it.
""", """- `.\\scripts\\install-shortcut.ps1` puts a **ChartLab** icon on the desktop. A double-click updates the app (below),
  starts it and opens http://localhost:5173 in a window of its own, with no tabs and no address bar, in the browser that
  opens your links (Edge, Chrome or Brave; another browser opens a tab). It is one process: the backend serves the page
  beside its API, and builds the page again first when an update changed it (a few seconds). Closing the black window
  with the messages stops ChartLab; closing the app's window does not. To keep it on the taskbar, pin the desktop icon
  and not the open window: the icon also starts and updates the app.
"""),
("""- **Links:** the address names the view, its tab and, in Agents, the profile (`#/sectors/relative-strength`,
""", """- **Links** (in a browser's tab: a window of its own shows no address): the address names the view, its tab and, in Agents, the profile (`#/sectors/relative-strength`,
"""),
("""  shortcut, as does [Keyboard shortcuts](learn:guide-reference#keyboard-shortcuts).
- When something does not work""", """  shortcut, as does [Keyboard shortcuts](learn:guide-reference#keyboard-shortcuts).
- **A word with a dotted line under it** (Brier score, PBO, VaR, ...), in a table's header or on a card, is a term of the
  [Glossary](learn:glossary): the pointer or the keyboard's focus on it shows its definition, and a click opens its entry.
- When something does not work"""),
])
sub('troubleshooting.md', [
("""- "ChartLab is already open at http://localhost:5173": another ChartLab window is open; the browser opens on it.
  "ChartLab is already running at http://localhost:5173": a ChartLab started another way (from a terminal) answers;
  the browser opens on it too.
""", """- "ChartLab is already open at http://localhost:5173": ChartLab runs already; one more window opens on it.
  "ChartLab is already running at http://localhost:5173": a ChartLab started another way (from a terminal) answers;
  a window opens on it too.
"""),
("""shows only while the tab is hidden and after **Allow browser notifications** (in the sidebar's **Alerts** tab) has
been granted. A browser that blocked them once must be allowed in its own site settings.
""", """shows only while the window is minimised, or its tab is not the open one, and after **Allow browser notifications** (in
the sidebar's **Alerts** tab) has been granted. A browser that blocked them once must be allowed in its own site settings:
the icon left of the address, or the `⋯` menu of a window of its own.
"""),
])
sub('indicators-and-analysis.md', [
("""  **Volatility**, **Volume** and **Structure**). The dialog always opens on All. Favourites and the recent list are kept in this
  browser.
""", """  **Volatility**, **Volume** and **Structure**). The dialog always opens on All. Favourites and the recent list are kept
  with the settings, in `app.db`.
"""),
])
