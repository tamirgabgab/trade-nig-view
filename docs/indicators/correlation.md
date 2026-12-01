# Correlation

How closely two series move together, day by day, as one number between −1 and +1. The Research view shows it as a
matrix for the sector ETFs, or for one sector's members, and as a line over time for any pair.

## What it answers

*"If technology falls tomorrow, do financials usually fall with it? Do I hold eleven different things, or one thing
eleven times?"*

Two holdings that always move together add little to each other. Correlation measures how much of one's day-to-day
movement comes with the other's.

## Formula

### Daily log returns

$$
r_t = \ln \frac{P_t}{P_{t-1}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t$ | a day **every** series of the set traded | day index |
| $P_t$ | the price on day $t$ (adjusted close for total return, close for price return) | the symbol's currency |
| $r_t$ | the log return of day $t$ | about $\pm 0.01$ a day; the first day has none |

Every series of the set is first cut to the days all of them have. A matrix built from pairs on different days need
not be a correlation matrix at all (it can describe movements no set of series could make).

### The correlation over a window

$$
\rho_{ab} = \frac{\sum_{k} (a_k - \bar a)(b_k - \bar b)}
                 {\sqrt{\sum_{k} (a_k - \bar a)^2 \;\sum_{k} (b_k - \bar b)^2}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $W$ | the window: the last $W$ common days | 63 by default; 21, 126 or 252 on choice |
| $a_k,\ b_k$ | the two series' returns on the window's day $k$ | $k = 1 \dots W$ |
| $\bar a,\ \bar b$ | their means over the window | about 0 |
| $\rho_{ab}$ | Pearson's correlation | $-1 \dots +1$ |

There is no value while the window is not full, when it holds a day without a return, or when a series has no
spread in it (the same return on every day, to a billionth of its size): the ratio would be zero over zero.

## Worked example

Four days of returns, in percent:

| Day | $a$ | $b$ | $a - \bar a$ | $b - \bar b$ | product |
|---|---|---|---|---|---|
| 1 | 1 | 1 | −1.5 | −1.75 | 2.625 |
| 2 | 2 | 3 | −0.5 | 0.25 | −0.125 |
| 3 | 3 | 2 | 0.5 | −0.75 | −0.375 |
| 4 | 4 | 5 | 1.5 | 2.25 | 3.375 |

The means are 2.5 and 2.75. The products sum to 5.5; the squares of the two deviation columns sum to 5 and 8.75:

$$
\rho = \frac{5.5}{\sqrt{5 \times 8.75}} = 0.83
$$

## How to read it

- **+1** the two moved together every day (in proportion); **0** knowing one day's move of one says nothing about the
  other's; **−1** they moved against each other.
- **Sector ETFs are mostly high with each other** (0.5 to 0.9): they are all stocks of one market. The interesting
  cells are the low ones (utilities, staples, energy against technology), and the days a low one turns high.
- **A cell opens its pair over time.** Correlations rise in sell-offs: diversification is weakest when it is wanted
  most. A window of 63 sessions shows that; 252 smooths it away.
- **It measures direction together, not size.** A stock that moves three times as much as its sector, always the same
  way, has a correlation of 1.

## Where it comes from

Pearson's product-moment correlation, the standard measure of linear co-movement, on log returns (which add over
time, and are comparable between a 10-dollar and a 1,000-dollar price). The rolling window is the usual way to let it
change.

## Limits

- **Closes hours apart.** Tel Aviv closes before New York opens its afternoon. News after Tel Aviv's close moves New
  York the same day and Tel Aviv the next, so the daily correlation between the two reads lower than the markets
  really move together. The view says so when a set mixes them; inside Tel Aviv, and inside New York, it does not
  apply.
- **Only common days.** Before 2026 Tel Aviv and New York shared four days a week. A return there spans the weekend on
  both sides, which is right, but there are fewer of them.
- **A short window is noisy.** Over 21 days a correlation of 0.3 and one of 0.6 are hard to tell apart.
- **Linear only.** Two series can depend on each other strongly and still have a correlation near 0.
- **Members are today's.** A matrix of a sector's members is of the leading stocks of 2026; see
  [market breadth](learn:market-breadth#limits).
