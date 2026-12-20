# Deposit rules

The Market tab buys every deposit as typed unless a **Deposit rule** says otherwise. This page explains the two
rules it offers, value averaging and buy the dip, and the glide path that moves the mix's weights by the sale day.

## What it answers

*"I save the same amount every month. Would I end with more if each month's amount followed the market: more after
a fall, less after a rise? Or if I waited in cash for a fall? And what if the mix grew safer as the sale came
near?"*

A rule keeps the typed dates and decides only the amounts of the recurring deposits; one-off deposits are bought
as typed. Each rule is set beside plain deposits in a **Deposit rule** table on the same dates: value averaging's
money spread equally over its dates, and buy the dip's savings bought as typed. Withdraw's plan and a retirement's
first phase follow the same rule, each realization on its own path; Compare buys as typed.

## Formula

### Value averaging

$$
T_j = \sum_{i \le j} A_i\,(1 + r)^{(d_j - d_i)/365.25}\,\frac{I(d_j)}{I(d_i)}, \qquad
D_j = \operatorname{clip}\big(T_j - V_j,\ 0,\ k A_j\big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $T_j$ | the path on the day of deposit $j$: the typed deposits so far grown at exactly $r$ | ₪ |
| $A_i$ | the typed amount of deposit $i$ (one-off and recurring) | ₪ |
| $d_i$ | the day of deposit $i$ | days |
| $r$ | the path's yearly return | 5 % by default |
| $I$ | the CPI when the return is real (above the CPI, the default), else 1 | index |
| $V_j$ | the account on the last close before the purchase, after its fees and the sales already made | ₪ |
| $D_j$ | what recurring deposit $j$ buys | ₪ |
| $k$ | at most this many times the typed amount; 0 is no ceiling | 3 by default |

With **Sell above the path**, an account above its path sells the share of itself above it at the month end the
deposit would have joined, taxed in its year (first in, first out), so it needs the tax by year:

$$
q_j = \frac{V_j - T_j}{V_j} \quad \text{when } V_j > T_j
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $q_j$ | the share of every lot sold on deposit $j$'s month end | 0 to 1 |

### Buy the dip

$$
M_j = M_{j-1} \sum_a w_a(d_j)\,\frac{R_a(d_j)}{R_a(d_{j-1})}, \qquad P_j = \max_{i \le j} M_i, \qquad
\text{buy when } 1 - \frac{M_j}{P_j} \ge X
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $M_j$ | the mix's total-return index in shekels on saving day $j$ | starts at 1 |
| $w_a(d)$ | asset $a$'s weight on day $d$ (the glide path's when it is on) | 0 to 1 |
| $R_a(d)$ | asset $a$'s adjusted close times the shekel rate on the last bar before day $d$ | ₪ |
| $P_j$ | the index's peak over all its history: monthly before the first saving day, from the day every asset has a shekel price | ≥ 1 |
| $X$ | the fall from the peak that buys | 10 % by default |

Each saving goes to cash. On a day that buys, the share $s$ of the cash (that day's saving included, less the tax
due on the year's interest so far) buys the mix. Between two saving days the cash earns:

$$
C' = C\,\big(1 + \max(b - \delta, 0)\big)^{\Delta/365.25}, \qquad \text{tax} = \tau_c \times \text{the year's interest}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C$, $C'$ | the cash before and after the days between two savings | ₪ |
| $s$ | the share of the cash a fall buys with | 100 % by default |
| $b$ | the Bank of Israel's rate on the first of the two days (a scenario's rate when one is on) | % a year |
| $\delta$ | the spread below it | 0.5 % a year by default |
| $\Delta$ | the days between the two savings | days |
| $\tau_c$ | the tax on the nominal interest, paid on the next year's first saving day | 15 % by default |

The cash left on the sale day, after its tax, counts in the value. Withdraw's plan and a retirement's first phase put
it in on the last saving day. $X = 0$ with $s = 1$ buys every saving on its day: the typed schedule.

### A glide path

