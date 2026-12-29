# ADR 0293 — Tel Aviv's days off, the US releases, and a holding's prices from a file

- Status: Accepted (2026-12-29)
- Round: DH3 of Phase DH ([DH_PLAN.md](../DH_PLAN.md)). Builds on ADR 0150 (the calendar), 0178 (Tel Aviv's sessions), 0186 (the iCalendar file), 0191 (the user's own
  prices) and 0270 (the day page). No change of `app.db`, no new dependency.

## Context
- The calendar had New York's holidays only, though the watchlists and the portfolio hold Tel Aviv's securities.
- Of the macro events it had only the Bank of Israel's decisions.
- A holding with no bars took its prices one at a time in a form: a fund's history is hundreds of days.

The user chose (2026-12-29): five US releases, their dates only, in a committed file renewed once a year; one filter for all five; on the calendar, Today and the day page and not on
the chart; Tel Aviv's days off by the rule New York's follow; a file's price replaces the same day's after it was seen; and for a shekel holding the unit is said for each file.

## Decisions
- **Tel Aviv's days off** come from `exchange_calendars`' XTAE, which the app already had (`tase_days_off`). Its names for the second days of a holiday are replaced by the usual ones.
  A half day is a close before the commonest of its weekday in its year, as a Friday's session is always shorter. `sessions("tase")`, which every computation reads, is unchanged, and
  the events study keeps to New York's holidays: no number changes. Checked against the real trades of 2020 to 2026: no day marked closed had one.
- **The US releases** are `backend/config/us_macro_events.toml`: the Fed's decisions from its own calendar, and the CPI, the jobs report, GDP and PCE inflation from the schedule
  the Office of Management and Budget publishes for all the principal indicators, with BEA's checked again against BEA's own file. The Bureau of Labor Statistics refuses automated
  reading, so its site is not read, by the app or by a script. Each event says whose release it is, the day the dates were read, and that they may move.
- **A kind of event is known from a day to a day** (`known` in `/api/calendar` and `/api/day`). A month or a day outside says so: an empty day must not look like a day with nothing
  on it. The release dates begin in January 2027.
- **A file of prices is read by the ledger import's reader** (its encodings, delimiters, numbers and dates) into two columns, guessed and changeable (`app/ledger/price_file.py`).
  `POST /api/ledger/price-file/{symbol}` writes nothing: it gives each row's price beside the one kept, or why the row is skipped. `PUT /api/ledger/price-days/{symbol}` writes many days
  at once or none, and is its own undo, as a day may be given no price.
- **Shekels or agorot has no default.** A file does not say its unit, and a wrong one is a hundred times off. A line warns when the prices are 30 times the known ones or
  more, or as much under them.
- **The app reads no fund's price from a site.** The file is the user's, and its text is data.

## Not done
- **A closure that was not planned** (an election day) is not known ahead, nor is a release that was moved after the file was read.
- **Forecasts and results** of the releases, and the releases on the chart.
- **2026's release dates**: the file begins with 2027.

## Renewing the dates, once a year
In December, when the next year's schedules are out: the Fed's calendar page and OMB's "Schedule of Release Dates for Principal Federal Economic Indicators". Then `from`, `until`, `read_on`
and the dates in the file. The demo day (step 2344) fails once `until` has passed.

## The review
Nine findings, each with a test that fails without its fix, six of them in reading a file:
- One with no header lost its first rows when a later row had no price, was named by a repeated value, or could not be saved at 5,001 rows. Its first row alone now decides.
- A price of three decimals (`101.123`) in a semicolon file was read a thousand times too large.
- A workbook, or a file cut in the middle, was an error of the server, in the ledger's import too. Both say to save it as CSV.
- A column of a change, or of the previous close, was taken for the price.
- Today left out a release's time, the focus was lost on the way back from the file, and the months before 2027 looked as if they had no release.
