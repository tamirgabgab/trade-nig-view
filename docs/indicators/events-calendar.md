# The events calendar: dates the market and your symbols keep

The **Calendar** page (LP1, ADR 0150; the rail's **Open calendar**) shows dated events: the NYSE's holidays and half
days, the Bank of Israel's rate decisions, and for the watchlists' symbols their earnings, dividends and splits. The
same events are markers on the chart (LP2): **E**, **D**, **S** and **H** above their bars, with your journal's
trades beside them. This page is about the events; the [Calendar indicator](learn:calendar) that reads weekdays and
months inside a strategy is a different thing.

## What it answers

*"Does this stock report before my trade ends? Is Friday a half day? When does it go ex-dividend, and when was the
split that made its old prices look so different?"*

## Formula

**Where each event comes from**, with the source shown beside it:

| Kind | Source | Known since |
|---|---|---|
| Holiday, half day | the NYSE's own calendar (`exchange_calendars`), about a year ahead | published years ahead |
| BoI decision | `backend/config/boi_rate_decisions.toml`, the Bank's published schedule, at 16:00 | the schedule's publication |
| Earnings | your date (the News tab), and Yahoo's calendar ("Yahoo, unofficial, may move") | the company's notice; Yahoo may guess |
| Dividend | Alpaca's corporate actions, on the ex-date, with the amount per share and the pay date | its declaration |
| Split | Alpaca's corporate actions, on the ex-date, as a ratio | its announcement |

**A half day** is a session that closes before 16:00 New York; **a holiday** a weekday without a session. **A
split's ratio** is Alpaca's new rate over its old one, $\rho = n/o$: $\rho \ge 1$ is a split ("4-for-1"),
$\rho < 1$ a reverse split ("1-for-10"). A row without both rates positive is left out.

**Your earnings date wins its quarter.** For a symbol with your date $d_u$, a Yahoo date $d_y$ is kept only in
another calendar quarter:

$$
\text{keep}(d_y) = \big[\, Q(d_y) \ne Q(d_u) \,\big], \qquad Q(d) = \big(\text{year}(d),\ \lfloor (\text{month}(d) - 1)/3 \rfloor\big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $d_u$ | your earnings date for the symbol (one per symbol) | a date |
| $d_y$ | one of Yahoo's dates for it (past and coming) | dates |
| $Q(d)$ | the calendar quarter of $d$ | (year, 0 to 3) |

**A marker on the chart** sits on bar $i$ only when the event's moment falls inside the bar:

$$
s_i \le \tau < e_i
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\tau$ | the event's moment: an exchange day, or a fill's instant read as its exchange day in the symbol's zone | a day or UTC seconds |
| $s_i$, $e_i$ | bar $i$'s start and end: a day (1D), seven days (1W), to the next month's first (1M); $[t, t + \text{interval})$ intraday | days or seconds |

A day event on an intraday chart sits on the day's first bar; an early close and earnings after the close on its
last. A moment no bar holds (a weekend, a holiday, a gap) is not drawn: never moved to another bar.

## Defaults

| Setting | Default | Why |
|---|---|---|
| Kinds shown on the page | all six | filters per kind in the page's boxes |
| Symbols | every watchlist's | the page's Watchlist list narrows it |
| Markers on the bars (Settings › Chart) | earnings, dividends, splits, half days and the journal on; the paper accounts off | the user's answer before LP1 |
| Downloaded window | Alpaca's actions from 2016 (less 60 days) to 400 days ahead; Yahoo's last 25 reports and the coming ones | declared ex-dates come too |
| Refresh | each source of each symbol at most once a UTC day, in the background; a failed one again after an hour | the providers' limits |
| A symbol not read yet | **pending**; the page asks again every 30 seconds | a request never waits for a provider |

## Worked example

November 2026 on a daily chart of a New York stock:

- **Thursday 26 November** is Thanksgiving: a holiday. It has no bar, so it is on the calendar and has no marker.
- **Friday 27 November** closes at 13:00: a half day, **H** above that day's bar; on an intraday chart it sits on the
  day's last bar.
- **A journal fill at 19:30 New York on Friday 20 November** is 00:30 UTC on Saturday the 21st. Read in the
  symbol's zone it is Friday, so its arrow sits on Friday's daily bar, not on a Saturday that has no bar. The same
  instant on a Tel Aviv symbol is already Saturday there, and no bar holds it.
- December has two more: a half day on Thursday 24 December (13:00) and Christmas on Friday 25.

**Earnings.** Yahoo lists a stock's reports on 29 October 2026 and 28 January 2027 (after the close). You enter
2 February 2027. January and February are the same quarter, 2027's first, so your 2 February replaces Yahoo's 28
January; October 2026 is another quarter and stays. The calendar shows 29 October (Yahoo) and 2 February (yours).

**A split** row of Alpaca's with `new_rate` 4 and `old_rate` 1 has $\rho = 4$: "4-for-1". One with 1 and 10 has
$\rho = 0.1$: a reverse split, "1-for-10".

## How to read it

- **Yahoo's dates are estimates** until the company confirms them; "estimated" means Yahoo gives only a window.
  Your own date always wins its quarter, and the journal's sizing and DT8's check read only yours.
- **A dividend's amount is per share of its day,** not adjusted for a later split: what was paid then.
- **No marker is no event on that bar,** not no event at all: a holiday has no bar, and an event outside the loaded
  bars is not drawn. The chip by the legend names the next event past the last bar ("Earnings in 73 days").
- **On an adjusted chart** the journal's raw fill prices sit a little off their candles before a later dividend, by
  that dividend's factor.

## Limits

- **Tel Aviv's holidays are not modelled** (the library's TASE calendar cannot be built): a TASE chart shows none,
  and no NYSE half day either.
- **Dividends and splits are Alpaca's,** so US stocks and ETFs only; old rows have no pay date.
- **Yahoo's earnings pages are unofficial** and can fail or move a date; a refresh replaces what is held from
  Yahoo's first listed report on, so a date that moved goes, even once past.
- **The Bank of Israel's file is refreshed by hand once a year,** when the Bank publishes the next schedule; past its
  last date there are no BoI events. No CPI release dates.
- **An event without a known date is left out,** never guessed.

Information, not investment advice.

## Where it comes from

- `app/data/calendar_events.py` (the store, the merge, Alpaca's rows, the refresher), `app/data/trading_calendar.py`
  (`nyse_days_off`), `app/data/providers/yahoo.py` (`fetch_earnings`), `app/api/calendar.py`,
  `frontend/src/calendar/` and `frontend/src/chart/eventMarks.ts` (`placeMarks`).
- The Bank of Israel's schedule: the URLs and the date read are in the header of
  `backend/config/boi_rate_decisions.toml`.
- ADR 0150 (LP1 and LP2), ADR 0061 (Alpaca's corporate actions), ADR 0128 (your earnings date);
  `docs/LP_PLAN.md`, "Answers (2026-12-12, before LP1)".
- The worked example is checked by `backend/tests/unit/test_lp_learn_examples.py` (the days off, the merge, the
  split) and `frontend/src/chart/eventMarks.test.ts` (the 19:30 fill on Friday's bar).
- Where it is on the screen: the guide's [Calendar](learn:guide-chart#the-calendar).