$$
w(t) = w_0 + (w_1 - w_0)\,f(t), \qquad
f(t) = \operatorname{clip}\Big(\frac{t - t_0}{t_1 - t_0},\ 0,\ 1\Big)
\quad \text{or, in yearly steps,} \quad f(t) = \frac{\lfloor y(t) \rfloor}{\lfloor y(t_1) \rfloor}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $w_0$ | the mix's weights (the Assets card) | sum to 1 |
| $w_1$ | the weights on the sale day (each ticker's **weight on the sale day**, scaled to sum to 1) | sum to 1 |
| $t_0$, $t_1$ | the first deposit's day and the sale day | days |
| $y(t)$ | the years since $t_0$, capped at the last; $f(t_1) = 1$, so a plan under a year reaches $w_1$ on the sale day | years |

Each deposit buys its day's weights; a yearly rebalance returns to the weights of its year's last day. Withdrawals
keep the mix's weights: the path ends on their first day.

## Worked example

**Value averaging.** A price of 10 doubles to 20 on 15 February 2022; four savings of 1,000 fall on the 3rd of
January to April, the path grows at $r = 0$ and there is no ceiling.

| Day | Path $T_j$ | Account $V_j$ | Bought $D_j$ | Units held |
|---|---|---|---|---|
| 3 January | 1,000 | 0 | 1,000 | 100 |
| 3 February | 2,000 | 1,000 | 1,000 | 200 |
| 3 March | 3,000 | 4,000 | 0 | 200 |
| 3 April | 4,000 | 4,000 | 0 | 200 |

The rule put in **2,000** and ends with **4,000**. The same 2,000 in four equal deposits of 500 buys 50, 50, 25 and
25 units: **3,000**. With **Sell above the path**, March's account is above its path by 1,000: a quarter of it, 50
units, is sold for **1,000** at the month's end, and April buys 1,000 to get back to 4,000. Then 3,000 went in,
1,000 came out, and the account ends at 4,000.

**Buy the dip.** The price is 10, falls to 8.5 on 15 March 2021 and is back at 10 on 15 April. Six savings of 1,000
fall on the 1st of February to July, and the cash earns nothing. On 1 April the last close is 8.5, **15 %** below
the peak: the 3,000 of cash buys. May, June and July find no fall, so **3,000** is still cash on the sale day.
With interest, 1,000 kept 33 days at 4 % less 0.5 % earns $1{,}000 \times (1.035^{33/365.25} - 1) = 3.11$, and 15 %
of it, 0.47, is tax.

**A glide path.** From all in one ticker to all in another between 1 January 2020 and 1 January 2024, a deposit on
1 January 2022 buys **50.03 %** of the second ($731/1461$ of the way). In yearly steps it buys 25 % on 2 January 2021
and 75 % on 1 June 2023.

## How to read it

- **Value averaging buys more after a fall and less after a rise**, so the same money buys more units. The table's
  plain side has the same money on the same dates: the difference is the timing alone. Its cost is money you must
  be able to put in after a fall, up to $k$ times the typed amount, while the plain deposits stay the same.
- **Buy the dip waits.** It wins when a fall comes soon after the savings and loses the market's rise while the cash
  waits; in long rising stretches the cash earns less than the market. The totals and the table count the cash left
  at the end; value averaging's sales count in the net gain.
- **The days that bought** say how often a fall of $X$ came. With few of them, the plan is mostly cash.
- **A glide path lowers the risk near the sale.** It changes what each deposit buys and where the yearly rebalance
  returns; with the tax paid once it only steers the new deposits.

## Where it comes from

- Michael E. Edleson, *Value Averaging: The Safe and Easy Strategy for Higher Investment Returns* (1991; Wiley,
  2006): the path, buying the gap and selling above it.
- Nick Maggiulli, *Even God Couldn't Beat Dollar-Cost Averaging*, Of Dollars And Data (2019): waiting in cash for
  the bottom against buying every month, on the S&P 500's history.
- Target-date funds' glide paths: the share of stocks falls as the date comes near. Here the path is a straight line
  or yearly steps between two mixes you choose.
- The cash's rate is the Bank of Israel's interest rate (its published series in ChartLab's macro data), held
  beyond its last value.

## Limits

- **Past prices, one path.** A rule that won on one history may lose on another; Compare's and Withdraw's many
  starts and worlds say how often.
- **The money for value averaging is assumed to be there.** The rule never runs out of cash: a deposit of $k$ times
  the typed amount is paid however large. Unused money is not counted anywhere.
- **Buy the dip's cash is a deposit at one rate**, not a money-market fund: no fees, no taxes but the one on its
  interest, and no risk.
- **The fall reads the mix, not each asset**, on the last close before each saving day, never inside a day.
- **Selling above the path needs the tax by year**: once at the end, the sale would have no year to be taxed in.
