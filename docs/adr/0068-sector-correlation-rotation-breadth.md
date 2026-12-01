# ADR 0068 — Sector research II: correlation, a rotation formula of our own, breadth, and survivorship (E3)

- Status: Accepted (2026-12-01)

## Context
E3 of `docs/SECTORS_PLAN.md`: a correlation matrix of daily log returns over a window, by sector or by member; a
rotation chart (relative strength against relative momentum, a quadrant chart with each sector's trail); and breadth
(the share of members above their 50- and 200-day averages, an advance/decline line). The published Relative
Rotation Graph's formula is proprietary, so the plan asks for a documented formula of our own. And the five stocks of
each sector were chosen in 2026, so anything computed from members over past years looks better than it was. The
user chose (2026-11-30): the ratio over its EMA, centred at 100, with 63 and 21 sessions and a trail of 8 weekly
points; `adj_close` for correlation and rotation and `close` for breadth; breadth of all 55 US stocks by default, a
sector or Tel Aviv on choice, one year by default with the warning; a 63-session matrix of the 11 ETFs and SPY, to
which `TA35.TA` can be added with a note that the closes are hours apart.

## Decision
**Correlation** (`app/analysis/sectors.py`)
- Daily log returns `r_t = ln(P_t / P_{t-1})` of every series on the days **all** of the set have (`common_all`):
  a matrix of pairs on different days need not be a correlation matrix. Pearson's `ρ` over the last `W` of them
  (`correlation`), and one pair at every bar (`rolling_correlation`). `W` is 63 by default; 21, 126 or 252.
- No value while the window is not full, where it holds a missing return, or where a series has **no spread** in
  it: its sum of squares about the mean within `1e-18` of its plain sum of squares (a billionth, squared). Equal
  returns bar after bar leave only the rounding of the mean, and a correlation of that is noise (a property test
  found 0.60 where two computations of the same thing disagreed).
- The sets (`/sectors/correlation`): the sector ETFs with the market; with `tel_aviv`, the other markets' indices
  too, and the answer says `asynchronous` (Tel Aviv closes hours before New York, so a daily correlation between
  them reads low); or one group's benchmark with its members, and the answer says `survivorship`. A set that holds
  an index is compared by price returns for every series.

**Rotation: ChartLab's own formula**
- With the relative price `R_t = P_t / B_t` on the two series' common days and the chart's own EMA
  (`app.indicators.core.ema`: an SMA seed, NaN during warm-up; one implementation, CLAUDE.md §2):
  `X_t = 100 · R_t / EMA_n(R)_t` (**relative strength**, `n = 63`) and `Y_t = 100 · X_t / EMA_m(X)_t`
  (**relative momentum**, `m = 21`). `X` exists from bar `n - 1` and `Y` from bar `n + m - 2`; each reads bars up to
  its own only.
- The quadrants around (100, 100): leading (`X ≥ 100, Y ≥ 100`), weakening (`X ≥ 100, Y < 100`), lagging (both
  below), improving (`X < 100, Y ≥ 100`). The trail is the last 8 positions, 5 bars apart.
- What the formula means, from its hand vectors: a series that tracks its benchmark sits at the centre; a steady
  gain of `g` a bar settles at `X = 100 (1 - (1 - α) e^{-g}) / α` with `Y = 100` exactly (strength without
  momentum); only a gain that is still growing lifts `Y` above 100.
- Not the Relative Rotation Graph's formula: the names of the quadrants are common usage, the numbers are not
  comparable with other tools, and the view and the learn page say so. The axes are named "relative strength" and
  "relative momentum", not after the published ones.
- `/sectors/rotation`: the sector ETFs against the market by default (no survivorship: a fund held what its index
  held then); a group's members against its benchmark on choice (by price against an index).

**Breadth**
- `A_N(t)`: of the members that have a close and their own `N`-bar SMA on day `t`, the percent whose close is above
  it, for `N` = 50 and 200; and the advance/decline line, the running sum of members up less members down. On
  closes (the price: "above its 200-day average" is defined on it). The SMA is `app.indicators.core.sma`.
- **A member's own bars.** Its average is over its own last `N` closes, as its chart draws it, and its advance or
  decline is against the last day it traded. A day it did not trade costs it that day's count and nothing after.
  (The first version averaged on the group's calendar, where one missing bar blanked a member for the next 200
  sessions; found in review.)
- **A group's session** is a day at least half of its members traded (`/sectors/breadth`). A day only a few have,
  the newest day while the queue refreshes the members one at a time or a stray bar on a holiday, is left out: its
  share would be those few members'.
- **A tie is not above.** A close within a billionth (relative) of its average is on it: prices rounded to cents
  sit exactly on an average now and then, and the order of a floating-point sum must not decide the side (the
  golden model and the code disagreed on one bar of 6,500 until this was defined).
- The answer carries what each share is a share of (`counted50`, `counted200`), and the range is a number of years
  back from the group's own last day.

**Survivorship**
- Every view of members carries one warning (`Survivorship.tsx`): breadth always; correlation and rotation when a
  group's members are shown. It says the members are the leading stocks of 2026, that a stock leading in 2026 mostly
  rose to get there, so over past years the view looks better than the sector was; and it offers the sector ETFs as
  the cleaner series (a button to the rotation map on the ETFs). Breadth shows one year by default. The learn page
  `market-breadth` explains it at length; `correlation` and `sector-rotation` point to it.

**The views** (`frontend/src/research/`): three more tabs of the Research view. The matrix is a table with the
number in every cell on a diverging scale (the accent for together, the warning colour for apart, the background at
zero); a cell opens its pair over time. The rotation map names every symbol at its head (eleven series are not told
by eleven colours), draws the pointed one in the accent, and repeats the numbers in a table. Breadth draws two named
lines on one 0 to 100 axis and the advance/decline line on its own (never two scales on one chart). One `LineChart`
serves the relative strength, the pair's correlation and breadth.

**Verified:** hand vectors of every function (the correlation by its sums, the rotation of three bars, the steady
gain, the breadth table with a late listing and a halt); golden scalar models on every bar of every golden data set
(`rtol=1e-9, atol=1e-12`), breadth also with bars knocked out; properties (no value reads a later bar; a matrix is
symmetric, bounded and 1 on its diagonal; the price unit does not matter; a day nobody traded changes no other day;
mirrored prices mirror the line); the API against the CSV files through the golden models.

## Consequences
- The rotation map cannot be checked against a published RRG; it can be checked by hand.
- Daily bars make a noisier map than a weekly one; the two lengths are choices in the view.
- With five members a share moves in steps of 20 points; the view says so for a small group.
- Before a group has half of its members listed it has no sessions: a breadth of one stock is not shown.
- Tel Aviv's calendar in `trading_calendar.py` has no holidays, which does not matter here: every alignment is
  on the bars' own dates.
- A real index's breadth needs its membership as it was on each day, which the universe does not hold; that would be
  the cure for survivorship, and it is out of scope.

## Alternatives considered
- **A z-scored rotation** (each axis divided by its rolling standard deviation, as the published chart is thought
  to do): closer in look, another window and another warm-up, and numbers nobody can check by hand (the user chose
  the plain ratio).
- **SMA for the rotation's averages:** easier by hand, but it jumps when an old bar leaves the window.
- **Pairwise-complete correlations** (each pair on its own common days): more days for some cells, and a matrix
  that may not be a correlation matrix.
- **Forward-filling a member through a day it did not trade:** a made-up close (CLAUDE.md §6: never fabricate
  values); the member is left out of that day's count.
- **Breadth on adjusted closes:** consistent with the other measures, but not the definition anyone means by "above
  its 200-day average", and not what the chart shows without ADJ.
- **Hiding the member views:** the warning is more honest than the absence, and the leading stocks' present state
  is worth seeing.
