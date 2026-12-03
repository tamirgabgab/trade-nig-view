# Troubleshooting and FAQ

What to do when something does not work, and answers to the questions the app raises. Every PowerShell block starts
in the app's folder (`cd $HOME\chartlab`).

## Troubleshooting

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

`dev.ps1` needs port 8000 (the backend) and port 5173 (the page).

- "ChartLab is already running at http://localhost:5173": both answer already; open that address.
- "Backend did not start", or Vite's "Port 5173 is already in use": another program holds the port, often a
  ChartLab window left open. Close it, or find and stop the program:

```powershell
cd $HOME\chartlab
Get-NetTCPConnection -LocalPort 8000,5173 -State Listen | Select-Object LocalPort, OwningProcess
Stop-Process -Id <the OwningProcess number>
```

- The accounts' hidden backend ([The background backend](learn:guide-agents#the-background-backend)) also uses port
  8000; `dev.ps1` stops it by itself.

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

The bottom bar's badge reads **API offline data**: `.env` has `OFFLINE=1`, so the app reads only the snapshots in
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

### A backup failed, or my data is gone

**Settings › Data** says why the last backup failed (for example no free space, or `app.db` does not exist yet on
a new install). To go back to a backup, close ChartLab and run the restore; the current file is kept aside:

```powershell
cd $HOME\chartlab
.\scripts\restore.ps1
```

"ChartLab is open: close its window first" means the desktop icon's window still runs; "A backend still answers
on port 8000" means another one does (a `.\scripts\dev.ps1` window): stop it with `Ctrl+C`.
[Backups](learn:guide-data#backups) tells how they are made and kept.

### The accounts do not move

- An account decides only while a backend runs: keep ChartLab open in market hours, or install the scheduled task
  ([The background backend](learn:guide-agents#the-background-backend)). The bars closed meanwhile are decided at the
  next start, marked **late**.
- "Flat until its first session": an account starts at the next session; nothing happens before its first bar closes.
- "No Bank of Israel dollar rate before …" when starting an account: the macro series has not been downloaded yet
  (offline, or no network). Try again once the **Markets** view shows the USD/ILS rate.
- **Update now** says "Nothing new has closed": no decision bar of the models has closed since the last run.

### Notifications do not appear

An account's and a board's notes show as a message in the app. A browser notification shows only while the tab is
hidden and after **Allow browser notifications** (in the sidebar's **Alerts** tab) has been granted. A browser that
blocked them once must be allowed in its own site settings.

## FAQ

### Does ChartLab place orders?

No. No view sends an order to a broker, an exchange or anyone else, and ChartLab calls no trading or account
service: its only broker connection is Alpaca's market data. Every order, fill and amount in the Agents view is
ChartLab's own record ([Paper only](learn:guide-agents#paper-only)).

### Is a recommendation advice?

No. A ticket is what a model chosen on past data would do now, by its rules. Whether to act on it, outside
ChartLab, is your own decision, and nothing in ChartLab follows up on it.

### Why are the recommendations in dollars and the accounts in shekels?

The symbols trade in dollars, and a board shows what a model's rules size on a dollar capital. An account converts
its shekels to dollars once, at its start, so that its profit can be split between the trading and the dollar's
move ([Profit and loss in shekels](learn:guide-agents#profit-and-loss-in-shekels)). A board made for an account is
sized on that account's dollars.

### Why can't I start an account on a model that does not beat buy-and-hold?

A model saved "(does not beat buy-and-hold)" did not beat holding its symbols out of sample and on the holdout. On
that evidence the plan is to hold the index, so the model gives no ticket and runs no account.

### Why is there no reset in place?

An account's journal is never changed, so that its record stays what it was when each decision was made. **Reset**
retires the account (it stays under **Earlier accounts**) and starts a new one.

### Why does a ticket say Buy when the profile's trade cap is used up?

The trade cap is checked when the order would fill, as in a backtest, not when the ticket is made. If the cap is
still used up then, the entry is refused and counted ([How orders fill](learn:guide-strategies#how-orders-fill)).

### Why does a ticket differ from a backtest of the same model?

A ticket's run starts at the symbol's first bar on a fifth of the board's capital, prices fills with the default
commission and no slippage, and sizes the entry on today's price. A backtest in the Strategy tab starts where you
choose, on its own capital and costs.

### Why did a past number of an agent change?

The bars it ran on changed: a provisional bar was made final, or a dividend lowered the adjusted history. The next
run writes the event as it is now and keeps the old one in the journal, which keeps the prices as they were known
([Paper agents](learn:guide-agents#paper-agents)).

### Why is a decision marked late?

No backend ran when its bar closed (ChartLab was closed, and no scheduled task kept one running), so it was decided
at the next start, after the open it was meant for
([The journal and notifications](learn:guide-agents#the-journal-and-notifications)).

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
