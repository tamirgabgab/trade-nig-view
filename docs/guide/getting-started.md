# Getting started

ChartLab is a charting and research platform that runs on your own computer: one Python process that serves its API
on port 8000 and its web page on port 5173. It shows market data, computes indicators, backtests strategies, runs saved models on paper
and plans a home against the market. It never trades: nothing in it can place an order, and nothing it shows is financial advice.

![The chart view on the test data](img/overview.png)

## Install

You need [uv](https://docs.astral.sh/uv/) (it installs Python 3.13), Node.js 22 or later, and Git. In PowerShell:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
cd $HOME
git clone https://github.com/tamirgabgab/trade-nig-view.git chartlab; cd chartlab
Copy-Item .env.example .env
.\scripts\setup.ps1
```

- `setup.ps1` installs the backend's Python libraries (`backend\.venv`) and the page's Node libraries
  (`frontend\node_modules`). Run it again after a failed install.
- **Smart App Control:** if Windows blocks a file in `.venv\Scripts`, install the signed Python from python.org
  (`winget install -e --id Python.Python.3.13`), set `UV_PYTHON_PREFERENCE=only-system` for your user, delete
  `backend\.venv` and run `setup.ps1` again. The app's scripts always start Python tools as
  `uv run python -m <tool>`, which Smart App Control allows.
- On macOS or Linux the same scripts end in `.sh` (`./scripts/setup.sh`).

## Start the app

- `.\scripts\install-shortcut.ps1` puts a **ChartLab** icon on the desktop. A double-click updates the app (below),
  starts it and opens http://localhost:5173 in a window of its own, with no tabs and no address bar, in the browser that
  opens your links (Edge, Chrome or Brave; another browser opens a tab). It is one process: the backend serves the page
  beside its API, and builds the page again first when an update changed it (a few seconds). Closing the black window
  with the messages stops ChartLab; closing the app's window does not. To keep it on the taskbar, pin the desktop icon
  and not the open window: the icon also starts and updates the app.
- `.\scripts\dev.ps1` is for working on the code: the backend (http://127.0.0.1:8000) and Vite's page
  (http://localhost:5173), which reloads on every change. Closing the PowerShell window stops both.
- The backend answers this computer only: another host name, or a change sent from another site's page, is
  refused.
- The API's own page is http://127.0.0.1:8000/api/docs, for the curious.

## Keep it up to date

- `.\scripts\update.ps1` pulls the latest version (`git pull --ff-only`, so it never merges or overwrites your own
  changes) and reinstalls the libraries only when their lock files changed or the last install failed. The desktop
  icon runs it first; offline, the icon starts the version already on disk.
- Your data stays: the downloaded bars, the layouts, watchlists, alerts, strategies, agents and accounts live in
  `data\` and in the browser, outside what an update touches ([What is kept on disk](learn:guide-data#what-is-kept-on-disk)).

## Keys

Every key is optional and lives only in `.env` at the root of the folder, which is never committed and never sent
to the page.

| Key | What it adds | Without it |
|---|---|---|
| `ALPACA_API_KEY_ID`, `ALPACA_API_SECRET_KEY` | Alpaca's market data: intraday bars from 2016, seconds, the live price, quotes and the bid-ask spread, auctions, halts, news, crypto's intraday bars | Yahoo's bars only (minutes for the last 30 to 60 days), no live price |
| `ANTHROPIC_API_KEY` | Claude in the Strategy tab: translating a strategy in your own words, proposing ideas, explaining an Evaluate run in words, and the leaderboard's Claude's families; in Agents, a recommendation's **Explain** and the **Reviews** tab | Those buttons are off; everything else works |
| `TIINGO_API_KEY` | A fallback source of US stocks' and ETFs' daily bars | Yahoo alone |
| `BACKUP_DIR` | A second folder for `app.db`'s daily backups, e.g. one OneDrive syncs ([Backups](learn:guide-data#backups)) | The backups stay in `data\backups` only |
| `BACKUP_PASSWORD` | Encrypts the copies in that folder; `.\scripts\backup-password.ps1` makes it ([Backups](learn:guide-data#backups)) | They are plain files that anyone who reaches the folder can read |

- Alpaca also needs its name in `.env`'s provider list, first: `DATA_PROVIDERS=alpaca,yahoo,tiingo` (the default,
  `yahoo,tiingo`, leaves the keys unused). [The sources](learn:guide-data#the-sources) explains which source serves
  what.
- `.\scripts\alpaca-keys.ps1` opens `.env` in Notepad: paste each key right after its `=`, save and close; run it
  again to check that both keys are set. Paper-account keys are enough and preferred: ChartLab reads Alpaca's market data only
  (`data.alpaca.markets` and its stream) and never calls a trading or account endpoint.
- `.\scripts\alpaca-probe.ps1` prints what your keys can read over REST (the feeds, the history, trades and
  quotes); the stream has its own probe ([The scripts](learn:guide-data#the-scripts)).
- Restart the app after changing `.env`.

## Offline mode

`OFFLINE=1` in `.env` serves only the snapshots in `backend\fixtures` and never touches the network. The tooltip of
the API dot in the top bar then ends in "(OFFLINE=1, fixtures only)". The bar snapshots are made by
`.\scripts\make-fixtures.ps1`; until it has run, only the macro numbers are there and the charts are empty
([Offline mode](learn:guide-data#offline-mode)).

## The five views

The buttons at the left of the top toolbar, after the ChartLab name, switch between the app's five views
(`Alt+Shift+1` to `5`). **Today** and **Portfolio** stand after them on every page but the chart, where the rail on the
right has them (`Alt+Shift+0` and `9`). Every view keeps its state while you are in another one: the chart its charts, a page its
tab and its results.

| View | What it is for | Chapter |
|---|---|---|
| Chart | One to four charts of a symbol: intervals, indicators, drawings, alerts, replay, and a sidebar of tabs for the watchlist, analysis, strategies and data | [The chart](learn:guide-chart), [Indicators and analysis](learn:guide-indicators-and-analysis), [Data](learn:guide-data), [Strategies](learn:guide-strategies) |
| Markets | The day at a glance: index tiles, the sectors' map, movers, breadth, news and Israel's macro numbers | [Markets](learn:guide-markets) |
| Sectors | Sectors compared: returns, relative strength, correlation, rotation, breadth | [Sectors](learn:guide-research) |
| Planner | Home against the market, withdrawals, your employer's stock plans (ESPP and RSU) and synthetic symbols, in shekels | [Planner](learn:guide-planner) |
| Agents | A profile's recommendations written as orders, live paper accounts in shekels, and paper agents that replay a saved model; paper only | [The paper agent](learn:guide-agents) |

Number fields show their value with thousands separators once you leave them (typing is plain digits), right
aligned, and wide enough for the whole value: money up to 1,000,000,000. A field's unit (₪, $, %) is inside it, and
a value the field refuses says why under it.

Every number on screen shows at most 2 decimals (12.50, 1.90%, ₪12,345.00), except statistics such as p, Brier, R²
and QLIKE and the ₪/$ rate (3) and a price (its symbol's tick); dates read DD/MM/YYYY, a negative number takes the
minus "−", and "%" follows the number with no space. The learn pages' worked examples keep their full precision.

The gear at the right end of the top toolbar opens **Settings**: the theme, the chart's time zone and colours, and
the defaults you saved yourself ([Settings](learn:guide-settings)).

## Phase LP: what's new and where

Ten additions to the interface (Phase LP, 2026-12), each where it lives and with its learn page where it has one.
Two of them are pages of their own on the left rail, beside the five views: **Calendar** (`Alt+Shift+6`) and
**Screener** (`Alt+Shift+7`).

| What | Where | Learn more |
|---|---|---|
| A calendar of holidays, half days, the Bank of Israel's decisions, earnings, dividends and splits | The rail's **Open calendar** ([The calendar](learn:guide-chart#the-calendar)) | [The events calendar](learn:events-calendar) |
| Those events and your trades as markers on the bars (E, D, S, H; the journal's and the paper accounts' fills) | On the chart; **Settings › Chart › Markers on the bars**, the Object tree's **Markers** ([The chart area](learn:guide-chart#the-chart-area)) | [The events calendar](learn:events-calendar) |
| Tags on decisions (setup, mistake, emotion) | **Record decision** and the Journal tab's **Edit tags**; the lists in **Settings › Day trading › Journal tags** ([Journal](learn:guide-indicators-and-analysis#journal)) | [The decision journal](learn:decision-journal) |
| The journal's lessons: R by tag with the family test, weekday × hour, a month of days, paper trades by strategy | The Journal tab's **Lessons** ([Journal](learn:guide-indicators-and-analysis#journal)) | [The lessons](learn:decision-journal#the-lessons) |
| Alerts on drawings: lines, a channel's edges, a rectangle as a zone | A drawing's **Add alert**, or a right click on it ([Alerts](learn:guide-chart#alerts)) | — |
| Indicator templates: a named set of indicators, Replace or Add | The Indicators dialog's **Templates**, and the palette ([Indicator templates](learn:guide-indicators-and-analysis#indicator-templates)) | — |
| A ratio or a spread of two symbols, an indexed scale, a Baseline chart | Type `AAPL/SPY` or `AAPL-SPY` in the symbol search; the bottom bar's **100**; the chart type menu ([Symbol and compare](learn:guide-chart#symbol-and-compare), [Chart type](learn:guide-chart#chart-type)) | [Synthetic symbols](learn:synthetic-symbols#a-pair-two-symbols-as-one-lp7) |
| An indicator from a longer interval (a daily EMA on an hourly chart), on the chart, in rules and in alerts | An indicator's **Interval** field ([Indicator settings](learn:guide-indicators-and-analysis#indicator-settings)) | [Another interval](learn:higher-interval) |
| A free screener of your rows on the last closed daily bar, with saved screens | **More tabs** › **Screener** at the rail's foot ([The screener](learn:guide-chart#the-screener)) | [The free screener](learn:screener) |
| CSV files of the tables you analyse | **Download CSV** beside each table, and the chart's right-click menu ([CSV files](learn:guide-chart#csv-files)) | — |

## Phase LK: what's new and where

Indicators and logic for alerts (Phase LK, 2026-12). The page to start from is
[Rules and logic, page by page](learn:rules-and-logic): one rule through every screen below.

| What | Where | Learn more |
|---|---|---|
| 23 indicators: volume flow, momentum, trend and squeeze, the shape and the memory of returns, a rolling Sharpe, drawdown, relative rotation | The Indicators dialog, a watcher's or a screen's rows, and expressions ([Reading the indicators by family](learn:guide-indicators-and-analysis#reading-the-indicators-by-family)) | [The new indicators](learn:rules-and-logic#the-new-indicators) |
| The rotation of the sectors, a group or a watchlist on one map | **Sectors › Rotation** ([Rotation](learn:guide-research#rotation)) | [Relative rotation](learn:relative-rotation) |
| Groups that need **at least** so many rows or a **score**, a row that **stays true until** a second number, a rule **held for** so many bars | **Create watcher** ([Watchers](learn:guide-chart#watchers)) | [Watchers](learn:watchers) |
| The condition that blocks a rule, and how far it is, in σ and in ATR | The rail's **Watch board** ([The watch board](learn:guide-chart#the-watch-board)) | [Watchers](learn:watchers#how-to-read-it) |
| Every condition as a lane under the bars, with each firing and why another bar did not fire; names, colours and buses | The lanes button beside a rule ([The Logic analyzer](learn:guide-chart#the-logic-analyzer)) | [One rule, four pictures](learn:rules-and-logic#one-rule-four-pictures) |
| Two numbers of a rule against each other, with the region where it is true | The scatter button beside a rule ([Phase plane](learn:guide-indicators-and-analysis#phase-plane)) | [The phase plane](learn:rules-and-logic#the-phase-plane) |
| Memory in expressions: a latch and a toggle, a value kept from an event, the highest since it, a count since it, `rose` and `fell`, `then` within a range of bars | A row's **Expression**, and its full editor ([Expressions](learn:guide-chart#expressions)) | [Memory and events](learn:expression#memory-and-events) |
| A rule as gates and wires with their values, changed there by hand | The circuit button beside a rule, and the full editor of an expression ([Schematic](learn:guide-indicators-and-analysis#schematic)) | [The schematic](learn:rules-and-logic#the-schematic) |
| State machines: steps that wait for each other, remember values and end by a time limit, with their drawing, their history and what followed each state | **Create watcher** › **A state machine** ([State machines](learn:guide-chart#state-machines)) | [Memory, and how to choose it](learn:rules-and-logic#memory-and-how-to-choose-it) |

## Phase WV: what's new and where

Finding things, the whole picture on one page, and where a number comes from (Phase WV, 2026-12). Two of them are pages
opened from what you are looking at, not from the rail: a day (`#/day/2026-11-19`) and a symbol (`#/symbol/AAPL`).

| What | Where | Learn more |
|---|---|---|
| Where a condition became true over a symbol's whole history: a count, and the chart taken to each one | `Ctrl+F` on the chart ([Find a condition](learn:guide-chart#find-a-condition)) | [Expressions](learn:expression) |
| A replay that runs until a condition becomes true | The flag in the replay's bar ([Bar replay](learn:guide-chart#bar-replay)) | — |
| Two cursors, A and B: what changed between two bars | The sidebar's **Data window** › **Place cursors A and B** ([Data window](learn:guide-chart#data-window)) | — |
| An earlier period of a symbol drawn over its chart | `+` in the toolbar › **An earlier period of AAPL…** ([An earlier period](learn:guide-chart#an-earlier-period-over-the-chart)) | — |
| `Ctrl+K` finds every tab, every setting and what you saved, and works out a sum: `15% of 2400`, `aapl*100 in ₪` | `Ctrl+K`, on every view ([The command palette](learn:guide-chart#keyboard-shortcuts-and-the-command-palette)) | — |
| One action on several symbols: compare them, add them to a list, an alert on each | `Ctrl`+click on rows of a list ([Several symbols](learn:guide-chart#several-symbols)) | — |
| **Wall**: every symbol of a list as a small chart | A list's **Wall** button, or the rail's **More tabs** ([The wall](learn:guide-chart#the-wall)) | — |
| A year of days as coloured squares | **Portfolio › Performance**, **Day by day** ([Value and returns](learn:guide-portfolio#value-and-returns)) | — |
| The way from the money you put in to the value, a step a cause | **Portfolio › Decisions**, **Where the value comes from** ([Where the value comes from](learn:guide-portfolio#where-the-value-comes-from)) | — |
| A page for a day: what the portfolio made and what moved it, the market, what fired, what you did | A square of **Day by day**, a day's number in the Calendar, or **Last session** on Today ([A day](learn:guide-chart#a-day)) | — |
| A page for a symbol: what you hold, why, and what you did; what watches it, its events and headlines | Right click on a symbol › **Open its page** ([The page of a symbol](learn:guide-chart#the-page-of-a-symbol)) | — |
| Where a number comes from: what it was computed from, down to the transaction, the close and the rate | `Alt`+click on a number of your portfolio, on a day's result or on a symbol's price ([Where a number comes from](learn:guide-portfolio#where-a-number-comes-from)) | — |

## Help inside the app

- **Learn pages** (the book icon in the sidebar's icons, above Calendar, or `Ctrl+K` and "Open a learn page…"): a
  searchable list of this guide's chapters, every indicator's page and the concept pages (warm-up, lag, backtesting
  honestly, ...). A pick opens it in the drawer on the right; links inside a page open other pages.
- **The `?` buttons** in the header of a view (Markets, Sectors, Planner, Agents), a sidebar tab or a dialog open
  this guide at the section of that view's open tab, that sidebar tab or that dialog.
- **Skip links:** the first `Tab` on a view shows **Skip to content** (past the toolbars to the chart or the page's
  title) and, on the chart, **Skip to the side panel** (the open panel, else its icons).
- **Links** (in a browser's tab: a window of its own shows no address): the address names the view, its tab and, in Agents, the profile (`#/sectors/relative-strength`,
  `#/agents/accounts/long_term`): a bookmark or a reload opens that place, and Back walks through the views and tabs
  you went to (a profile pick does not add a step). Back closes an open dialog or Agents panel first.
- **Tooltips:** hold the pointer over any icon for its name and shortcut. `?` on any view lists every keyboard
  shortcut, as does [Keyboard shortcuts](learn:guide-reference#keyboard-shortcuts).
- **A word with a dotted line under it** (Brier score, PBO, VaR, ...), in a table's header or on a card, is a term of the
  [Glossary](learn:glossary): the pointer or the keyboard's focus on it shows its definition, and a click opens its entry.
- **Demo steps** (the ticked list in the top bar): what a new version still asks you to check
  ([below](#the-demo-steps)).
- When something does not work, see [Troubleshooting and FAQ](learn:guide-troubleshooting); the guide's terms are in
  the [Glossary](learn:guide-reference#glossary).
- An indicator's **Learn** button (in its legend row, or in the Indicators dialog) opens its page: the formula, the
  defaults, how to read it, its pitfalls and an exercise. [Reading the indicators by
  family](learn:guide-indicators-and-analysis#reading-the-indicators-by-family) lists them all.

## The demo steps

What was built and still waits for your own eye, in a small window that floats over the app, so you read a step beside
the screen it is about. Open it with **Demo steps** (the ticked list in the top bar, or `Ctrl+K`). It goes nowhere when
you change a view, click beside it or press `Esc`, and it is as you left it after a reload.

![The demo steps beside the Planner](img/demo-steps.png)

- **Move it** by its title bar, or with the arrow keys on **Move the window** (the handle at its left). **Fold the
  window** leaves the bar alone; **Close** closes it.
- **Which steps:** at first the ones **Only you can check**, by phase, with those that have a last day above them.
  The others (**Screens**, **In a video**, **Demo day**) are checked by tests, a recorded video or the demo day; read
  them, or mark them too. **Hide the marked** leaves what is still to do.
- **A step** is the text of `HANDOFF.md`, in Hebrew. **Passed** or **Failed** marks it, and the same button again takes
  the mark off; **Add a note** keeps what you saw. A mark stays on this computer, in the app's own database. No step
  leaves the list by a mark: Claude closes it once you gave it the report.
- **Run the demo day** checks the steps that need your real data (`scripts/demo-day` from inside the app): a few minutes
  in the background, while you work. Each verdict, **PASS**, **FAIL** or **SKIP** with its reason, stands beside its
  step. It writes nothing of yours. **Stop the demo day** ends it, and what it checked by then stays.
- **Report** shows the text before anything is copied: how many passed and failed, each marked step by its number, your
  notes, and what the demo day said. Your notes go out as you wrote them, so read them first, or untick **Include my
  notes**. **Copy the report**, and paste it into a Claude session.
