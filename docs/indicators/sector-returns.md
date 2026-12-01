# Sector returns

The Research view's first table: how much each sector, and each of its members, returned over a week, a month, three
months, the year so far, one year and three years. This page gives the exact definition of each number, so the same
cell can be worked out by hand from a chart.

## What it answers

*"Which sectors led and which lagged, over which horizon, and inside a sector, which stocks did better than the
sector itself?"*

A sector is read from its ETF (XLK for information technology, XLF for financials, and so on): the fund holds the
sector as the index defines it. A sector's members are the stocks of the universe with that sector; each is set
against the ETF. The ETF itself is set against the market, SPY. The Tel Aviv shares are a group of their own,
against the TA-35 index.

## Formula

### The return of a period

$$
R = \frac{P_e}{P_b} - 1, \qquad b = \max\{\, i \le e : d_i \le a \,\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $e$ | the symbol's last daily bar | bar index |
| $d_i$ | the date of bar $i$ | a calendar date |
| $a$ | the period's anchor date, counted back from $d_e$ on the calendar (the table below) | a calendar date |
| $b$ | the base bar: the last bar at or before the anchor | bar index |
| $P_i$ | the price of bar $i$: the adjusted close for a total return, the close for a price return | the symbol's currency |
| $R$ | the return of the period | a fraction; shown in percent |

The anchor of each period, from the last bar's date $d_e$:

| Period | Anchor $a$ |
|---|---|
| 1W | seven days before $d_e$ |
| 1M, 3M, 1Y, 3Y | the same day of the month 1, 3, 12 or 36 months before (the month's last day when it has no such day: one month before 31 March is 28 or 29 February) |
| YTD | 31 December of the year before |

When the anchor is a day without a bar (a weekend, a holiday), the base is the last close before it: one month back
from a Tuesday whose anchor is a Saturday starts at Friday's close. When the symbol's history starts after the anchor
there is no base bar, and the cell is empty: nothing is made up.

### Total return and price return

$$
R^{\text{total}} = \frac{A_e}{A_b} - 1, \qquad R^{\text{price}} = \frac{C_e}{C_b} - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_i$ | the close of bar $i$, split-adjusted | the symbol's currency |
| $A_i$ | the adjusted close of bar $i$: the close scaled so that each dividend is reinvested on its ex-date | the symbol's currency |
| $R^{\text{total}}$ | what a holder who reinvested every dividend earned | a fraction |
| $R^{\text{price}}$ | the change of the quoted price alone | a fraction |

The two are equal over a period without an ex-dividend date. See [adjusted prices](learn:adjusted-prices).

### Against the reference

$$
\Delta = R_{\text{symbol}} - R_{\text{reference}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $R_{\text{symbol}}$ | the symbol's return over the period | a fraction |
| $R_{\text{reference}}$ | the reference's return over the same period: the sector's ETF for a member, SPY for an ETF | a fraction |
| $\Delta$ | the cell's second line: the difference, in percentage points | typically within ±30 points over a year |

## Worked example

XLK closed at 250.00 on Friday 20 November 2026. Seven days before is Friday 13 November, when it closed at 245.00:

$$
R_{1W} = \frac{250.00}{245.00} - 1 = +2.04\ \%
$$

Over the same week SPY returned +0.50 %, so XLK's second line reads $2.04 - 0.50 = +1.5$ points.

For three months the anchor is 20 August 2026. XLK went ex-dividend on 21 September, paying 1 % of its price. Its
close on 20 August was 230.00, and its adjusted close $230.00 \times 0.99 = 227.70$:

$$
R^{\text{price}}_{3M} = \frac{250.00}{230.00} - 1 = +8.70\ \%, \qquad
R^{\text{total}}_{3M} = \frac{250.00}{227.70} - 1 = +9.79\ \%
$$

## How to read it

- **A row** is a horizon profile: green on the left and red on the right is a recent recovery inside a weak year.
- **A column** ranks the sectors over one horizon. The colour's strength is scaled per column (a week moves less
  than three years), so compare colours down a column, not across a row.
- **The second line** is the cell against its reference. A member with a green cell and a negative second line rose,
  but less than its sector.
- **The last column** is the trend of the [relative strength](learn:relative-strength) against the reference; a click
  opens its chart.
- **Total or price** is the switch above the table. Sectors that pay high dividends (utilities, real estate,
  consumer staples) look weaker by price than they were to hold.

## Where it comes from

These are plain holding-period returns, the quantity every fund fact sheet reports. Counting the periods on the
calendar, not in bars, is what makes "one year" mean the same thing for New York and for Tel Aviv, whose weeks and
holidays differ.

## Limits

- **Each symbol's own last bar.** New York and Tel Aviv do not always have the same last day, so a Tel Aviv row can be
  a day ahead of, or behind, a New York one.
- **Tel Aviv against its index is by price.** The TA-35 index pays no dividends, so a member's second line there is
  a price return against a price return, whichever basis is shown; the member's own cell follows the switch.
- **Shekels and dollars are not mixed.** A Tel Aviv return is in shekels; it is not set against SPY in this table.
- **The members were chosen in 2026.** Five leading stocks of a sector today are stocks that did well: over past
  years they flatter their sector. The ETF's row does not have this bias: the fund held whatever the index held at
  the time.
- **Not a forecast.** A leading sector over one horizon often lags over another.
