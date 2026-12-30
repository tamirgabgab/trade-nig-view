# ADR 0298 — What works in the background, and a month of the portfolio on paper

- Status: Accepted (2026-12-30)
- Round: DH8 of Phase DH ([DH_PLAN.md](../DH_PLAN.md)). Builds on ADR 0091 (backups), 0162 (Telegram), 0173 (a printed report), 0189 (the notification centre), 0191 and 0234 (the
  portfolio's returns and what made them), 0228 (its rules) and 0294 (the net worth). No change of `app.db`, no new dependency.

## Context
Thirteen services work behind the pages. When one failed, its reason was in the log alone: the top bar's dot said only that the server answers. And a month of the portfolio could be seen,
in five tabs, but not kept or printed.

The user chose (2026-12-30): a page of its own, opened by the dot; a fault changes the dot and writes one message, not to Telegram; a report of up to three pages, with everything in it, its
parts ticked and the ticks kept.

## Decisions
### The status
- **Each loop leaves a pulse** (`app/pulse.py`): when it started, when its last turn ended, when one last worked, why the last one failed. `app/status.py` reads them, with what each service
  already knew (`Notifier.status`, `BackupService.status`, the queue's rows), and makes one of five states: working, waiting, off, late, not working. A setting or a missing key is off, and
  no fault.
- **Late is by the service's own pace**, counted from the later of its last turn, its start and the computer's waking (a gap in the monitor's own looks).
- **One symbol is not the service.** History fails when three symbols fail with none read between them, or when others have waited ten minutes behind one that failed (its provider is asked no
  more). The calendar fails when most of a source's symbols do, three at least, or all of them.
- **One message a fault**, once it held 15 minutes, naming every fault of that moment; again only after the service worked. What was told is in `data/status.json`, so a restart does not
  repeat it. A failed backup keeps its own message, at once.
- **`GET /api/health` carries the count**, from the monitor's last look, so the dot asks for nothing more. `GET /api/status` looks now.
- An error's words are shown as they came, with every key of `.env` cut out.

### The monthly report
- **`GET /api/ledger/month`** runs the tabs' own functions (`perf.period`, `dec.way`, `dec.contributions`) over the days up to the month's end. A test compares each number with Performance's and
  Decisions', and that the months of five years add up to the whole.
- **The transactions after the month are still read**: a later split is in the prices before it.
- **Three pages at most**: the rows of every table together are counted (`portfolio/reportRows.ts`), and what is past them is left out by size (holdings) or date (transactions), with how
  many. The cash and the costs are never cut. An E2E test prints 120 holdings and 200 transactions and counts the pages.
- **The net worth is the month's end's; the goals are the day of printing's**, since their odds are not kept by day, and the paper says so.
- **The apartment chosen is one** for Net worth, Stress and the report, and the paper names it.

## Not done
- Starting or stopping a service from the page.
- Sending the report by mail or Telegram: it holds the holdings.
- A yearly report. The odds of the goals in the past.
- A tool of Claude's that reads either.

## The review
Ten findings, all mended, each with a test:
- The transactions were in the order they were typed.
- One delisted symbol, retried, made History a fault; so did one stock among funds the calendar.
- A fault from just before the computer slept was told on waking, as if it had held all night.
- History said that everything was here while hundreds of symbols waited.
- A history download that hung, or a queue that crashed on a full disk, was never a fault.
- One message Telegram lost kept it "not working" until the next one, days later.
- A recommendation board that could not be made was in the log alone.
- The printed net worth left out an apartment or a loan it could not count, without a word.
- It took the newest scenario's apartment, whatever Net worth showed.

Found while it was tested: after printing, Esc did not close the window, since its button had been disabled and lost the focus.
