# One point per world or start

The scatter puts every realization of Simulate or Run history on one chart: A's result across, B's up, one point
each. The diagonal is where the two are equal, and a point's colour says what kind of world or start it was.

## What it answers

*"In which worlds does the apartment win, and by how much? Is it the strong markets, the high inflation, the early
starts? And what did the plan look like in that one odd point?"*

A click on a point draws that world or start in **Net worth along the plan**, so the odd point can be looked at
month by month.

## Formula

### Where a point sits

$$
\big(x^{(w)},\ y^{(w)}\big) = \big(S_A^{(w)},\ S_B^{(w)}\big), \qquad
P(A > B) = \frac{\#\{x > y\} + \tfrac12\,\#\{x = y\}}{N}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $S_A^{(w)},\ S_B^{(w)}$ | the two options' scores in realization $w$: the objective, or the real end value for a goal | ₪ or the objective's units |
| $x^{(w)},\ y^{(w)}$ | the point's place: A across, B up, on one scale for both | same as $S$ |
| $\#\{\cdot\}$ | the number of points that meet the condition | 0 to $N$ |
| $N$ | the number of worlds or windows | tens to thousands |

A point below the diagonal is a realization A won, above it one B won, on it a tie. The share below plus half the
share on it is the comparison's P(A > B): the fan's last month.

### The colours

Each realization gets three colours to choose from: the market's yearly return, inflation's, and (in history) the
year it started. The market's return is that of the first option's mix that has one (A to D), in shekels, dividends
in, before fees and tax, its weights restored at every month start:

$$
g_m = \Big( \prod_{k} \sum_a \frac{w_a}{\sum_b w_b}\,\frac{R_a(d_{k+1})}{R_a(d_k)}\,(1 + y_a)^{(d_{k+1} - d_k)/365.25} \Big)^{1/n_y} - 1,
\qquad
\pi = \Big( \frac{\mathrm{CPI}(d_T)}{\mathrm{CPI}(d_0)} \Big)^{365.25/(d_T - d_0)} - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $g_m$ | the mix's yearly return from the first day $d_0$ to the end $d_T$ | % a year |
| $w_a$ | asset $a$'s weight in the mix | any positive numbers |
| $R_a(d)$ | asset $a$'s adjusted close times the shekel rate on the last bar at or before day $d$ | ₪ |
| $y_a$ | an assumed yearly dividend yield, when the asset has one | 0 to 4 % |
| $d_k$ | the first day, every month start between, and the end day | days |
| $n_y$ | the years from $d_0$ to $d_T$ | years |
| $\pi$ | the CPI's yearly rate over the realization | % a year |

The colour is one of four shades by the quartiles of the values shown: the edges are the values at a quarter, half
and three quarters of the way through the sorted list, and a point darker than another sits above more edges. A
realization with no value (a mix with no price on its first day) is grey.

## Worked example

The five realizations of [the fan's example](learn:net-worth-fan) as points of A and B, in millions:
(1.0, 0.9), (1.2, 1.3), (1.4, 1.4), (1.6, 1.5) and (2.0, 2.4). Two sit below the diagonal, one on it and two above:
$P(A > B) = (2 + 0.5)/5 =$ **50.00 %**, the fan's odds on its last month.

A mix holds one part of an asset growing 7 % a year and three parts of one growing 3 %, from 7 March 2001 to 20 August
2011. Its weights' average rate is 4.00 %, but restored every month it grows **3.99 %** a year: each month's growth is
the weighted average of the two growths, and compounding that average gives a little less than the average of the
rates.

## How to read it

- **Distance from the diagonal is the margin.** A point far below it is a world A won by a lot; a cloud close to the
  diagonal is a close call whatever the odds say.
- **The colours say why.** If the dark points (strong markets) sit above the diagonal and the light ones below, the
  market's return decides the comparison; if the shades are mixed, it is something else (the start year in history,
  the rates, the rent).
- **Click a point** to see that realization's net worth along the plan in the chart above; **Back to the plan as
  typed** returns to the plan's own run. The cards stay those of the plan as typed.
- **With three or four options** the scatter shows the pair chosen in the comparison.

## Where it comes from

- A scatter of paired outcomes against the line of equality: the usual picture of a paired comparison.
- The market's return restored monthly is the return of a portfolio rebalanced to fixed weights, before costs.

## Limits

- **Overlapping windows are not independent points.** Neighbouring starts in history share most of their months, so
  their points sit close together: the cloud has fewer independent points than it shows
  ([overlapping windows](learn:overlapping-windows)).
- **The colour is a summary.** A start year or a ten-year rate says nothing about the order of the returns, which
  matters for deposits and for an apartment's sale day.
- **Quartiles are of the points shown.** The same shade means different rates in Simulate and in Run history.
- **Points can overlap.** Realizations with the same result draw on top of each other; the click picks the one on
  top.
