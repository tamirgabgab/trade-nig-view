# ADR 0066 — The backfill queue: every symbol's history in the background, quotes read from the cache (E1)

- Status: Accepted (2026-12-01)

## Context
E0 took the universe from 28 symbols to 97 (ADR 0064) and left two costs: `/api/quotes` downloaded a symbol's daily
history inside the request, so the Sectors watchlist cost about 80 downloads in one call, and again every 15 minutes
while it was shown (each stale series refreshed its tail); and the daily collector walked every saved watchlist,
Sectors included. E1 of `docs/SECTORS_PLAN.md` asks for the data at scale: daily bars of every symbol, 1h and 5m
bars from 2016 for the US symbols, 1m from 2016 for the symbols the user marks, in the background and resumable.
The user chose (2026-11-30): quotes read the cache only; daily bars download by themselves at every start and the
intraday backfill after Start (kept across restarts until Pause); the collector keeps only what cannot be recovered
later; the queue runs in the app and in a script without it, never both at once; extended hours are not backfilled;
and one row per US symbol in a corporate-actions table the queue fills.

## Decision
- **One worker, one job at a time** (`app/data/backfill.py`, a thread like the spread table's; `step` runs one job, so
  the tests drive it without a thread). The order, the newest data first:
  1. the daily bars of a symbol a reader asked for, the latest asked first;
  2. every market symbol's daily bars, once per run of the app;
  3. the corporate-actions check (ADR 0061) of every US stock and ETF, once a day;
  4. while running: the newest window of every US symbol's 1h and 5m series (1m for the symbols marked), then older
     chunks, always of the series that reaches back the least, so every symbol has its last year before any has
     2016. A series is complete at Alpaca's first day, 2016-01-01.
- **Resumable by the cache.** A series' depth is the bar cache's `coverage` row (ADR 0005), which `extend_back`
  moves one chunk at a time, so a restart continues where the last chunk ended and a symbol listed after 2016 ends
  covered from 2016 with its first bar later (the table shows both). Only intent is stored, in one document of
  `app.db` (table `backfill`): whether it runs, the symbols marked for 1m, each symbol's last error, and the
  corporate-actions summaries. `OFFLINE=1` starts no worker: fixtures need none.
- **From the provider that goes back to 2016.** A series' first download takes the first provider of
  `DATA_PROVIDERS` that has it; with Yahoo ahead of Alpaca that is Yahoo's short window, which cannot be extended.
  The queue replaces such a series by Alpaca's at once (`BarService.take_from_backfilled`, the switch of ADR 0042
  without waiting for the series to go stale), and a job whose series is still not Alpaca's fails and says so; it
  is never counted as done.
- **Quotes download nothing.** `/api/quotes` reads `BarService.cached`: a symbol with no daily bars is `pending`
  (the row shows "…") and is asked of the queue; bars past their refresh interval are served as they are, asked
  again, and `pending` too, so the page polls every 3 s instead of 60 until they are in. A first download that
  failed, or whose provider is paused, is an error with its reason, not a row loading for ever. The sector views of
  E2 and E3 read the same way.
- **Rate limits and the chart.** Yahoo's calls go through its token bucket (2 a second). Alpaca's go through the
  provider's bucket (190 a minute) as background work: `AlpacaProvider.background()` waits until no chart loads,
  once, before the series' lock is taken, and the bars asked inside it do not count as a chart's load. So a chart
  never waits behind a queue that waits for other charts; at most it waits for the one chunk in flight, when it is
  of the same series.
- **Back-off.** A failed job waits `min(3600, 60·2^(k-1))` s before its retry `k`; after `s` failures in a row the
  queue itself waits `w/2 + U(0, w/2)` s with `w = min(600, 10·2^(s-1))`, and nothing asked meanwhile ends that
  wait. A job whose every provider is paused by its circuit breaker waits, while the jobs of a working provider go
  on: the queue's retries must not keep the chart's provider closed. The app keeps trying, an hour apart; the script
  gives a job up after 5 failures, so its run ends. The worker outlives any failure (a full disk, a locked
  `app.db`).
