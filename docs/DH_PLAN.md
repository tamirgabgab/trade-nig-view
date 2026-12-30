# Phase DH — What the review of 2026-12-28 found missing (plan)

- Status: **DH0 done** (2026-12-29, ADR [0290](adr/0290-falls-warnings-and-a-plan-that-says-why.md)). **DH1 done**
  (2026-12-29, ADR [0291](adr/0291-an-encrypted-second-copy-and-a-page-that-speaks-to-its-server-alone.md)). **DH2 done** (2026-12-29, ADR
  [0292](adr/0292-kept-results-one-step-reads-and-a-chart-that-waits.md)). **DH3 done** (2026-12-29, ADR
  [0293](adr/0293-tel-avivs-days-off-the-us-releases-and-prices-from-a-file.md)). **DH4 done** (2026-12-29, ADR
  [0294](adr/0294-the-whole-net-worth.md)). **DH5 done** (2026-12-30, ADR
  [0295](adr/0295-the-allocation-and-the-income-over-time.md)). **DH6 done** (2026-12-30, ADR
  [0296](adr/0296-today-as-a-home-page.md)). **DH7 done** (2026-12-30, ADR
  [0297](adr/0297-a-second-window-that-follows.md)). **DH8 done** (2026-12-30, ADR
  [0298](adr/0298-what-works-in-the-background-and-a-month-on-paper.md)). **DH9 done** (2026-12-30, ADR
  [0299](adr/0299-the-close-of-phase-dh.md); the review: [DH_REVIEW.md](DH_REVIEW.md)). **The phase is built, and waits for the user's demo.**
- Asked for by the user on 2026-12-28: a wide review of the interface with proposals in several fields (look, speed, charts, data, security).
  On 2026-12-29 the user took **all** of them.
- The review: 22 screens on the E2E data with a sample ledger at 1440 × 900, the time and the requests of each, the answer times with 400
  transactions, the server's headers, and the earlier plans (what exists or was turned down for good was not proposed again).
- **Safety, unchanged** (CLAUDE.md §10): paper only, no broker, no credential, the ledger stays out of every Claude tool until its switch.

## What was measured
| What | Number |
|---|---|
| A page's first paint | 0.14 to 0.20 s: the size of the code is not a problem |
| Requests of every page, Calendar too | at least 27, about 740 KB, 547 KB of them the bars of the chart under it |
| `/ledger/var` with 400 transactions, each time it is asked | 2.2 to 2.5 s |
| `/today` with the same | about 1.2 s |
| The other pages of the ledger | 0.3 to 0.9 s each, computed again every time |

## Rounds

| Round | What | Size | Needs | Model | Effort |
|---|---|---|---|---|---|
| DH0 | Quick fixes: the portfolio's falls, its warnings in one line, the name of the Apartment tab, a plan with no trade that says why | S | — | Sonnet 5.6 | medium |
| DH1 | Security: an encrypted backup and its restore; protective headers (CSP, no framing); scans of keys and libraries in CI | M | — | Opus 5.6 | high |
| DH2 | Speed: the ledger's numbers kept until something changes; pages that do not load the chart under them | M | — | Opus 5.6 | high |
| DH3 | Data: Tel Aviv's holidays in the calendar, macro events of the US, prices from a CSV | M | — | Sonnet 5.6 | high |
| DH4 | The whole net worth: loans and other assets, and what it is made of over time (`app.db` changes) | L | — | Opus 5.6 | high |
| DH5 | Charts: the allocation over time, dividends by month | M | DH2 | Sonnet 5.6 | high |
| DH6 | Today as a home page: the portfolio's chart, the near events and the goals, in cards the user picks and orders | M | DH2, DH3 | Sonnet 5.6 | high |
| DH7 | A second window whose chart follows the first one's symbol | M | DH2 | Opus 5.6 | high |
| DH8 | A status page of the background services; a monthly report of the portfolio to print | M | DH4, DH5 | Sonnet 5.6 | high |
| DH9 | The close: a review of the phase, the numbers above measured again, the guide, one demo | M | all | Opus 5.6 | high |

## Questions to ask before each round
- **After DH0, a round of its own if wanted:** by currency, should a plan convert the cash an account already has, and buy with it? It changes
  numbers.

