# Calendar (`calendar`)

The date and time of each bar as numbers a rule can test: the weekday, the day of the month, the month, the hour and
minute of an intraday bar, and where the bar's session sits in its month's trading days. With `eq` and `in` it writes
calendar rules such as "buy on Monday", "sell on the last trading day of the month" or "only in January".

## What it measures
Nothing about the price: it reads the bar's own date. The question it answers is "when is this bar?", so that a
strategy can act on a day, not only on a price pattern. Calendar effects (the turn of the month, a weekday, January)
are among the most tested ideas in markets; most of them are small, change over time and cost more to trade than they
earn, which is why a calendar rule should always be run with its costs and checked in research before it is trusted.

## Formula
For bar $t$ with session day $d_t$ (days since 1970-01-01, a Thursday):

$$
\textcolor{#2962FF}{\text{weekday}_t} = ((d_t + 3) \bmod 7) + 1, \qquad
\textcolor{#00BCD4}{k_t} = |\{ s \in S : m_0 \le s \le d_t \}|, \qquad
\textcolor{#F23645}{r_t} = |\{ s \in S : d_t < s < m_1 \}|
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\textcolor{#2962FF}{\text{weekday}_t}$ | ISO weekday (`weekday`): Monday = 1 ... Sunday = 7 | 1 to 7 |
| `day`, `month` | the day of the month and the month of $d_t$ | 1 to 31, 1 to 12 |
| `hour`, `minute` | the start of an intraday bar in the chosen time zone (empty on daily and longer bars) | 0 to 23, 0 to 59 |
| $\textcolor{#00BCD4}{k_t}$ | the trading day of the month (`trading_day`): 1 on the first trading day | 1 to about 23 |
| $\textcolor{#F23645}{r_t}$ | the trading days left in the month after this one (`trading_days_left`): 0 on the last | 0 to about 22 |
| $S$ | the calendar's sessions (trading days) | a set of days |
| $[m_0, m_1)$ | the month of $d_t$ | days |

The session day of an intraday bar is its exchange [session](glossary:session) (a futures session that opens at 18:00
New York belongs to the next day, as its daily bar does).

## The calendar
`By exchange` (the default) takes the chart symbol's exchange:

- **NYSE** (US stocks, ETFs, indices): the exchange's own calendar with its holidays (from the `exchange_calendars`
  library), from 1990 to about a year ahead. A month outside it gives empty values.
- **TASE**: its trading weekdays (Sunday to Thursday, Monday to Friday from 2026-01-05), **without holidays**: the
  library's Tel Aviv calendar cannot be built at the moment.
- **Monday to Friday**: 24-hour markets (futures, forex) and synthetic symbols.
- **Every day**: a market that never closes (crypto): every day is a trading day, and a day is a UTC day.

The **time zone** of `hour` and `minute` is the symbol's own by default (New York for US symbols, Jerusalem for TASE
ones); it can be set to New York, Jerusalem or UTC, for example to read a US stock in Israel time.

Holidays are published in advance, so knowing on a Wednesday that Friday is a holiday is not looking ahead: every
value at bar $t$ depends on bar $t$'s date only, never on later bars.

## Filling on the same bar
A rule that tests only the calendar is known before the bar starts, so a strategy may fill it at that bar's open or
close ("buy Monday at the open, sell Wednesday at the close"). A rule that reads a price or another indicator is known
only at the close and fills at the next open, as every other rule.

## Kernel, lag and noise
Not a filter: exact values of the date, with no lag and no noise.

## Defaults
| Param | Default | Why |
|---|---|---|
| Calendar | By exchange | The symbol's own trading days |
| Time zone | By exchange | The symbol's own clock |
