# Data

Where ChartLab's bars, prices, headlines and corporate actions come from, how late each one is, what the app keeps
on disk, and how to fill the history back to 2016. Everything is market data only: ChartLab reads Alpaca's market
data API (`data.alpaca.markets` and its stream, `stream.data.alpaca.markets`) and never calls a trading or account
endpoint; a test fails if the code names any other Alpaca host.

## Where the data comes from

### The sources

- **Yahoo** (no key): every symbol's daily bars, and the intraday bars of the symbols Alpaca does not serve (Tel
  Aviv shares, indices, futures, currencies). Yahoo keeps 1-hour bars for about 730 days, 5-minute bars for 60
  and 1-minute bars for 30; older intraday bars come only from Alpaca or from what the collector stored. Tel Aviv
  prices (shares, and the ETFs and bond funds of the **Tel Aviv funds** group) are converted from agorot to
  shekels.
- **Alpaca** (two keys, and `alpaca` in `DATA_PROVIDERS`): US stocks' and ETFs' intraday bars from the SIP (every
  US exchange together), back to 2016, the regular session, and the pre- and after-market for ETH; their trades
  and quotes (seconds, the spread, order flow), auctions, trading halts and news; and the coins' intraday bars,
  quotes and stream, back to 2021. Alpaca has no daily bars: those stay Yahoo's.
- **Tiingo** (a key): a fallback for the daily bars of US stocks and ETFs when Yahoo fails.
- **The Bank of Israel** (no key): the macro series of the Markets view and the Planner, downloaded again every six
  hours (Settings › Market data › Bank of Israel series kept); offline, from the snapshots committed in `backend\fixtures\macro`.

