# Market breadth

How many stocks take part in a move. An index can rise on a handful of large stocks while most fall; breadth counts
the stocks, one vote each.

## What it answers

*"Is the rise broad, or carried by a few names? And is participation growing or shrinking?"*

Three measures: the share of members above their 50-day average (the short trend), the share above their 200-day
average (the long trend), and the advance/decline line (the day-by-day tally).

## Formula

### The share above an average

$$
A_N(t) = 100 \cdot \frac{\#\{\, i : C_{i,t} > \mathrm{SMA}_N(C_i)_t \,\}}
                        {\#\{\, i : \mathrm{SMA}_N(C_i)_t \text{ exists} \,\}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $i$ | a member of the group | a stock |
| $C_{i,t}$ | member $i$'s close on day $t$ (the price, not the dividend-adjusted one) | its currency |
| $\mathrm{SMA}_N$ | the simple moving average of the last $N$ closes, the same one the chart draws ([SMA](learn:sma)) | its currency |
| $N$ | the average's length | 50 and 200 |
| $A_N(t)$ | the percent of members above their own average | 0 % to 100 % |

Only the members that *have* a close and the average on that day are counted, above and below: a stock listed later
joins when it has $N$ closes. A member's average is over its own last $N$ closes, as its chart draws it: a day it did
not trade (a halt, a missing bar) is not in its window, and costs it that one day's count, not the weeks after. While
no member is counted there is no value. A close exactly on its average (to a billionth) is not above it.

The group's days are the days at least half of its members traded. A day only a few have (a member refreshed before
the others, a stray bar on a holiday) is left out: its share would be those few members'.

### The advance/decline line

$$
AD_t = \sum_{s \le t} \Big( \#\{\, i : C_{i,s} > C_{i,s-1} \,\} - \#\{\, i : C_{i,s} < C_{i,s-1} \,\} \Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_{i,s-1}$ | member $i$'s close on the last day before $s$ that it traded | its currency |
| $\#\{C_{i,s} > C_{i,s-1}\}$ | the members that closed up on day $s$ (advances) | $0 \dots$ the number of members |
| $\#\{C_{i,s} < C_{i,s-1}\}$ | the members that closed down (declines) | $0 \dots$ the number of members |
| $AD_t$ | the running sum, from 0 on the first day shown | a count; its direction matters, not its level |

A member with no close on a day is neither; on its first day it has nothing to compare with.

## Worked example

Three members, 2-day averages:

| Day | A | B | C | above the average | $A_2$ | up − down | $AD$ |
|---|---|---|---|---|---|---|---|
| 1 | 10 | 10 | not listed | none has an average | none | none | 0 |
| 2 | 12 | 8 | not listed | A (12 > 11); B not (8 < 9) | 50 % | 1 − 1 = 0 | 0 |
| 3 | 11 | 9 | 5 | B (9 > 8.5); A not (11 < 11.5); C has one close | 50 % | 1 − 1 = 0 (C has no day before) | 0 |
| 4 | 13 | 9 | 7 | A (13 > 12), C (7 > 6); B is on its average (9 = 9) | 67 % | 2 − 0 = +2 | +2 |

On day 3 the share is of two members, not three: C does not have its average yet. On day 4 it is of three.

## How to read it

- **Above 50 %** more than half the members are in an uptrend on that horizon. Readings above about 80 % are a
  broad advance; below about 20 %, a broad decline.
- **The two averages together.** Most members above the 200-day and few above the 50-day: a pull-back inside an
  uptrend. The reverse: a bounce inside a downtrend.
- **Divergence** is the classic use: the index makes a new high while the share above the 200-day, or the
  advance/decline line, does not. Fewer stocks are carrying it.
- **The line's slope**, not its level: the level depends on the day it starts.

## Where it comes from

Breadth measures go back to the advance/decline counts published for the New York Stock Exchange; the share of
members above a moving average is their modern, bounded form. They are computed over an index's *whole* membership,
as it was on each day.

## Limits

- **Survivorship: the members are today's.** This universe holds five leading stocks of each sector, chosen in 2026.
  A stock is a leader in 2026 mostly because it rose in the years before. The stocks that fell, were acquired or were
  dropped from the index are not here. So over past years this breadth is of a group picked for having gone up: it
  reads higher, and falls less in bad years, than the breadth of the sector or the market really was. The further
  back, the stronger the effect. One year is shown by default for this reason.
- **The cleaner series are the sector ETFs.** A fund held whatever the index held on each day, the losers included.
  For how a sector did, use its ETF's [returns](learn:sector-returns) and its place on the
  [rotation](learn:sector-rotation) map; use breadth here for what the leading stocks are doing *now*.
- **Few members.** With five members a share moves in steps of 20 points, and one stock crossing its average moves
  the line. All the US stocks together (about 55) are steadier; a single sector is a sketch.
- **One vote each.** A small member counts like the largest. That is the point of breadth, and its difference from the
  index.
- **Closes, not adjusted closes.** A large dividend drops the close below an average it would otherwise be above.