## DH0 — the user's answers (2026-12-29)
- **Cash already in an account, by currency:** only the message is fixed; the rule stays.
- **The table of falls:** five, as in a backtest, with a column of the benchmark on the same days.
- **What folds:** only the prices carried from an earlier day. Every other warning stays in sight. It is closed again on the next visit.
- **Near its targets:** within the distance the user set in Settings › Portfolio (**A group farther from its target than**, 5% at first).

## DH1 — the user's answers (2026-12-29)
- **The password:** in `.env`, made by a script that shows it once.
- **Without one:** the copies go on plain, and Settings › Storage says so. One that disappears while encrypted copies are there stops the second
  copy and warns.
- **The old copies:** encrypted on a click, each deleted only after its encrypted one was opened.
- **A vulnerable library:** an issue at night, never a red push. The app's own at any severity, the tools from high.
- Told to the user before the round: GitHub already scans the repository for keys, so ours is a small test beside it.

## DH2 — the user's answers (2026-12-29)
- **Where results are kept:** in memory only. A copy on the disk would spare one computation after a start, and be a second copy of the ledger.
- **Computed ahead at the start:** no.
- **The target:** a screen of the portfolio asked again within 0.1 s, and no bars asked for by a page that shows no chart. Met, but for Decisions (0.13 s).
- **Reading bars:** mended at the source, for the whole app, not for Today alone.
- **An action on a page that needs the chart's bars:** the chart loads at that moment.
- Told to the user before the round: Today was slow in reading bars, not in the ledger, as the table above had it.

## DH3 — the user's answers (2026-12-29)
- **The macro events:** five of the US (the Fed, CPI, jobs, GDP, PCE), dates only, in a file renewed once a year, as the Bank of Israel's. One filter for
  all of them. On the calendar, Today and the day page, not on the chart.
- **Tel Aviv's days off:** by New York's rule, always on the calendar page, and on a chart only when its symbol trades there.
- **A price of a day that has one:** the file's replaces it, after it was seen in the preview.
- **Shekels or agorot:** said for each file, with no default.
- Told to the user before the round: every date of 2027 is published already. The Bureau of Labor Statistics refuses automated reading, so its dates come from
  the government's one schedule of all the indicators.

## DH4 — the user's answers (2026-12-29)
- **The kinds of assets:** a short list: real estate, a vehicle, money lent, gold and valuables, other.
- **A loan:** a schedule that a balance typed from the bank corrects.
- **An asset between two typed values:** a yearly pace if one is typed (a car's −12%), else the last value.
- **The apartment and its mortgage:** the Planner's, with the bank's balance typed beside it.

## DH5 — the user's answers (2026-12-30)
- **The allocation opens in** percent; shekels in a click.
- **Many holdings:** the eight largest, and the rest together.
- **The income's bars:** received against the tax withheld, not by holding.
- **Interest on cash:** always with the dividends.

## DH6 — the user's answers (2026-12-30)
- **The page at start-up:** the chart, as before.
- **The portfolio's chart:** the value in shekels, or the growth beside an index; shekels at first.
- **Coming up:** what is held and the market, not every watchlist.
- **The first order:** what is, then what is new.

## DH7 — the user's answers (2026-12-30)
- **Who leads:** the main window alone; a symbol picked in the second one stops it.
- **What follows:** the symbol always; the interval and the crosshair by two choices, off at first.
- **A symbol clicked in a page's window:** on the main window's chart, and the page stays.
- **How many follow:** one.

## DH8 — the user's answers (2026-12-30)
- **The status:** a page of its own, opened by the dot in the top bar.
- **A service that fails or is late:** the dot, and one message in the notification centre; not Telegram.
- **The report's length:** up to three pages; what does not fit is counted.
- **What is in it:** everything, by parts that are ticked, and the ticks are kept.

## DH9 — the user's answers (2026-12-30)
- **Cash already in an account, by currency:** stays as it is.
- **A wrong number the review finds:** mended and reported, before and after; asked only when there is more than one reasonable answer.
- **The steps for the eye:** kept as they are, none merged. Two were already done (2334, 2336).

## Left out
- **A private repository:** the user's own setting on GitHub. A push takes about 270 minutes of jobs, which a private one counts.
