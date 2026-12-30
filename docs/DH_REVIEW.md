# Phase DH review: the nine rounds read together (DH9)

> Created by DH9 (2026-12-30), the close of Phase DH (the plan: [DH_PLAN.md](DH_PLAN.md)). Rounds DH0 to DH8 (ADRs 0290 to
> 0298) were read together, above all where two of them meet. What changes behaviour is in ADR
> [0299](adr/0299-the-close-of-phase-dh.md).
>
> **Severity:** high = a wrong number, or a promise broken, in common use; medium = wrong or misleading in a case that will come;
> low = a small gap.

## In one paragraph
The phase set out to mend what a wide review of the interface found missing: speed, data, security, the whole net worth, and a
view of what works behind the pages. It holds: every page of the portfolio answers within 0.14 s when asked again, no page but
the chart brings the chart's bars, and an encrypted backup was restored on an empty folder and upgraded. The review found 24 gaps,
none of high severity, and its own fixes made four more, mended before the push. All are fixed. On a ledger with a row of every kind, no number moved.

## What was measured, before the phase and after it
400 transactions on the E2E prices, the same script and machine; "again" is a second request with nothing changed.

| What | Before | After, the first time | After, again |
|---|---|---|---|
| `/ledger/var` | 2.2 to 2.5 s, every time | 1.9 s | 0.10 s |
| `/today` | about 1.2 s, every time | 0.61 s | 0.05 s |
| The other pages of the ledger | 0.3 to 0.9 s, every time | up to 0.28 s | 0.01 to 0.14 s |
| Bars of the chart under a page that shows none | 547 KB | 0 | |
| A page's data | about 740 KB | 171 to 211 KB (Markets 281) | |
| A page's requests | at least 27 | 20 to 24 (Today 27, Portfolio 29) | |
| A page's first paint | 0.14 to 0.20 s | 0.14 to 0.18 s (the chart 0.25) | |

The slowest page asked again is Decisions, 0.14 s, as DH2 left it.

## How it was read
- **The code, three reviews side by side:** the portfolio's numbers (DH0, DH2, DH4, DH5, DH8's report); the pages and the windows (DH2,
  DH6, DH7, DH8); and the server: backups, security, background services (DH1, DH2, DH3, DH8).
- **The numbers:** 60 random ledgers, where the headline, Performance's last day, the net worth's portfolio, the allocation of each day in
  five cuts and the chain of the months must agree; six of them stay as a test. Then 27 answers of the ledger's endpoints, field by field, before
  and after the fixes: identical.
- **The encrypted backup, end to end:** a version 20 `app.db`, encrypted, restored in an empty folder, started and upgraded to 21.
- **The guide:** what the phase added, against the app; and all its pictures taken again, of which the 15 whose screen had changed were
  replaced.

## Findings

### The portfolio's numbers

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 1 | medium | The printed net worth left out the employer's vested shares without a word | **fixed:** the paper says so | `MonthDialog.test.tsx` |
| 2 | medium | In the portfolio's first month, everything owned before it was printed as ₪0 before and its whole value as a change | **fixed:** a dash, not known | `MonthDialog.test.tsx` |
| 3 | medium | Stress, with an apartment: what its net worth could not count was not said | **fixed** | `StressTab.test.tsx` |
| 4 | medium | Any dividend typed for a symbol hid every announced one with an earlier ex date, in every account | **fixed:** a row stands for one, the one paid nearest to its day, in its own account | `test_ledger_allocation.py` |
| 5 | low | With no Bank of Israel rate at all, nine answers counted a dollar as a shekel, with only a warning (1,000 shekels and 10 dollars were ₪1,010) | **fixed:** refused, as Performance refuses | `test_ledger_one_number.py` |
| 6 | low | A dividend typed ahead of today was in the tax by year and not in what was received, unexplained | **fixed:** a line says so | `test_ledger_allocation.py` |
| 7 | low | A transaction typed ahead is in the headline and not in the chart under it on Today, nor in the month's report | **fixed:** a line in each says so | `TodayPage.test.tsx`, `test_ledger_month.py` |

