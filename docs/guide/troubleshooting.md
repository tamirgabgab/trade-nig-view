# Troubleshooting and FAQ

What to do when something does not work, and answers to the questions the app raises. Every PowerShell block starts
in the app's folder (`cd $HOME\chartlab`).

## Troubleshooting

### The Status page

![The Status page: News does not work, with why and what to do, over the services that work, wait or are off](img/status.png)

ChartLab works behind its pages: it downloads history, checks alerts, runs the paper accounts, backs your data up.
**Status** shows each of these services in one list. A click on the dot in the top bar opens it; so do `Ctrl+K` ›
**Open status** and **Status** in the page chip's menu and in the rail's **More tabs** (right-click the rail to pin it).

- Each row has its state: **Working**; **Waiting** (nothing asks for it now, or its first turn has not ended); **Off**
  (a setting, a missing key, or offline mode: the row says which); **Late** (it has not worked for longer than its own
  pace allows); **Not working** (its last turn failed).
- Beside it: what it does, what it is doing now, when it last worked, when it does next if it has a time, and a button
  to the page or the setting where it is seen or changed.
- A service that is late or does not work moves to **Needs attention** at the top, with the failure's own words, what
  to do, and since when.
- **Late** is by each service's own pace: headlines are read every few minutes, a backup is due once a day, your
  portfolio's rules are checked after each New York close. The hours the computer slept are not counted.
- One symbol that cannot be read is not a fault of the service: its row only counts it. Three in a row with none read
  between them is, unless the providers answered and had nothing of them (a delisted stock).
