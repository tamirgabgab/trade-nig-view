# Phase WV — Find it, see it whole, know where it came from (plan)

- Status: **WV1 done** (2026-12-24, ADR 0258), **WV2 done** (2026-12-25, ADR 0260), **WV3 done** (2026-12-25, ADR 0263), **WV4
  done** (2026-12-25, ADR 0267), **WV5 done** (2026-12-25, ADR 0268), **WV6 done** (2026-12-25, ADR 0270), **WV7 done**
  (2026-12-26, ADR 0272), **WV8 done** (2026-12-26, ADR 0273), **WV9 done** (2026-12-26, ADR 0274); it waits for the
  user's demo and approval.
- Asked for by the user on 2026-12-24: more research on the interface, 14 proposals, of which the user picked twelve (1, 2, 3,
  5, 6, 7, 8, 10, 11, 12, 13, 14) and asked for rounds. The name is the waveform viewer: find a condition, run until it,
  put two cursors on it.
- **No calculated number moves** (but those WV9 corrected, ADR 0274). The phase finds, gathers and explains what the app
  already computes. A new number (the difference between two cursors, a period's return beside another's) is a subtraction or
  a ratio of numbers on screen.
- The review ran the app on the E2E data. What only the user's data can show is in [Left out](#left-out).

## The proposals
| # | Proposal | Today | Round |
|---|---|---|---|
| 1 | **Find a condition on the chart:** type `rsi(14) < 30` and jump from one occurrence to the next, "17 of 55" | The Logic analyzer marks the occurrences of a rule; nothing jumps between them. `POST /api/lanes` answers in 38 to 70 ms on 6,500 daily bars | WV1 |
| 2 | **Replay until a condition:** the replay stops on the bar where it becomes true, as a breakpoint does | The replay stops only by hand | WV1 |
| 3 | **Two cursors, A and B:** every value at A, at B and the difference | The Data window reads one bar | WV2 |
| 5 | **A period over another:** one symbol twice on one axis, this year over 2022 | Compare lines up different symbols on the same dates | WV2 |
| 6 | **A wall of charts:** a watchlist, the Screener's results or Holdings as 12 to 30 small charts | The grid stops at four | WV4 |
| 7 | **A page for a symbol:** holding, thesis, note, alerts, decisions and events in one place | They are on the chart, Portfolio, Alerts, the Journal and the Calendar | WV7 |
| 8 | **A page for a day:** what moved, what fired, what was traded and decided, the headlines | Today shows only since the last look | WV6 |
| 10 | **The portfolio's calendar:** each day coloured by its gain or loss | `DayCalendar` is used only by the backtest | WV5 |
| 11 | **The way of the money:** from the deposits to today's value through prices, the dollar, dividends, fees and tax | A table (What made the profit) | WV5 |
| 12 | **Ctrl+K reaches everything:** tabs, settings, notes, watchers, saved screens and runs; a calculator | 6 of 12 searches found nothing (`commission`, `my rules`, `capital gains`, `aapl note`, `23.56*100`, `rebalanc`). Part of it was offered on 2026-12-17 and not picked then | WV3 |
| 13 | **An action on several symbols:** pick rows, then compare, add to a list or create alerts | One symbol at a time | WV3 |
| 14 | **Where a number comes from:** `Alt`+click shows its formula, inputs, source and date | The learn pages explain the method, not this number | WV8 |

Four small faults the review measured, fixed in WV1:

| # | Fault | Where |
|---|---|---|
| F1 | The results table is wider than its column at window widths 1280 to 1600: by 97, 75, 57 and 17 px at 1280, 1366, 1440 and 1600. Trades and Survives are cut. **Fixed in BT0** (2026-12-24), with an E2E check at 1280 and 1440 | Strategy, widened › Leaderboard |
| F2 | The name and its number stand at opposite edges of a 1920 px screen | Portfolio › Net worth |
| F3 | A gain is written without its sign (`₪45,080.09`), while Today writes `+₪55.88` | Portfolio's headline and Holdings |
| F4 | Two buttons side by side both read **Download CSV** (their accessible names differ) | Sectors › Events |

## Rounds
The model is the one recommended for the round's session, as in [LK_PLAN.md](LK_PLAN.md): **Opus** where something new is designed and a
mistake is costly, **Sonnet** where the parts exist and the round puts them together.