### The pages and the windows

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 8 | medium | A setting changed in one window (Hide amounts too) reached the others only after a reload | **fixed:** at once | `settingsSync.test.ts`, step 2376 |
| 9 | medium | A transaction typed in one window left the old value in the others, and on Today | **fixed** | `useWindowLink.test.tsx`, step 2377 |
| 10 | medium | A symbol sent to the main window changed the page under a dialog of its own, with what was typed in it | **fixed:** it waits for the dialog | `useWindowLink.test.tsx` |
| 11 | low | An event of the market clicked in a page's window took that window's old symbol to the main chart | **fixed:** the main window's own | `showOnChart.test.ts` |
| 12 | low | Print worked while the month's numbers were read again after a change | **fixed:** it waits | `MonthDialog.test.tsx` |
| 13 | low | The guide did not name the windows a page opens, nor the background services among the notifications | **fixed** | read against the app |

### Backups, files and the background services

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 14 | medium | After a restart, a second copy that had failed was shown as made, and nothing tried again until the next day | **fixed:** it is tried again every hour, and said until it is there | `test_sealed_backup.py` |
| 15 | medium | A failed copy kept its red dot after its cause was removed in Settings | **fixed** | `test_sealed_backup.py` |
| 16 | medium | Restore stopped with an error when the current `app.db` was damaged, which is what it is for (older than the phase) | **fixed** | `test_sealed_backup.py` |
| 17 | medium | After waking, the calendar did not work for an hour if the network came a few seconds late | **fixed:** tried again in five minutes, once | `test_calendar_events.py` |
| 18 | medium | After two days asleep, Backups was late although its copy was about to be made | **fixed** | `test_status.py` |
| 19 | medium | An alert that waited for the end of the quiet hours made Telegram "not working" all night | **fixed** | `test_notify_service.py`, `test_status.py` |
| 20 | medium | Portfolio rules told the same fault again after every restart | **fixed:** a fault ends after 15 good minutes | `test_status.py` |
| 21 | medium | Three delisted symbols made History "not working" when nothing else was left to download | **fixed:** a provider that answered is no fault | `test_backfill.py` |
| 22 | low | News was late after its interval was made shorter, until the old one ended | **fixed** | `test_status.py` |
| 23 | low | The check of a price file against the known prices was slow on a long history (1.9 s for 5,000 days) | **fixed** | `test_price_file.py` |
| 24 | low | A file that is no table (one line of very many commas) could hold the server for minutes | **fixed:** refused over 500 columns | `test_price_file.py` |

### The review of the fixes themselves
Read again before the push; none of these reached the user.

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 25 | high | A window that heard of another's settings wrote its older Planner and Equity plans over the ones typed there | **fixed:** only a setting that changed moves a plan, over the newest one, and with no other window nothing is read again | `plansOfWindows.test.ts`, `equityFollow.test.ts` |
| 26 | medium | A service that mostly waits (Live prices) would not be told of again after it recovered | **fixed** | `test_status.py` |
| 27 | medium | A second folder just chosen, with older copies in it, was shown as a failure | **fixed:** it gets its copy within the hour | `test_sealed_backup.py` |
| 28 | medium | A damaged `app.db` that still opens stayed open, so Windows would refuse to replace it | **fixed** | `test_sealed_backup.py` |

## Proposed, not made
- **A plan by currency that converts the cash an account already has.** Asked again at DH9: the user leaves it as it is, since it changes numbers.
- **The net worth on paper with the employer's shares:** the days some were sold are not recorded, so their past value is not known.

## Known limits, left as they are
- **While two windows hold the Planner,** each keeps the plan on its own screen; the one typed in last is the one kept.
- **The second folder's failure is known a minute after a start,** when the backups are first looked at.
- **Late, after a sleep,** was tested with a clock that is moved, not on Windows itself.