- **Backups** needs attention when the copy to the second folder failed too. It is tried again every hour.
- The dot in the top bar turns amber, with the number of services that need attention. When a fault has lasted 15
  minutes, one message about it goes to the [notification centre](learn:guide-chart#the-notification-centre), under
  **Background service**; another only after the service worked again for as long. It is not sent to Telegram.
- The page only shows: nothing is started or stopped from it.

### Alpaca's data does not show

Symptoms: no live price, minute bars only for the last 30 to 60 days, no seconds, spread, auctions or news.

1. Check that `.env` names Alpaca first in its provider list: `DATA_PROVIDERS=alpaca,yahoo,tiingo`. The default,
   `yahoo,tiingo`, leaves the keys unused ([Keys](learn:guide-getting-started#keys)).
2. Check that both keys are set: run `.\scripts\alpaca-keys.ps1` again; it says which one is missing.
3. Check what the keys can read: `.\scripts\alpaca-probe.ps1` prints each feed and how far back it goes, and saves
   `data\alpaca-probe.txt`. A key that is refused there is wrong or revoked: make a new pair on Alpaca's site.
4. Restart the app: `.env` is read once, at the start.

```powershell
cd $HOME\chartlab
.\scripts\alpaca-keys.ps1
.\scripts\alpaca-probe.ps1
```

### Windows blocks a file (Smart App Control)

"An Application Control policy has blocked this file" (os error 4551) means Windows' Smart App Control refused one
of the unsigned launchers uv creates in `backend\.venv\Scripts`.

- Start every Python tool as `uv run python -m <tool>` (`uv run python -m pytest`, not `uv run pytest`); the app's
  scripts already do.
- If Python itself is blocked, install the signed Python from python.org and rebuild the environment, as in
  [Install](learn:guide-getting-started#install).

### A port is taken

ChartLab needs port 8000 (the API) and port 5173 (the page).

- "ChartLab is already open at http://localhost:5173": ChartLab runs already; one more window opens on it.
  "ChartLab is already running at http://localhost:5173": a ChartLab started another way (from a terminal) answers;
  a window opens on it too.
- "port 5173 is taken": ChartLab runs on, and its page is at http://127.0.0.1:8000 meanwhile, without the settings
  saved under 5173. The usual cause is a `.\scripts\dev.ps1` window (Vite) left open: close it and start ChartLab
  again.
- "Backend did not start", or Vite's "Port 5173 is already in use": another program holds the port, often a
  ChartLab window left open. Close it, or find and stop the program:

```powershell
cd $HOME\chartlab
Get-NetTCPConnection -LocalPort 8000,5173 -State Listen | Select-Object LocalPort, OwningProcess
Stop-Process -Id <the OwningProcess number>
```

- The accounts' hidden backend ([Running the live accounts](learn:guide-agents#running-the-live-accounts)) also uses
  ports 8000 and 5173; the icon and `dev.ps1` stop it by themselves.

### The server does not answer

A note over the page, **ChartLab's server does not answer**, and a red **API down** dot: the page is open and ChartLab
behind it is closed, or still starting.

- What is on the screen stays, and the note says from when it is. Nothing is lost.
- If ChartLab is closed, open it from its desktop icon. The page tries again every 3 seconds, or at once with
  **Retry**: the note goes away by itself, and what was missing fills in.
- The layout and the settings you change meanwhile are saved when it is back; the layout shows **Not saved** until
  then. A form (an alert, a transaction) answers with the same words and keeps what you typed: send it again after.
- If the note stays after ChartLab started, look at its window for the reason, or at [a port that is
  taken](#a-port-is-taken).

### The page did not build

After an update that changed the page, ChartLab builds it again before it starts. "WARNING: building the page
failed" means it could not: it shows the previous page (which may not match the new version), or none on a first
start. Run `.\scripts\setup.ps1` (it reinstalls the page's libraries), then start ChartLab again; the build is tried
on every start until it succeeds.

### The chart is empty

- **"No bars for …":**
  - with `OFFLINE=1`, only the snapshots are there, and none of bars until `.\scripts\make-fixtures.ps1` has run
    ([Offline mode](learn:guide-data#offline-mode));
  - a minute interval older than Yahoo keeps (30 to 60 days) needs Alpaca;
  - a symbol no source has.
- **"Could not load … (interval)"** with **Try again:** the reason is under the title (a source that refused, the
  network down). The source rests for ten minutes after two failures in a row; **Try again** after that.
- A symbol of the universe that has not been downloaded yet fills in when [the backfill](learn:guide-data#the-backfill)
  reaches it; the **Data quality** tab shows where it is.

### A series looks old

- **Faded bars** at the right end are provisional: the SIP's bars arrive 15 minutes late, and the app fills the gap
  from other sources until they do ([How late each one is](learn:guide-data#how-late-each-one-is)).
- **A note that the bars are stale:** every source failed, and the chart shows the bars stored on disk. The
  **Data quality** tab marks the series **stale** and shows when it was last refreshed.
- A daily or hourly series is asked for again every 15 minutes, a 1m or 5m series every minute: a bar that has just
  closed can take that long to show.
- Prices that jump at a dividend: turn **ADJ** on ([Corporate actions and ADJ](learn:guide-data#corporate-actions-and-adj)).
- As a last resort, close the app and delete `data\bars.db`: the bars are downloaded again (layouts, watchlists,
  drawings, alerts, agents and accounts live in `data\app.db` and stay).

### Offline mode is on

The tooltip of the API dot in the top bar ends in "(OFFLINE=1, fixtures only)": `.env` has `OFFLINE=1`, so the app reads only the snapshots in
`backend\fixtures` and starts nothing in the background. Remove the line (or set `OFFLINE=0`) and restart.

### An update failed

`update.ps1` (and the desktop icon, which runs it first) says why:

- "Staying on branch …: it has local changes" (or "commits that are not on 'main'"): your folder has changes of its
  own. `git status` shows them; `git stash` sets them aside, `git stash pop` brings them back.
- "Could not download updates": no network, or GitHub did not answer. The icon starts the version already on disk.
- "uv sync failed" or "npm ci failed" (or "Installing the updated libraries failed"): run `.\scripts\setup.ps1` and
  read its error; the next update retries the install.

```powershell
cd $HOME\chartlab
git status
.\scripts\setup.ps1
```

### The backend stops at start: "app.db is at schema version ..."

`app.db` was upgraded by a newer version than the code on disk (the code was moved back by hand), so this code does
not open it ([Upgrades and rollback](learn:guide-data#upgrades-and-rollback)). Go back to the newest code, or put
`app.db` back as it was before that upgrade, which also pins the code to the version that read it:

```powershell
cd $HOME\chartlab
git switch main
.\scripts\update.ps1
```

```powershell
cd $HOME\chartlab
.\scripts\rollback.ps1
```

"Upgrading app.db from version 1 to 2 failed, and nothing changed" means the upgrade stopped half-way and was undone:
the file is as it was, and the message names its backup. Copy the message into a bug report.

### A backup failed, or my data is gone

**Settings › Data** says why the last backup failed (for example no free space, or `app.db` does not exist yet on
a new install). To go back to a backup, close ChartLab and run the restore; the current file is kept aside:

```powershell
cd $HOME\chartlab
.\scripts\restore.ps1
```

"ChartLab is open: close its window first" means the desktop icon's window still runs; "A backend still answers
on port 8000" means another one does (a `.\scripts\dev.ps1` window): stop it with `Ctrl+C`. "A backup is being put back
in another window" means a restore or a rollback still waits there: answer its question, or close that window.
[Backups](learn:guide-data#backups) tells how they are made and kept.

### The accounts do not move

- An account decides only while a backend runs: keep ChartLab open in market hours, or install the scheduled task
  ([Running the live accounts](learn:guide-agents#running-the-live-accounts)). The bars closed meanwhile are decided
  at the next start, marked **late** when written after the open they were for.
- "Flat until its first session": an account starts at the next session; nothing happens before its first bar closes.
- "No Bank of Israel dollar rate before …" when starting an account: the macro series has not been downloaded yet
  (offline, or no network). Try again once the **Markets** view shows the USD/ILS rate.
- **Update now** says "Nothing new has closed": no decision bar of the models has closed since the last run.
- **Paused** or **Stopped** on its card: a paused account enters nothing until **Resume**; a stopped one (its kill
  switch) enters nothing again ([Limits and the kill switch](learn:guide-agents#limits-and-the-kill-switch)).

### The background task does not run

1. Check that the task exists and when it ran: `Get-ScheduledTaskInfo` (below) gives its last and next run. An error
   that it is not found: install it again.
2. Check its hours: from 15:00 for 9 hours on weekdays, your computer's time. In a time zone other than Israel's,
   install it again with `-At` and `-Hours` ([Running the live accounts](learn:guide-agents#running-the-live-accounts)).
3. It runs only while you are signed in to Windows, and does not wake a sleeping computer.
4. ChartLab open (the desktop icon's window or `dev.ps1`) keeps the hidden backend off on purpose: its own backend
   decides instead.
5. Read the hidden backend's messages in `data\agents-background.log.err`: a backend that did not start (port 8000
   taken by another program, see [A port is taken](#a-port-is-taken)), or an account that did not run and why.

```powershell
cd $HOME\chartlab
Get-ScheduledTaskInfo -TaskName 'ChartLab agents' | Select-Object LastRunTime, NextRunTime
Get-Content data\agents-background.log.err -Tail 30
.\scripts\install-agents.ps1    # installs it again (replaces the old one)
```

### A button is missing from the top bar

The chart's top bar fits the window's width: below 1440 px **Indicators** and **Replay** show their icons only, and
what does not fit (**Undo**, **Redo**, the theme, the shortcuts, fullscreen, the snapshot, ...) moves into the
**More** menu (`⋯`) at the bar's right end, which shows only while something is in it. Widen the window to bring
them back ([The top toolbar](learn:guide-chart#the-top-toolbar)); the keyboard shortcuts and the command palette
work at any width. ChartLab is made for a desktop window of 850 px
and wider; a [phone](learn:guide-phone) has a frame of its own.

### Notifications do not appear

An account's notes, and a change of a profile's recommendations, show as a message in the app. A browser notification
shows only while the window is minimised, or its tab is not the open one, and after **Allow browser notifications** (in
the sidebar's **Alerts** tab) has been granted. A browser that blocked them once must be allowed in its own site settings:
the icon left of the address, or the `⋯` menu of a window of its own.

## FAQ

### Does ChartLab place orders?

No. No view sends an order to a broker, an exchange or anyone else, and ChartLab calls no trading or account
service: its only broker connection is Alpaca's market data. Every order, fill and amount in the Agents view is
ChartLab's own record ([Paper only](learn:guide-agents#paper-only)).

### Is a recommendation advice?

No. A recommendation is what a model chosen on past data would do now, by its rules. Whether to act on it, outside
ChartLab, is your own decision, and nothing in ChartLab follows up on it.

### Why are the recommendations in dollars and the accounts in shekels?

The symbols trade in dollars, and the Recommendations tab shows what a model's rules size on a dollar capital. An
account converts its shekels to dollars once, at its start, so that its profit can be split between the trading and
the dollar's move ([Profit and loss in shekels](learn:guide-agents#profit-and-loss-in-shekels)). Recommendations made
for an account are sized on that account's dollars.

### Why can't I start an account on a model that does not beat buy-and-hold?

A model saved "(does not beat buy-and-hold)" did not beat holding its symbols out of sample and on the holdout. On
that evidence the plan is to hold the index, so the model gives no recommendation and runs no account. The same holds
for "(does not cut risk)", in a run whose models are to [cut risk](learn:guide-strategies#the-leaderboard). **Start an
account** is then disabled, with its reason under it and as its tooltip.

### Why must I tick a warning before an account starts?

The model's [robustness](learn:guide-strategies#the-robustness-check) was not checked, or it failed a test. Run **Check
robustness** on its row in the Leaderboard: the result is kept with the models saved from that run too. The warning
blocks nothing: tick **I have seen this** to start anyway.

### Why is there no reset in place?

An account's journal is never changed, so that its record stays what it was when each decision was made. **Reset**
retires the account (it stays under **Earlier accounts**) and starts a new one.

### Why does a recommendation say Buy when the profile's trade cap is used up?

The trade cap is checked when the order would fill, as in a backtest, not when the recommendation is made. If the cap
is still used up then, the entry is refused and counted ([How orders fill](learn:guide-strategies#how-orders-fill)).

### Why does a recommendation differ from a backtest of the same model?

A recommendation's run starts at the symbol's first bar on a fifth of the tab's capital, prices fills with the default
commission and no slippage, and sizes the entry on today's price. A backtest in the Strategy tab starts where you
choose, on its own capital and costs.

### Why did a past number of an agent change?

The bars it ran on changed: a provisional bar was made final, or a dividend lowered the adjusted history. The next
run writes the event as it is now and keeps the old one in the journal, which keeps the prices as they were known
([Paper agents](learn:guide-agents#paper-agents)).

### Why is a decision marked late?

No backend ran when its bar closed (ChartLab was closed, and no scheduled task kept one running, or the computer was
off or asleep), so it was decided at the next start, more than two minutes after the open it was meant for
([The journal and notifications](learn:guide-agents#the-journal-and-notifications)). A Position or Long-term
decision written before the next open is not late. To have fewer, keep a backend running in market hours
([Running the live accounts](learn:guide-agents#running-the-live-accounts)).

### Why did an account not trade yesterday?

Most often its model's rules gave no new entry or exit at those closes. Otherwise its **Journal** says why:

- no `run` row for those bars: no backend ran; the next run decides them, marked **late**
  ([Running the live accounts](learn:guide-agents#running-the-live-accounts));
- a `block` row: a limit blocked or trimmed an entry, or a daily loss **stop** held the entries back until the next
  session ([Limits and the kill switch](learn:guide-agents#limits-and-the-kill-switch));
- a `pause` row with no `resume` after it, or a `kill` row: the account is paused, or stopped by its kill switch.

A Position or Long-term account decides 16 minutes after a close, and its order fills at the next open: yesterday's
decision is today's trade ([When the accounts decide](learn:guide-agents#when-the-accounts-decide)). A day with no
session (a weekend, a market holiday) has nothing to decide.

### Why does an account's result differ from the backtest of its model?

They are not the same run. An account starts flat at its first session, and its first entry is a new signal; it
trades every symbol of the model at an equal share, under its limits, at the profile's leaderboard costs, counted in
shekels; Day and Swing decide on bars that may still change. A backtest starts where you choose, on its own capital
and costs. The account's [Reconciliation](learn:guide-agents#reconciliation) lists each decision that differs from
the same model run on the final bars, with its reason; [Backtest vs live](learn:backtest-vs-live) explains each
reason. Whether the gap is more than luck is the [Track record](learn:guide-agents#track-record)'s band's question.

### What do I do after the kill switch?

The account is **Stopped** for good: it sold everything at the open after the close that crossed its limit, and
enters nothing again. Its journal, trades and tabs stay. Read its [Track record](learn:guide-agents#track-record) (is
the record below its band?) and [Reconciliation](learn:guide-agents#reconciliation) (were the fills worse than
assumed?) first. Then **Reset** retires it and starts a new account, on the same model or another, or **Retire**
keeps it in the history with none in its place
([Pause, resume, retire and reset](learn:guide-agents#pause-resume-retire-and-reset)). Raising the limit to go on
undoes what it is for ([Risk limits and the kill switch](learn:risk-limits)).

### Why does the Track record say "Not enough yet"?

Each figure waits for what it needs: 60 daily returns for a Sharpe (about three months of sessions), 20 closed
trades for the hit rate and the average win and loss, 100 independent outcomes for the calibration. Before that, a
good or bad number is mostly luck ([Track record](learn:guide-agents#track-record),
[Paper trading and forward testing](learn:paper-trading)).

### Why does a recommendation have no Meta-label filter line?

The line is only on recommendations read now. Those the scheduled run made have none until you change a field or click
**Refresh**, a past day's (**As of**) has none (the filter learnt from trades closed after it), and a close has none
([Reading a recommendation](learn:guide-agents#reading-a-recommendation)).

### Why do the Why and the Reviews say Claude is off?

`.env` has no `ANTHROPIC_API_KEY`: add it and restart ChartLab ([Keys](learn:guide-getting-started#keys)). Everything
else in the Agents view works without it, and the reviews made before stay. An answer Claude refused, cut off, or
that was refused twice for a number not on the card says so and keeps nothing: **Explain** or **Review now** asks
again ([Why](learn:guide-agents#why)).

### Why does a hypothesis say "Waiting"?

The profile's leaderboard is running now: the hypothesis is walked forward once that run ends. "Not walked yet: Run
on the … leaderboard walks it" means **Stop** on the leaderboard dropped it; "the … leaderboard has never run" means
it waits for a first run in the Strategy tab ([Reviews](learn:guide-agents#reviews)).

### Why does "Short only too" lower every row's Deflated Sharpe?

Each short-only configuration is one more trial on each symbol, and every row of the profile is deflated by all of
them ([The trial count and the Deflated Sharpe](learn:guide-strategies#the-trial-count-and-the-deflated-sharpe)).

### Why does a saved model's name say "long+short"?

A saved strategy's name has at most 60 characters and no "/": "long+short" keeps the longest names, such as a
long-term model that does not beat buy-and-hold, within them.

### Where is my data, and what is safe to delete?

In `data\` at the app's folder: `bars.db` (every bar downloaded and the market tables; safe to delete, it is
downloaded again, except what the sources no longer keep) and `app.db` (layouts, watchlists, drawings, alerts,
strategies, agents, accounts and their journals; deleting it loses them, unless a backup is restored). Their
backups are in `data\backups` ([Backups](learn:guide-data#backups)). An update never touches any of them
([Keep it up to date](learn:guide-getting-started#keep-it-up-to-date)).