| Round | What (proposal) | Main risk | Model | Effort | Size | Needs |
|---|---|---|---|---|---|---|
| WV1 | **Find and run until** (1, 2), and the four faults | A replay that tells the future: a count, a mark or an arrow past its bar | Opus | high | L | — |
| WV2 | **Two cursors, and a period over another** (3, 5) | The cursors' drag against the drawings, the alerts' lines and a pan; two periods with a different number of sessions | Opus | high | L | — |
| WV3 | **Ctrl+K reaches everything, and several symbols at once** (12, 13) | The calculator must never run text as code; a selection that means the same in every list | Sonnet | high | L | — |
| WV4 | **The wall of charts** (6) | Thirty charts must not mean thirty downloads, nor a slow scroll | Sonnet | high | M | WV3 |
| WV5 | **The portfolio's calendar, and the way of the money** (10, 11) | The steps must add up to the value exactly; amounts that Hide amounts must hide | Sonnet | high | M | — |
| WV6 | **A page for a day** (8) | A past day told with what was known only later | Opus | high | L | WV5 |
| WV7 | **A page for a symbol** (7) | A page that repeats others and drifts from them: it shows their own parts | Opus | high | L | WV6 |
| WV8 | **Where a number comes from** (14) | An explanation that is not what was computed: it is written by the code that computes the number | Opus | high | L | WV5 |
| WV9 | **The close:** the guide and its pictures, a review of the phase, one demo | — | Sonnet | medium | S | all |

**Order:** the chart first (WV1, WV2), then the ways to get around (WV3, WV4), the portfolio (WV5), and the pages that gather
(WV6, WV7), each opened from what came before: a day of WV5's calendar opens WV6's page. WV8 is last because it touches the numbers of
all of them. Once the faults of WV1 are in (F2 and F3 are in `frontend/src/portfolio`), WV2, WV3 and WV5 can run in parallel sessions.

Each round takes its ADR and demo step numbers when it starts, from `HANDOFF.md`: Phase QW's close and the bots' phase (BT) run beside this one.

## WV1 — find, and run until
**Where it stands on:** an expression is already evaluated on the chart's bars by `POST /api/lanes` (LK9): the rule's state on every
bar, and a mark where it became true. Nothing new is computed; `watch.step` stays the only definition of a firing.

- **Find** opens over the chart: a field for the condition (the expression language, checked as it is typed, with the full editor and the saved
  expressions), **Previous** and **Next**, and "17 of 55". The bar found comes to the middle of the chart at the same zoom and is
  marked.
- **In a bar replay** Find knows only the bars up to the replay's own: the count, the marks and Next stop there. Nothing says whether the
  condition comes later.
- **Replay until:** the replay plays, and pauses on the bar where the condition became true. If it does not come, the replay ends at the
  latest bar as today. Every value is read on closed bars up to that bar.
- A condition that is a number, one with a mistake, no occurrence at all, a symbol that changed: each says so in the bar.
- **The four faults** above, each measured before and after.

**The user's answers (2026-12-24, before the round):** `Ctrl+F` on the chart alone, with Ctrl+K and the chart's right-click menu; one
occurrence is the bar where the condition became true, as the lanes and the alerts count; a replay pauses there while it plays **and** has a
button that jumps to it (a practice: the pause alone); besides an expression, the firings of the watcher open in the Logic analyzer.

**Built** (ADR [0258](adr/0258-find-a-condition-and-run-until-it.md)): `POST /api/occurrences`; the find bar over the charts and the tint behind the
bars; **Run until a condition** on the replay's bar; the four faults. Of F1, measured again: the board fits its column, and the one table
that does not (the symbols of an opened row) scrolls in its own frame.

## WV2 — two cursors, and a period over another
**Built** (ADR [0260](adr/0260-two-cursors-and-an-earlier-period.md)).

The user's answers (2026-12-25), which bind:
- **The cursors' table is in the Data window:** every value at A, at B and B − A.
- **The cursors stay on their dates** when the symbol or the interval changes: one pair for the app, on every chart of the grid. They go when
  they are removed or the app is loaded again, as Find does.
- **Periods are lined up by session:** the first bar on the first, the 50th on the 50th.
- **On the main chart,** opened from the same `+` as Compare.
- **The old period is picked** by a year, from A over B, or by exact dates (day, month, year).
- **At most two** old periods at once.
- **Past the chart's last bar the old line goes on, dashed:** what happened next then, not a forecast. In a replay it shows no bar after the replay's.
- **The small fault of the top bar** (at 1280 px, with a job running, "Unnamed" stands on the bell) is fixed in this round.

How it is built:
- The old line is read from the chart's own bars and drawn in the chart's own prices: `old[k] × chart[start] / old[0]`. So it starts on the
  chart's price on every scale (normal, log, %, indexed), and the replay, ADJ and ETH are the chart's.
- A cursor keeps a day or an instant, never a bar's number. A day is matched to a day, so a Tel Aviv bar does not become New York's day before.

## WV3 — Ctrl+K reaches everything, and several symbols at once
The user's answers (2026-12-25), which bind:
- **Order of the results:** symbols and actions first, as today; then tabs and settings; then what the user saved, each kind under its own
  heading.