To turn Alpaca on, put both keys in `.env` (`.\scripts\alpaca-keys.ps1`) and list it first:
`DATA_PROVIDERS=alpaca,yahoo,tiingo`, or tick it and move it up in
[Settings › Market data](learn:guide-settings#market-data) (after a restart). The keys alone do nothing while `DATA_PROVIDERS` keeps its default
(`yahoo,tiingo`). The other keys in `.env.example` (Twelve Data, Massive, Stooq) have no provider behind them yet.

**Which source serves what**, with `DATA_PROVIDERS=alpaca,yahoo,tiingo`:

| Symbol | Daily, weekly, monthly | 1h, 4h | 1m to 90m | Seconds | Live price |
|---|---|---|---|---|---|
| US stock or ETF | Yahoo (Tiingo if it fails) | Alpaca SIP, from 2016 | Alpaca SIP, from 2016 | Alpaca SIP trades | IEX trades |
| Tel Aviv share, fund, index; future, currency | Yahoo | Yahoo, about 730 days | Yahoo, 30 or 60 days | — | — |
| Coin (BTC, ETH, SOL) | Yahoo (volume in dollars) | Alpaca, from 2021 | Alpaca, from 2021 | Alpaca quotes | Crypto stream |

- Daily bars try the sources in the order of `DATA_PROVIDERS`. An intraday series stays with the source that
  filled it, so two sources are never spliced into one series; once Alpaca is on, a US series Yahoo filled is
  replaced by Alpaca's at its next refresh.
- Without Alpaca, stocks and ETFs are served as the Tel Aviv row is, and coins have daily bars only (Yahoo has no
  intraday bars of coins).
- 2m, 10m, 15m, 30m, 90m and 4h bars are built from 1m, 5m and 1h bars; weekly and monthly from daily.
- **A day with no price is a day with no bar:** no price is carried over from the day before or made up, so a
  weekly or monthly bar, an indicator and a backtest see only the days that have one. Yahoo has no Sunday bar of
  any Tel Aviv symbol before 2026-01-05, when Tel Aviv still traded on Sundays. A Tel Aviv fund also has no bar on a
  day it did not trade, and none on a day whose open Yahoo puts outside the day's high-low range (it gives the
  exchange's base price as the open): such a bar is dropped as every invalid bar is. The **Tel Aviv funds**' Yahoo
  history starts in 2019 (Tel-Gov's in 2023). Data quality counts the days with no bar.

### How late each one is

| Data | Delay | The app asks again |
|---|---|---|
| Alpaca SIP bars, trades and quotes | 15 minutes (Alpaca's free plan; the app waits 16) | 1m and 5m: every minute; 1h: every 15 minutes |
| Alpaca coin bars | 1 minute | the same |
| Yahoo daily bars | Yahoo's own (not measured) | every 15 minutes |
| Yahoo intraday bars | Yahoo's own (not measured) | 1m and 5m: every minute; 1h: every 15 minutes |
| Live price, US stocks and ETFs | live, from one exchange (IEX) | as it trades; every 5 s past the first 30 symbols |
| Live price, coins | live | as the quotes change |
| Halts and LULD pauses | 15 minutes | as they come |
| News | as published | every 5 minutes |
| Auctions and order flow | after the session's close, plus 16 minutes | with the backfill |

**Provisional bars.** Since the SIP's bars arrive 15 minutes late, the newest bars of an Alpaca series are filled
in for the time between, and drawn faded:
- a US stock's: Yahoo's 1-minute bars of those minutes (when `yahoo` is in `DATA_PROVIDERS`), stretched by the IEX
  live trades; a minute Yahoo has not served yet is built from the live trades alone, without volume;
- a coin's: Alpaca's newest 1-minute bars, then the live quotes.

A note under the legend says from when the bars are provisional. They are never stored, and are replaced by the
SIP's (or Alpaca's) bars at the next refresh after those arrive: the replacement can differ, since one exchange's
trades are not the whole market's. Without ETH, the provisional bars stop at the close, so for about 16 minutes
after it the session's last minutes can be missing until the SIP serves them.

### What is kept on disk

- `data\bars.db` (SQLite): every bar downloaded, with its source, and the order flow, auctions, halts, news,
  spread and macro tables. Deleting it is safe, but the app downloads again only what the sources still have:
  Yahoo's 1m, 5m and 1h windows the collector kept, and the order flow of past sessions, come back only from a
  [backup](#backups). **Settings › Storage › Clear the bars cache** deletes only what can be downloaded again,
  with Undo.
- `data\app.db`: layouts, watchlists, drawings, alerts, the backfill's state, strategies, research, ideas, trial
  counts, practice sessions, Planner scenarios, synthetic symbols, leaderboard runs, agents, accounts and their
  journals.
- A series is downloaded whole the first time and only its newest bars afterwards. If the newest bars disagree
  with the stored ones (a split or a dividend), the history is downloaded again.
- When every source fails, the chart shows the stored bars and a note that they are stale.
- Each source has a rate limit and backs off after a failure; after two failures in a row it rests for ten
  minutes.

### Backups

The backend backs up `app.db` once a day and `bars.db` once a week, into `data\backups`, while it runs (the
desktop icon's window or the hidden backend of the live accounts). It looks a minute after it starts and every hour
after that, so a PC that is off for a week gets its backup the next time the app opens.

- A backup is a consistent copy even while the app writes (SQLite's online backup), checked
  (`PRAGMA integrity_check`) before it counts: a copy cut half-way is never kept as a backup. Its name says when, in
  UTC: `app-20261203T120000Z.db`.
- Kept: for `app.db`, the newest of each of the last 7 days, 4 weeks and 12 months that have one (about 23 files);
  for `bars.db`, the newest 2. Settings › Storage changes these, and the hour and how often each is made. Older ones are deleted only after a new one is checked.
- A second copy: set **Second backup folder** in Settings › Storage, or `BACKUP_DIR` in `.env`, to a folder off
  the disk, for example one OneDrive syncs
  (`BACKUP_DIR=C:\Users\you\OneDrive\ChartLab-backups`). Each `app.db` backup is copied there too, kept the same way;
  `bars.db` is not (its size). A failed copy there is reported apart, does not stop
  the backup and is tried again every hour; a folder just chosen gets the newest backup within the hour.
- **Encrypted there:** with the second folder set, `.\scripts\backup-password.ps1` makes a random password, saves it in `.env` as
  `BACKUP_PASSWORD` and shows it **once**. Keep it in a password manager: without it nobody can open the copies, you
  included, and no one can recover it. After a restart of ChartLab each copy in the second folder is encrypted
  (`app-….db.enc`, AES-256), opened again and compared before it counts. The backups in `data\backups` stay as they
  are, beside `app.db` itself: against a stolen computer, Windows' BitLocker is the protection.
  - The copies made before are encrypted by **Encrypt the old copies** in Settings › Storage. OneDrive keeps deleted
    files in its recycle bin for a while: empty it if they should be gone.
  - With no password the copies are plain, and Settings › Storage says so. A password that disappears from `.env` stops
    the second copy, with a warning, so a plain copy never goes beside encrypted ones; the daily backup goes on.
  - Run the script again to check that the password opens the newest copy (it is not shown again).
- **Settings › Storage** shows the newest backup of each, how many are kept and where, and **Back up now** (of
  `app.db`); there you can also change when the backups are made, how many are kept and the second folder
  ([Storage](learn:guide-settings#storage)). When the last backup failed, or the newest is two days old or more, the app says so in a toast when it
  opens and in that tab.
- `.\scripts\backup.ps1` backs up by hand (`-Bars` for `bars.db` too), safe while the app runs.
- `.\scripts\restore.ps1` puts one back: it lists the backups (when, the size, and for `app.db` how many strategies,
  accounts, watchlists and layouts it holds), asks which, and asks to confirm. ChartLab must be closed: it refuses
  while the icon's window is open, and stops the hidden backend and its scheduled task. Until it ends neither starts
  (the icon says a backup is being put back); then the task goes on and starts the hidden one again. The file it
  replaces is never deleted: it becomes `data\app-replaced-<time>.db`, with its `-wal` and `-shm`.
- **From the second folder**, also on a new computer: `.\scripts\restore.ps1 -Folder "<the folder>"`. An encrypted copy
  is opened with `.env`'s password, or asks for it. A wrong one changes nothing. On a new computer
  put the folder in `.env` as `BACKUP_DIR` first; `.\scripts\backup-password.ps1` then asks for the password of the
  copies that are there and saves it.

```powershell
cd $HOME\chartlab
.\scripts\backup.ps1     # a backup now
.\scripts\restore.ps1    # close ChartLab first; pick a number, then y
```

### Upgrades and rollback

`app.db` carries the version of its layout (its schema), shown in [Settings › About](learn:guide-settings#about)
beside the commit of the code that runs.

- **A version that changes the layout** backs `app.db` up before it touches it, as
  `data\backups\app-v1-to-v2-<time>.db` (the two versions in the name), then changes it all at once: if any step
  fails, the file stays as it was and the app does not start, naming the backup. The newest 3 of these backups are
  kept, apart from the daily ones, and copied to the second folder too. When the app and the hidden backend start
  together, one upgrades and the other waits for it.
- **An `app.db` newer than the code** (the code was moved back, by hand) is not opened: the backend stops and says
  which commit wrote the file. Run the newest code again, or roll back.
- **`.\scripts\rollback.ps1`** goes back to before the last upgrade: it puts that backup back (the current file is
  kept as `data\app-replaced-<time>.db`) and checks the code out at the version that last opened the old file. While
  it is pinned there, the desktop icon does not update; `git switch main` (in the app's folder) goes back to the
  newest version, which upgrades the file again on its next start. It refuses while ChartLab is open and stops the
  hidden backend. It changes nothing at all (it says why) when the code cannot follow the file: local changes in
  the code, a commit that was not recorded or is not in the checkout, or a file already rolled back.

```powershell
cd $HOME\chartlab
.\scripts\rollback.ps1    # close ChartLab first; then y
git switch main            # later: back to the newest version
```

### Offline mode

`OFFLINE=1` in `.env` (or **Offline** in [Settings › Market data](learn:guide-settings#market-data), after a
restart) serves only the snapshots in `backend\fixtures` and starts nothing in the background (no
backfill, live price, halts or news). The snapshots of bars are made by `.\scripts\make-fixtures.ps1` (Yahoo's
daily and 1-hour bars); until it has been run only the macro snapshots are there, and the charts are empty. The
app's own tests run offline on their own data.

## Data quality

![The Data quality tab: the cached series and the backfill](img/data-quality.png)

What it is for: what the app holds for the active symbol, from which source and how far back, and the backfill of
the whole universe.

- **Cached series:** one line per interval stored for the symbol (Daily, 1 hour, 5 minutes, 1 minute, 1 second,
  and the extended-hours series): its source (**Alpaca SIP**, **Alpaca crypto** or **Yahoo**), its number of bars
  and their first and last dates, how far back it can go, and when it was last refreshed (**stale** when the last
  refresh failed). The **Daily** line of a NYSE or Tel Aviv symbol also says how many of the days the exchange was
  open, from its first bar to its last, have no bar ("… of … open days have no bar"); Tel Aviv's open days are
  the exchange's calendar (its holidays, Sunday to Thursday until 2026-01-04, then Monday to Friday). "Nothing
  cached for …" until the symbol has been opened on a chart.
- **Interval to compare** and **Compare with Yahoo** (when a series is Alpaca's): downloads Yahoo's bars of the
  same window, without storing them, and shows the bars in common, those only in one source, the closes'
  difference in basis points and the ratio of the volumes. A small difference is normal: Yahoo's bars are not the
  SIP's.
- **Corporate actions** of the symbol, and **Spread by time of day** (with SPR): below.
- **Backfill** and **Corporate actions of every symbol**: below.

### The backfill

![The backfill: the status line and a row per symbol](img/backfill.png)

The backfill fills every symbol's history in the background, one job at a time, while the app runs. Daily bars,
the corporate-actions check, auctions (from 2016) and news (from 2015) download on their own; the intraday bars
back to 2016 and the order flow need **Start backfill** and Alpaca.

- **The status line:** what is downloading now, or why nothing is (offline, no Alpaca, another backfill running,
  nothing left), and the share of the intraday history since 2016 already there.
- **Start backfill** / **Pause backfill** (with Alpaca) and the free disk space. The state survives a restart: a
  running backfill resumes where it stopped. While it downloads, the top bar shows a **Backfill** chip with its share
  done ([The right end of the toolbar](learn:guide-chart#the-right-end-of-the-toolbar)); a click opens the chart's
  Data quality tab.
- **Backfill by symbol:** a row per symbol of the universe, in a table that scrolls both ways inside its own box,
  its header kept in view.
  - **The symbol:** a click charts it; its tooltip says whether it is downloading (`↓`), complete, queued, not
    started or failed.
  - **1D**, **Auctions**, **News**, **1h**, **5m**, **1m:** the year each series reaches (`2016` when complete,
    `2019…` while going back, `—` when nothing is there); the tooltip has the dates and the source.
  - **1m to 2016** (a checkbox, where Alpaca has 1-minute bars): marks the symbol's 1-minute bars for the backfill,
    after a confirmation with the estimated size (about 100 MB a stock) and the free disk. Unmarking keeps what was
    downloaded.
  - **Order flow** (a checkbox with `n/20`): downloads the trades and quotes of the symbol's 20 most recent sessions,
    then each new session, and keeps only their per-minute sums, after a confirmation (about 0.5 MB; the time it
    takes is an estimate).
- **The order of the jobs:** daily bars you asked for, every symbol's daily bars, the corporate-actions check,
  auctions and news a year at a time; then, while started, each US series' newest bars (1h and 5m, 1m if marked)
  and older chunks of the shallowest series first; the order flow last.
- A failed job waits and tries again later (up to an hour); a run of failures pauses the queue for up to ten
  minutes.
- **Without the app:** `.\scripts\backfill.ps1` runs the same queue until nothing is left (below). The app and the
  script never run together.

### Corporate actions and ADJ

- **Splits** are always adjusted: past prices are divided by the split, so the chart has no jump.
- **ADJ** (the bottom bar) also adjusts for **dividends**, from Yahoo's adjusted close: on, past prices are lowered
  by the dividends paid since, so a return over a long span includes them; off, the prices as traded.
- Alpaca's intraday bars come split-adjusted; the dividend factor is Yahoo's. Seconds, order flow, auctions and
  spreads are split-adjusted from Alpaca's daily volumes (a new split needs a restart of the app).
- **Corporate actions** (Data quality, for a US stock or ETF, with both Alpaca and Yahoo): Alpaca's list of the
  symbol's dividends and splits since 2016 against Yahoo's: **Agree**, **Dates differ**, **Amounts differ**,
  **Only Alpaca** or **Only Yahoo**, the disagreements first, and Alpaca's other actions (spin-offs, name changes)
  listed. Nothing is corrected: it shows where Yahoo's adjustment may be wrong.
- When the two disagree, the chart's legend shows a badge, **Alpaca and Yahoo disagree on N corporate actions**,
  which opens this tab.
- **Corporate actions of every symbol:** the same check for each US stock and ETF of the universe, once a day:
  when it was checked, its dividends and splits, and how many disagree; a click on a symbol charts it. Tel Aviv
  shares, indices, futures and currencies are not checked (Alpaca does not list them).

What it does not tell you: whether Yahoo's or Alpaca's figure is the right one, nor whether the cached bars have
missing minutes. A gap in the bars shows on the chart, not here.

## Gaps

What it is for: the price gaps of the chart, open or filled, as a list. The Structure menu's **Gaps** draws the
same gaps on the chart.

- **Show on chart** (off at first): the same switch as the Structure menu's Gaps.
- **Min size:** 0.5, 1 (the default), 2, 3 or 5 % of the previous close.
- **Partial gaps:** also an open beyond the previous close that the bar's range closed (off at first).
- **What it shows:** the number of gaps and how many are open, then each gap: up or down, its size, the date, the
  zone and **Open** or **Filled** with the date. A click scrolls the chart to it.
- **The rules:** a full gap up is a bar whose low is above the previous bar's high (the zone between them); a
  partial gap opens beyond the previous close. A gap is filled when a later bar reaches across its zone. The gaps
  of the chart's interval, on its regular-hours bars, with ADJ as the chart has it; during a replay, a gap filled
  after the cursor shows as open.

What it does not tell you: whether an open gap will be filled. See [Gaps](learn:gaps).

## Live prices

- **When:** with Alpaca on and not offline. The **Live** badge in the bottom bar says the stream's state: **Live**,
  **Live …** (connecting) or **Live off** (an error); no badge, no stream.
- **US stocks and ETFs:** the trades of one exchange, IEX, for 30 symbols at most, the chart's first and then the
  watchlist's from the top; the others every 5 seconds while the session is open. A trade moves the last bar's
  close, high and low; the bars stored stay the SIP's. After the close only an ETH chart moves.
- **Coins:** the middle of the best bid and ask from the crypto stream.
- **Not live:** Tel Aviv shares, indices, futures and currencies; seconds, weekly and monthly bars; a replay; a
  Heikin Ashi chart. Nothing live is stored.

## Seconds and the spread

- **Seconds bars** (1s, 5s, 10s, 15s and 30s, at the top of the minute menu): built from the SIP's trades for US
  stocks and ETFs (regular hours) and from the quotes' midpoints for coins, with Alpaca. The first open loads the
  newest half hour; scrolling back adds half an hour at a time, back to 2016 (coins 2021). The seconds kept are
  dropped once they are from an older session or 30 minutes stale, so they are for looking closely, not for
  history. The analysis tabs do not
  run on them.
- **SPR** (the bottom bar, on seconds bars): a pane with the quoted bid-ask spread, weighted by how long each quote
  stood, in cents and in basis points of the midpoint.
- **Spread by time of day** (Data quality, once SPR has been on): the spread sampled in 10-second slices over the
  last 20 sessions and one session a quarter since 2016 (UTC days since 2021 for a coin): **Quoted** (the
  spread on the screen) and **Paid** (the median of twice each trade's distance from the midpoint), in cents at
  that day's prices and in basis points, by time of day and by year.

## Extended hours

- **ETH** (the bottom bar): the pre-market and after-hours bars, 04:00 to 20:00 New York (17:00 on a half day),
  with the hours outside the session shaded. 1m to 30m bars of US stocks and ETFs; from Alpaca, or Yahoo's within
  its 30 or 60 days.
- They are a separate series: the backfill does not fill them; scrolling back loads Alpaca's.
- Trading outside the session is thin: a spike there can be a handful of trades.

## Crypto

- BTC, ETH and SOL trade every day; their days are cut at **midnight UTC**, whatever the chart's time zone, and
  the session has no close.
- Daily bars are Yahoo's, with the volume in dollars; intraday bars are Alpaca's, with the volume in coins. The
  legend names the unit.
- No ETH, auctions, halts, news or order flow for coins.

## Auctions and halts

- **Auctions:** the opening and closing auctions of US stocks and ETFs, from the SIP, back to 2016, at the listing
  exchange's official price. They feed the [Auction Volume](learn:auction-volume) indicator (their share of the
  day's volume) and the backtest's option to fill at the auctions. The rule for the official price has not been
  checked against Alpaca's live data yet (`alpaca_auctions_probe.py`).
- **Halts and LULD pauses:** while the app runs with Alpaca, the trading statuses of the universe's US symbols, 15
  minutes late. A badge in the watchlist row and the legend says **Halted**, **LULD pause** or **Resumed**, with the
  time. There is no history before the app started recording.

## Order flow

- The [Order Flow](learn:order-flow) indicator: the volume bought and the volume sold in each bar, their imbalance
  in %, and the share left unclassified.
- **How a trade is classified:** above the midpoint of the quote then standing, a buy; below, a sell; at the
  midpoint, by the last price change (up a buy, down a sell). Odd lots and auction prints are left unclassified.
- **Only for marked symbols** (the **Order flow** checkbox of the backfill, or `-Flow`), for their 20 most recent
  sessions and each new one, regular hours, intraday bars; elsewhere it has no values. Not for coins.

What it does not tell you: who traded or why. The classification is a rule of thumb, wrong on some trades.

## The scripts

All of them run from the app's folder in PowerShell; `collect-intraday`, `backfill`, `backup`, `restore` and `rollback` also
have `.sh` versions. The
Alpaca ones read the keys from `.env`, call only Alpaca's market data, and refuse to print or save a key.

| Script | What it does | Keys |
|---|---|---|
| `.\scripts\backup.ps1` | Backs up `app.db` now (`-Bars`: `bars.db` too), into `data\backups` and `BACKUP_DIR` ([Backups](#backups)) | no |
| `.\scripts\restore.ps1` | Puts a backup back, with ChartLab closed; the replaced file is kept (`-Folder`: from the second folder) ([Backups](#backups)) | no |
| `.\scripts\backup-password.ps1` | Makes the password that encrypts the second folder's copies, or checks it ([Backups](#backups)) | no |
| `.\scripts\rollback.ps1` | Puts `app.db` back as before the last upgrade and pins the code to the version that read it ([Upgrades and rollback](#upgrades-and-rollback)) | no |
| `.\scripts\collect-intraday.ps1` | Stores what the sources do not keep: daily bars and Yahoo's 1m, 5m and 1h windows of every watchlist symbol (the whole universe if none is saved), before they expire; log in `data\collect-intraday.log` | no |
| `.\scripts\install-collector.ps1` | Schedules the collector on weekdays at 23:30 (`-At 22:00` for another time, `-Remove` to remove it); a run missed while the PC was off starts when it is on | no |
| `.\scripts\backfill.ps1` | The backfill without the app, until nothing is left; `-Minute AAPL,SPY` marks symbols for 1m bars, `-Flow AAPL` for order flow. `Ctrl+C` stops it and the next run resumes; it does not start while the app's backfill runs | yes |
| `.\scripts\alpaca-keys.ps1` | Opens `.env` in Notepad to paste the two keys; run again to check they are set. It does not change `DATA_PROVIDERS` | — |
| `.\scripts\alpaca-probe.ps1` | Checks what the keys can read over REST (the feeds, the history, the 15-minute rule, trades, quotes, snapshots); saves `data\alpaca-probe.txt`. Best in market hours | yes |
| `cd backend; uv run python ..\scripts\alpaca_stream_probe.py` | Checks the live stream (IEX, the 30-symbol limit, the delayed statuses); saves `data\alpaca-stream-probe.txt`. In market hours | yes |
| `cd backend; uv run python ..\scripts\alpaca_crypto_probe.py` | Checks the coins' data, REST and stream; saves `data\alpaca-crypto-probe.txt`. Any hour | yes |
| `cd backend; uv run python ..\scripts\alpaca_auctions_probe.py` | Checks the auctions (any hour) and the trading statuses (market hours); saves `data\alpaca-auctions-probe.txt` | yes |
| `cd backend; uv run python ..\scripts\alpaca_news_probe.py` | Checks the news: depth by year, headlines a day, paging; saves `data\alpaca-news-probe.txt` | yes |
| `.\scripts\record-alpaca.ps1` | Records real bars, trades and quotes for the local tests in `data\alpaca-recordings\` (never committed) | yes |
| `.\scripts\record-corporate-actions.ps1` | Records Alpaca's corporate actions of a few symbols and prints their shape | yes |
| `cd backend; uv run python ..\scripts\check_universe.py` | Checks every symbol of the universe on Yahoo (and Alpaca with keys); saves `data\universe-check.txt` | optional |
| `.\scripts\make-fixtures.ps1` | Downloads Yahoo's daily and 1h bars into `backend\fixtures` for offline mode, runs the tests, then commits and pushes | no |
| `cd backend; uv run python ..\scripts\make_macro_fixtures.py` | Refreshes the Bank of Israel snapshots (`backend\fixtures\macro`) | no |

How to fill the history once, in PowerShell:

```powershell
cd $HOME\chartlab
.\scripts\alpaca-keys.ps1            # paste the keys, save, close
notepad .env                         # set DATA_PROVIDERS=alpaca,yahoo,tiingo
.\scripts\backfill.ps1 -Minute SPY   # 1h and 5m to 2016 for every symbol, 1m for SPY
```

Or start the app and press **Start backfill** in Data quality. The sizes and times in the dialogs are estimates:
neither has been measured on a full run yet.
