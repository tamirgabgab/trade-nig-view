# Seasonality: months, weekdays and the turn of the month

Do this symbol's days go up more often in some months, on some weekdays, or around the turn of the month? The
**Seasonality** section of the Statistics tab answers it from the symbol's whole daily history, whatever the chart's
interval. Each cell is tested against the rest of its cut, and the p-values are adjusted together, because twenty
cells tested at 5 % find one "effect" by chance on average.

It is a research tool, not investment advice: a pattern of the past is not a promise for the future.

## What it measures
The unit is the **daily return**, dated by the bar's day on its exchange:

$$r_t = \ln(C_t / C_{t-1}) \quad\text{(log)} \qquad r_t = C_t / C_{t-1} - 1 \quad\text{(simple)}$$

It follows the Statistics range's Returns choice (log without a range), the chart's ADJ (dividends and splits) and
the replay cursor. Heikin Ashi and the other bar types do not matter: the real daily bars are used.

Three cuts of the same days:
- **Month of the year:** the months present.
- **Day of the week:** the weekdays present. A Monday's return spans the previous trading day's close to Monday's
  close (Friday's, or Thursday's on the Tel Aviv exchange, which traded Sunday to Thursday until 2026-01-05, so
  its older days include Sundays). A crypto has all seven days.
- **Turn of the month:** the last trading day of a month and the first 3 of the next (Settings › Quant ›
  Seasonality, 1 to 5), counted in the symbol's own
  trading days, against the rest of the month.

The first and the last calendar month of the history are left out: the first may start mid-month and the last is
still running.

## The numbers in each row
- **Mean:** the mean daily return in the cell.
- **Up:** the share of its days that closed higher.
- **N:** its trading days. Read it first: a cell of 40 days says little.
- **95% interval:** $\bar r \pm 1.96\, s / \sqrt n$, from 30 days (shown as — below that; Settings › Quant › Seasonality, 10 to 200).
- **p (Holm):** the comparison with the rest of the cut, adjusted over every cell of the three cuts.

## The test
Each cell is compared with **the other days of its cut**, not with zero: a stock that drifts up has positive means in
every month, and that drift is not seasonality. Welch's statistic, with the normal law:

$$z = \frac{\bar r_c - \bar r_{\bar c}}{\sqrt{s_c^2/n_c + s_{\bar c}^2/n_{\bar c}}}, \qquad p = \operatorname{erfc}(|z|/\sqrt 2)$$

From 30 days on both sides; the turn of the month is one comparison, shown on its row. The normal law stands in
for Student's t: from 30 days its 97.5 % point is 2.045 against 1.960, so the interval is slightly too narrow on the
smallest cells.

**Holm** (1979) over all $m$ comparisons: with the p-values sorted $p_{(1)} \le \dots \le p_{(m)}$,

$$\tilde p_{(i)} = \max_{j \le i} \min\bigl(1,\ (m - j + 1)\, p_{(j)}\bigr)$$

A cell with $\tilde p < 0.05$ (Settings › Quant › Seasonality's own level, 0.001 to 0.2) is marked: across all the cells, the chance of even one false mark is at most 5 %.
Holm is stricter than the false-discovery rate of [tests on a family](learn:multiple-testing), on purpose: here one
false pattern is the mistake to avoid.

## What it does not tell
- The days are taken as independent. Daily returns nearly are, but a volatile year weighs more than a calm one.
- A significant cell of the past may be gone: once a calendar pattern is known, trading tends to remove it.
- After costs, a mean of a few hundredths of a percent a day is rarely a trade.
- The cells overlap across cuts (a January Monday is in both), so the three cuts are not independent evidence.