- **One queue at a time.** The app and `scripts/backfill` (`python -m app.data.backfill`, the same queue without
  the app; `-Minute AAPL,SPY` marks more) each hold `data/backfill.lock` while they download intraday bars: two
  processes have two token buckets and together would pass Alpaca's 200 calls a minute. The lock is an exclusive
  transaction on a SQLite file of its own: the standard library on Windows too, and the system drops it when its
  holder dies. It follows the job chosen, so a paused or finished queue lets the other process in at once.
- **The disk estimate** shown before a symbol is marked for 1m: the NYSE sessions from 2016 to where its series
  reaches, 390 bars each, at 100 bytes a bar (the 60 to 100 MB of ten years measured in ADR 0042, rounded up), next
  to the free disk. A constant, not a measurement of this cache: counting the rows of a multi-gigabyte table takes
  seconds on every poll.
- **The corporate-actions table** (`GET /api/data-quality/actions/all`) reads what the queue stored: for each US
  stock and ETF the day of its check, the dividends and splits compared, the disagreements, or why it failed. The
  detail of a symbol stays where it was (its own section, checked when its chart opens). Tel Aviv shares, indices,
  futures and currencies are not checked: Alpaca does not list them.
- **The collector collects what cannot be recovered** (`app/data/collect.py`): the daily bars of every watchlist
  symbol and the intraday series no provider serves back to 2016 (Yahoo's short windows of indices, futures,
  currencies and Tel Aviv shares; of everything, without Alpaca). A series Alpaca keeps is left to the queue.
- **The Data quality tab** has a "Backfill" section (each symbol's depth in 1D, 1h, 5m and 1m, its state and its
  last error; Start and Pause; the 1m mark behind a confirmation with the estimate) and the table of every symbol's
  corporate actions. `GET /api/backfill`, `POST /api/backfill/start`, `/pause` and `/minute` (one symbol a call, so
  two quick changes both hold).

## Consequences
- The first opening of the Sectors watchlist answers at once and fills row by row, about two symbols a second; the
  40 s burst is gone, and with it the one every 15 minutes.
- The whole backfill is about 1 GB for 1h and 5m (about 20 MB of 5m bars a symbol) and about 100 MB more for each
  symbol marked for 1m. At Alpaca's rate it is some tens of minutes for 1h and 5m and a minute or two a symbol
  for 1m; none of it was run against the real services here (the user's machine does, the demo checklist).
- A pause takes effect after the chunk in flight. The app's shutdown waits for it up to 30 s.
- Every start of the app refreshes 97 daily series (about a minute in the background) and, once a day, asks
  Yahoo and Alpaca for the corporate actions of about 67 symbols.
- `collect --backfill SINCE SYMBOL...` (ADR 0042) still works for a chosen list; the queue replaces it for the
  universe.
- E6 (realized volatility from 5m bars) reads what this queue downloads.

## Alternatives considered
- **A queue only for the first load, quotes still downloading themselves.** Rejected by the user: the burst would
  stay possible, and it came back every 15 minutes.
- **Giving the collector the backfill.** It runs with the app closed, but a scheduled process with its own token
  bucket next to the app is the collision the lock exists to prevent; the script is that run, on request.
- **`msvcrt`/`fcntl` file locks, or a pid file.** Two code paths by platform, or a stale lock after a crash (and
  `os.kill(pid, 0)` ends the process on Windows). SQLite's exclusive transaction is one path and never stale.
- **Measuring bytes per bar with `dbstat`.** Not compiled into every SQLite build, and the row count it needs is a
  full scan.
- **Backfilling the extended-hours series.** About 2.5 times the disk; they keep loading as a chart scrolls back
  (the user's choice).
