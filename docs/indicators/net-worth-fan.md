# The net worth fan

Simulate and Run history give each option many outcomes: one per simulated world, or one per start in history. The
fan draws them month by month: the middle of each option's outcomes and how far they spread, then the odds that one
option is ahead on each month.

## What it answers

*"Not only where do I end, but how do I get there? How wide is the range after three years, after ten? When does
the apartment pull ahead of the market, if it does, and how sure is that?"*

The fan reads every realization at the same month counted from its own first day, so a window that started in 2002
and one that started in 2015 are compared at the same age of the plan.

## Formula

### The bands

On month $k$ of a realization that starts on day $d_0$ and ends on day $d_T$, the value is read on
$\min(d_0 + k \text{ months},\ d_T)$; the last month is the end day itself. Over the $N$ realizations:

$$
Q_p(k) = \text{the percentile } p \text{ of } \big\{ \mathrm{NW}_k^{(w)} \big\}_{w=1}^{N}, \qquad
p \in \{10, 25, 50, 75, 90\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathrm{NW}_k^{(w)}$ | an option's net worth on month $k$ of realization $w$, in shekels of that realization's first day | ₪ |
| $N$ | the number of worlds or windows | tens to thousands |
| $Q_p(k)$ | the percentile $p$ of the $N$ values on month $k$, linear between the two nearest (numpy's default) | ₪ |
| $k$ | the month from each realization's first day; a long plan draws every $\lceil T/240 \rceil$-th month and the last | 0 to $T$ |
| $T$ | the plan's term in months | months |

Before the last month the net worth is the option's value if it were counted there, before any exit cost or tax
(the apartment's value less its loan, the account's value). The last month is the end value after every cost and
tax, in today's shekels: the same number as the histogram's.

### The odds by month

$$
P_k(A > B) = \frac{1}{N} \sum_{w=1}^{N} \mathbb{1}_k^{(w)}, \qquad
P_k(\text{best}_j) = \frac{1}{N} \sum_{w=1}^{N} \frac{[\, j \text{ ties for the top} \,]}{\text{number tied for the top}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathbb{1}_k^{(w)}$ | 1 when A scores more than B on month $k$ of realization $w$, ½ for a tie, 0 otherwise | 0, ½ or 1 |
| $P_k(A > B)$ | the share of realizations in which A is ahead on month $k$ | 0 % to 100 % |
| $P_k(\text{best}_j)$ | with three or four options: the share in which option $j$ scores highest, a tie of two giving each ½ | 0 % to 100 % |

The score follows the objective as if the plan ended on that month, before the exit: the end value is the net worth
there; the average is the area under the path up to the month over its years; the drawdown penalty is the net
worth times $\max(1 - \lambda D_k,\ 0)$, $D_k$ the deepest fall so far
([what counts as better](learn:what-counts-as-better)). A goal and a slope have no value on the way, so their odds
follow the net worth. On the last month every score is the objective itself, so $P_T(A > B)$ is the comparison's
P(A > B).

## Worked example

Five realizations of three options, their real end values in millions of shekels:

| Realization | A | B | C |
|---|---|---|---|
| 1 | 1.0 | 0.9 | 1.1 |
| 2 | 1.2 | 1.3 | 1.1 |
| 3 | 1.4 | 1.4 | 1.5 |
| 4 | 1.6 | 1.5 | 1.5 |
| 5 | 2.0 | 2.4 | 2.4 |

A's sorted values are 1.0 to 2.0. The 10th percentile sits 0.4 of the way from the first to the second
($0.1 \times 4 = 0.4$): **₪1,080,000**; the median is **₪1,400,000** and the 90th percentile **₪1,840,000**. B's
middle half runs from **₪1,300,000** to **₪1,500,000**.

A beats B in realizations 1 and 4 and ties in 3: $P(A > B) = (2 + 0.5)/5 =$ **50.00 %**. A tops realization 4
alone, B realization 2, C realizations 1 and 3, and B and C tie in realization 5, each taking half of it: P(best) is
**20.00 %** for A, **30.00 %** for B and **50.00 %** for C.

## How to read it

- **The solid line is the median**, the darker band the middle half (P25 to P75), the lighter one P10 to P90. The
  pair of the comparison gets the bands; a third or fourth option is its median, dashed.
- **Bands that overlap do not mean a tie.** Two options can spread over the same range yet one be ahead in almost
  every realization; the odds chart below says how often. Read the two together.
- **The odds can change sides.** An apartment's costs come first and its value later, so it often trails for years
  and catches up near the sale; the month where $P_k(A > B)$ crosses 50 % is where the lead changes hands in half
  the realizations.
- **Hover** a month to read every option's median and the pair's middle half there.

## Where it comes from

- Fan charts of a forecast's spread: the Bank of England's inflation report, from 1996.
- The percentiles are numpy's `percentile` (linear interpolation); the ties count as in
  [overlapping windows](learn:overlapping-windows).

## Limits

- **The windows overlap.** In history, neighbouring starts share most of their months: the bands look smoother and
  surer than the few independent terms behind them ([overlapping windows](learn:overlapping-windows)).
- **The worlds are a model.** Simulate's bands are as wide as its model of the market makes them
  ([simulated worlds](learn:simulated-worlds)).
- **A month before the end is not a sale.** Its value has no exit cost or tax; only the last month is what you would
  keep.
- **Each band is month by month.** The median line is not one realization's path: a realization can be at P90 one
  year and at P25 the next.
