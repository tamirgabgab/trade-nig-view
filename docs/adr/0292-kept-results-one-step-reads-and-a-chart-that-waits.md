# ADR 0292 — Results kept by their input, bars read in one step, and a chart that waits for its visit

- Status: Accepted (2026-12-29)
- Round: DH2 of Phase DH ([DH_PLAN.md](../DH_PLAN.md)). Builds on ADR 0005 (the bar cache), 0062 (the pages over the chart), 0191 (the portfolio's daily
  values) and 0236 (the VaR tested on the past). No change of `app.db`, no new dependency.

## Context
Three things were slow, each measured before it was touched:
- **Every screen of the portfolio computed its numbers again at each request**: 0.2 to 0.6 s with 200 transactions, 2.3 s for the VaR's test on the past.
- **Every page loaded the chart under it**: Calendar asked for 27 things, 740 KB, of which 547 KB were bars nobody saw.
- **Today took 1.8 s.** The plan blamed the ledger; the time was in reading bars. `sqlite3` gives the GIL up at every row and waits for it again, so 6,600 rows are 6,600
  waits. A series took 12 ms alone, seconds beside three other reads, and 27 s beside one busy thread, which holds the GIL 5 ms at a time. Any computation in the
  background slowed every page this way.

The user chose (2026-12-29): the results in memory only; nothing computed ahead at the start; the reads mended at the source, for the whole app; and an action on a page that needs the
chart loads it at that moment.

## Decisions
- **A series is one row** (`BarCache.read`): SQLite joins the bars into one text in C, with no GIL, and numpy reads it. Every number goes as two integers, its whole part and the rest
  times 2^62, and the same query checks that they give the number back exactly; a series with one that they do not (under 0.001 with more bits than fit) is read row by row, as before. It
  costs about 15 ms instead of 12 when nothing else runs. The first version wrote decimals of 17 digits: exact with the SQLite of one machine, and a last bit off on the
  Windows runner, found by the property test on random doubles. A lock around the old read was tried too: it mended the reads beside each other, not the one beside a computation.
- **A result is kept under a digest of its whole input** (`app/ledger/kept.py`): the transactions, the closes, the rates, the days. No event has to remember to drop it, which is
  how a stale number gets on a screen. An input that changed is another key. Two functions are kept: an account's daily values, and one walk of the VaR. The answers themselves are not,
  as they read more than their inputs show.
- **Shared, so read only**: the kept arrays refuse a write. Requests that come together for one result compute it once.
- **The chart mounts with its first visit**, as the other pages do, with the panels around it; then it stays as before. The place asked for is known before the first render, so
  a page opened first is also the first thing drawn. `store/chartLoad.ts` is how a page asks for the chart: `withChart(act)` for a command, `useChartReady` for a dialog.
- **A layout's view waits for a chart that may come late**: its panes' heights apply to whatever symbol the chart opens on, its visible bars only to theirs.

## Measured (200 transactions, 5 symbols, the E2E data)
| What | Before | After |
|---|---|---|
| The portfolio's overview, asked again | 0.22 s | 0.05 s |
| Risk / Income, asked again | 0.26 / 0.33 s | 0.05 / 0.05 s |
| Decisions, asked again | 0.6 s | 0.13 s |
| The VaR on the past, asked again (the first time: 2.2 s, as it was) | 2.3 s | 0.10 s |
| `/today` | 1.8 s | 0.06 s |
| One series read beside a busy thread | 27 s | 0.05 s |
| Calendar opened first: requests, size, requests of bars | 27, 740 KB, 547 KB of bars | 19, 162 KB, none |

The target was 0.1 s for a screen asked again. Decisions misses it: half of what is left is reading the bars.

## Not done
- **The first answer after a change** takes what it took. During market hours a refresh of a holding's bars is a change.
- **The size of the code**: a page's first paint is 0.14 to 0.20 s.

## The review
Four findings, and a fifth found while they were mended, all of one kind: something on a page took for granted that the chart was there. Each has an E2E test that fails without its fix.
- The bars' CSV was refused, as the indicators were still computed. The chart counts as ready once they are done.
- A range picked in the palette was replaced by the view the layout was left on.
- A template lost its panes' heights.
- The chat could not add a drawing to the chart's symbol from a page. The drawings are read under every page, as before; they are small.
- A symbol opened from a page lost the layout's panes' heights, and the next save kept the loss.