- **What is searched, besides what the proposal names** (tabs, settings, symbol notes with their text, watchers, saved screens and runs):
  layouts, watchlists and saved expressions. Not the decision journal and not the theses.
- **The calculator** does arithmetic, percents (`15% of 2400`), a symbol's last price (`aapl*100`) and ₪/$ (`500$ in ₪`); beside the result
  stand the price and the rate it was computed with, and their dates. Enter copies the result. It never runs text as code.
- **The rate** is the source of Settings › Market data (Bank of Israel or Yahoo), as in the rest of the app.
- **Selection** in four lists: the watchlist, the Screener's results, Holdings and Movers. It means the same in all of them.
- **Picking rows:** `Ctrl`+click adds a row, `Shift`+click a range; a checkbox shows on hover, and on every row while something is picked. A plain
  click opens the chart, as today.
- **Alerts on the picked symbols:** one each: a move in percent from yesterday's close, a distance in percent from each symbol's price, or one
  condition on an indicator for all. At most 100 alerts in the app, as today.
- **Compare** adds the picked symbols to the chart as it is: its symbol stays, the picked ones are compared with it, up to three, and the
  earlier comparisons are replaced.

## WV4 — the wall of charts
The user's answers (2026-12-25), which bind:
- **Place:** a page of its own, **Wall**, over the whole window, with the list picked at its top. A **Wall** button in each list opens it on that
  list; Ctrl+K and its own address reach it too.
- **What it shows:** any watchlist, the Screener's result, Holdings, the Movers of Markets, and the rows picked in a list (a **Wall** button in
  WV3's bar).
- **Size:** three to choose from, Small, Medium and Large: about 30, 20 or 12 cards on a screen of 1920. A longer list goes on by scrolling, and only
  what is on the screen is loaded.
- **Range:** daily bars, one range for all: 1M, 3M, 6M (the default), 1Y and 5Y. No minute bars.
- **Scale:** each chart fills its card; **Same scale** draws them all in percent on one scale.
- **Drawing:** candles at 1M and 3M, a line of closes at the longer ranges.
- **Order:** the list's own, with a sort by today's change, the change over the range, or the name.
- **On the card** besides the name, the price and today's change: the change over the range, and a thin line at the average cost of a symbol
  that is held (hidden with Hide amounts). Not the earnings, alert or note marks.

## WV5 — the portfolio's days, and the way to its value
The user's answers (2026-12-25), before any code:

- **The calendar's form:** a year of squares, a column a week, as the backtest's calendar, with each month's return in percent under its
  columns.
- **A day's colour:** by its percent; the amount is in the square's tooltip.
- **Years:** one at a time, the newest first, with a picker.
- **A day a fund's balance was typed in** (it can hold the gain of months): coloured with a frame, said in its tooltip, and never the
  year's best or worst day.
- **The steps of the way:** what was put in, the prices, the dollar, the dividends before tax, the interest, all the fees together, and all
  the tax paid together. The table under it splits them otherwise; the sum is one.
- **The tax not paid yet** (everything sold today): the last step, after the value, to what is left. For every account together.
- **Place:** the calendar on Performance under the value's chart; the way on Decisions, over What made the profit, with its period.

Decided without asking: Hide amounts hides the amounts and leaves the percents and the shapes (ADR 0254); deposits less withdrawals is one step;
a click on a day waits for WV6.

## WV6 — a page for a day
The user's answers (2026-12-25), before any code:

- **The order:** the portfolio's result of the day, what moved it, the market, what fired, what the user did, events and headlines, the
  day's note; then what was known only later.
- **Where it opens from:** a square of Day by day, a date of the Calendar and of the Journal's calendar, and a link on Today to the last
  session's page. Not picked: a date typed in Ctrl+K, and the menu of a candle.
- **A day's edge:** the exchange's trading day. An alert on a New York stock at 00:30 in Israel is of the session that ended; a headline after
  the close is of the next session, as the app counts headlines already.
- **A day with no session** opens, with what it has; the arrows jump to the nearest day with a session, something the user did or a note.
- **Scope:** the account and the currency picked in Portfolio, so the total is the square's. Both can be changed on the page.
- **Known later** (how a decision ended, a note or a void added after the day): folded, at the end, with its count.
- **The agents' paper accounts:** a folded section of its own.
- **What fired is kept for 365 days** and not 30: the default rises, and a saved 30 becomes 365 once.

Decided without asking: today's own page says "so far"; a day ahead is refused; the movers are of today's watchlists, and the page says so; a
symbol with no bar on the day is left out, never shown with the bar before it; the movers show percents, not prices (a later split
rescales the closes); "not kept" is said of the days before the oldest message that is stored, not by the setting; no number of the ledger
moves, and no Claude tool reads the page.

## WV7 — a page for a symbol
The user's answers (2026-12-26), before any code:

- **The order, what is mine first:** the name, the price, the next event and the chart on top; what I hold, the thesis and what I did; my note, the
  alerts and what fired, the events and the headlines; folded at the end, the paper accounts and the saved backtests.
- **Where it opens from:** a symbol's menu, the card under the watchlist, and Ctrl+K. Not picked: the symbol's name in Holdings and on a day's page,
  which keeps charting it.
- **Editing:** through today's own windows (the thesis, the note, an alert). Transactions are edited in Portfolio alone.
- **Not held:** the page opens; a symbol sold in full shows what it made and its transactions, one never held says "Not held".
- **The chart:** the wall's, with my average cost and a choice of range; a click opens the full one.
- **How far back:** the 5 newest of each part, and Show all with the count.
- **To another symbol:** a search in the header, and arrows over the open watchlist; every symbol has its own address.
- **In a bar replay** the page of that symbol waits until the replay ends; others open.

Decided without asking: a holding a row by account, with a total of the real ones; a model account is marked and out of it; the watchers of a list or
a universe are shown and not paused or deleted from here; a transaction opens the page of its day; the page shows the chart's symbol when its
address has none; no number is computed on it, and no Claude tool reads it.

## WV8 — where a number comes from
The user's answers (2026-12-26), before any code:

- **Which numbers:** the real portfolio (its value, the day's change, the gains, the return, the rows of Holdings and the tax if sold today; the same
  numbers on Today and on a symbol's page), and a symbol's price and change (the watchlist, a symbol's card and page). Not picked: a backtest's
  results and the indicators' values.
- **How it opens:** `Alt`+click. With no mouse and on a touch screen, **a mode**: `Alt+W` or Ctrl+K makes every number with an explanation a button
  (Tab or a tap), and Esc ends it.
- **How it shows:** a dotted line under those numbers while `Alt` is held or the mode is on; nothing otherwise. Taken out on 2026-12-26 at the
  user's request once seen: only the pointer over such a number changes.
- **How deep:** to the source, a step at a time, with Back: the transaction itself, the bar's close, the Bank of Israel's rate.
- **Where:** a small window beside the number, which it does not cover.
- **Digits:** 2 as everywhere, a line that says the calculation is at full precision, and **Copy** with the full values.
- **A long sum:** its 5 largest rows, one row for the rest with their sum, and Show all: the rows shown always add up.
- **Also in it:** a mark, with the reason, on what is old, typed by hand or left out; and a link to the source (a transaction's day, the symbol's
  chart, the setting an assumption comes from). Not picked: a link to Learn.

## WV9 — the close
The eight rounds are read together, where two of them meet; what is found is fixed, the guide says what is new and where, and the phase has one demo.
No new screen. The review is in [WV_REVIEW.md](WV_REVIEW.md).

**The user's answers (2026-12-26):**
- **The page of a day:** the day's result opens its explanation (its value at the end, less the day before, less what was put in), in shekels and in
  dollars. The rows of *What moved it* do not: they already are the parts of that result.
- **A computed number found wrong** is fixed in the round, with an ADR and a test that fails without it, and the user is told how much it moved. One that
  would move a golden model or a snapshot goes to a separate round.
- **Looks and comfort:** a text, an alignment or a gap is fixed; a change of what a screen shows or how it works is proposed with a picture, not made.
- **The guide's pictures:** all taken again and compared; only those whose screen changed are replaced, not for a date or a clock.
- **The demo:** about 8 steps for the eye, one a screen, on the user's own data and on Windows. What a test asserts moves to the archive with the test's name.
- **The nightly run:** its three random tests that fail on rounding are fixed in a commit of their own, the tests alone; no indicator and no result moves.
- **What is new and where:** a table for this phase in the guide, as Phases LP and LK have.

## Questions to ask before each round
- **WV1:** asked and answered (above).
- **WV2:** asked and answered (above).
- **WV3:** asked and answered (above).
- **WV4:** asked and answered (above).
- **WV5:** asked and answered (above).
- **WV6:** asked and answered (above).
- **WV7:** asked and answered (above).
- **WV8:** asked and answered (above).
- **WV9:** asked and answered (above).

## Left out
- **Not picked:** the trades that differ between two runs (4), and a small window that stays on top (9). Not to be offered again as new.
- **Seen and not proposed:** the warning of a carried price on every tab of Portfolio, and the empty space on wide screens, wait for the user's
  own data (Phase FL).
- **Folding a pane** needs Lightweight Charts 5.4.0 (`setVisible` on a pane); the app has 5.3. It was offered on 2026-12-17 and waits for an upgrade.

## References
- [Lightweight Charts releases](https://github.com/tradingview/lightweight-charts/releases)
- [Document Picture-in-Picture](https://developer.chrome.com/docs/web-platform/document-picture-in-picture) (proposal 9)
