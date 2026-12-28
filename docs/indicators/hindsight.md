# Hindsight: the most it could have made

The Planner's **Hindsight** tab takes a list of stocks and your deposits, and finds what to buy and sell, and when, so
that the most would have been left at the end, after costs and tax. This page is about how it finds it, why the answer
can be trusted, and what the number is good for.

## What it answers

*"I had these deposits and I was willing to hold these stocks. What was the most I could have made, had I known?"*

- **The best route:** which stock each deposit buys, when it is switched, and what is left after every commission,
  fee and tax.
- **What the limits cost:** the same under your own rules, such as at most three switches or no more than 25 % in one
  stock.
- **Whether anyone could have known:** what rules that do not see the future, and routes picked at random, leave on
  the same dates.

It is a **ceiling for the past**. Nothing in it says what the next years will bring.

## Formula

### One trade

A **leg** is one stock $a$ bought on date $i$ and sold on date $j$. For each shekel put into it, the sale gives
$S$, and after the tax $M_a$ is in hand:

$$
\begin{aligned}
S &= \frac{1 - \sigma}{1 + \beta} \cdot \frac{p_j\, x_j\, G_j\, K_j}{p_i\, x_i\, G_i\, K_i} \\[4pt]
M_a(i, j) &= S - \tau \cdot \max(S + F - C,\ 0)
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $a$ | a stock, or cash | one of the list |
| $i$, $j$ | the date it is bought and the date it is sold | $i < j$ |
| $p$ | the close | the stock's currency |
| $x$ | shekels for one unit of that currency | about 3 to 4 for a dollar, 1 for a shekel |
| $G$ | the units grown by the net dividends that are reinvested | 1 and up |
| $K$ | the units left after the management fee of every month end | 1 and down |
| $\beta$, $\sigma$ | the commission of a purchase and of a sale | 0.08 %, 0.06 % |
| $S$ | what the sale gives | ₪ for each ₪ put in |
| $F$ | what the management fee sold on the way, which is part of the gain too | ₪ for each ₪ put in |
| $C$ | the cost: 1 and the dividends reinvested, linked to the CPI or not by the tax base | ₪ for each ₪ put in |
| $\tau$ | the tax on a capital gain | 25 % |
| $M_a(i, j)$ | what is in hand after the sale and its tax | ₪ for each ₪ put in |

Cash is a leg too: $M_0(i, j)$ grows at the rate entered, 0 % by default.

### The best route

A purchase starts a new cost, so all of its tax is inside its own leg. Every cost is a share of the sum, so ten
shekels do ten times what one does, and no shekel depends on another. It is therefore enough to know the most that
**one** shekel in hand on date $i$ can still become. That is worked out from the end backwards:

$$
f_n = 1, \qquad f_i = \max_{a,\ j > i} M_a(i, j) \cdot f_j, \qquad \text{final} = \sum_d D_d\, f_d
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $n$ | the plan's last date | a date |
| $f_i$ | the most one shekel in hand on date $i$ can be worth at the end | ₪, 1 or more |
| $D_d$ | the deposit of date $d$ | ₪ |
| $\text{final}$ | what is left at the end, everything sold and taxed | ₪ |

This is dynamic programming (Bellman's principle: the rest of a best route is itself a best route). Trying every route
one by one is hopeless: with $A$ stocks and cash on $T$ dates there are $(A + 1)^T$ of them, while the recursion looks
at each pair of dates once for each stock:

$$
\text{legs} = A \cdot \frac{T\,(T + 1)}{2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $A$ | the stocks on the list | 1 to 600 |
| $T$ | the dates on which one may switch | up to a few hundred |
| $\text{legs}$ | the trades that are priced | a count |

For 10 stocks and 40 dates that is $11^{40}$ routes, a number of 42 digits, against 8,200 legs.

A stock in dollars has a second value beside $f$: a dollar just received for a sale can buy another dollar stock at
once, without the conversion fee, or be turned into shekels.

### Losses, and when the answer is exact

The search taxes each sale by itself. The law also sets a loss against gains and dividends, and that ties sales to
each other. So the same recursion is run a second time with every leg worth the most its loss could ever give back:

$$
\text{bound:}\quad M_a(i, j) \;\to\; M_a(i, j) + \rho \cdot \frac{\max(\tau, \tau_d)}{(1 - \kappa)^2} \cdot L_a(i, j)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $L_a(i, j)$ | the leg's taxable loss | ₪ for each ₪ put in, 0 for a gain |
| $\tau_d$ | the tax on a dividend | 25 % |
| $\kappa$ | the fee for moving money between shekels and dollars | 0 % by default |
| $\rho$ | the most a later shekel is worth against one now, which could have waited in cash | 1 when cash earns nothing |

No plan can pass that sum, whatever it does with its losses. When the two sums are equal the answer is **exact**, and
the tab says so. That is the usual case: a stock that ends below what was paid is worse than cash even with its whole
loss given back, so a best route seldom holds one.

### Under your limits

A limit ties the shekels to each other in its own way, and each has the strongest method that still holds:

| Limit | How it is searched | How sure |
|---|---|---|
| Each purchase within a range, always invested, a standing order | the same recursion with every shekel split alike | exact but for losses |
| At most so many switches | on the whole account: the most in hand after each number of switches | exact but for losses |
| At most so many stocks | the recursion on every group of stocks, or on a group improved by swaps when there are too many | exact, or between two sums |
| Trading at least so many months apart | the best days are searched by moving them | exact when nothing is sold on the way, else between two sums |
| A range kept on every switch day | a price on each share, lowered until the bound stops falling | between two sums |
| The best fixed weights | whole percents, improved by moving a part from one stock to another | the best found, with no bound |

Whatever the search says, a second program that shares no code with it then runs the account **day by day** with
units, lots and the year's tax, as a broker's statement would. Every number on the screen is from that run.

### Would anyone have known?

A rule that sees only the past picks, on each decision, the stock that rose the most in the months before it, and
another the one that rose the least. Their results are placed among routes that pick a stock at random on every
decision:

$$
\text{above} = \frac{\#\{\, r : V_r < V \,\}}{R}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $R$ | the random routes: all there are when they are few | a count |
| $V_r$, $V$ | what random route $r$ leaves, and what the rule leaves | ₪ |
| $\text{above}$ | the share of the random routes the rule beat | 0 to 100 %; about half says it added nothing |

And whether a winner goes on winning: the history is cut into periods, and the number of times that the winner of
one was first again in the next is compared with chance. With the same number of stocks in every pair of periods:

$$
P(W \ge w) = \sum_{k=w}^{m} \binom{m}{k} \Big(\frac{1}{A}\Big)^{k} \Big(1 - \frac{1}{A}\Big)^{m-k}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $m$ | the pairs of neighbouring periods | a count, often under 20 |
| $W$, $w$ | how often the winner is first again: by chance, and as it happened | 0 to $m$ |
| $A$ | the stocks that are compared | 2 and up |

## Worked example

Two stocks in shekels, no costs, cash that earns nothing and a 25 % tax on the gain. ₪10,000 is put in on 2 January
2023 and ₪10,000 on 2 January 2024; one may switch on the second date, and everything is sold on 2 January 2025.

| Stock | 2 Jan 2023 | 2 Jan 2024 | 2 Jan 2025 |
|---|---|---|---|
| A | 100 | 120 | 138 |
| B | 100 | 90 | 104 |

**The legs**, for each shekel:

| Leg | A | B |
|---|---|---|
| 2023 to 2024 | $1.2 - 0.25 \times 0.2 = 1.15$ | $0.9$ |
| 2024 to 2025 | $1.15 - 0.25 \times 0.15 = 1.1125$ | $1.1556 - 0.25 \times 0.1556 = 1.1167$ |
| 2023 to 2025 | $1.38 - 0.25 \times 0.38 = 1.285$ | $1.04 - 0.25 \times 0.04 = 1.03$ |

**Backwards.** On the second date B is the better one:

$$
f_{2024} = \max(1,\ 1.1125,\ 1.1167) = 1.1167
$$

On the first date A can be kept to the end, or sold for B on the way:

$$
f_{2023} = \max(\underbrace{1.285}_{\text{keep A}},\ \underbrace{1.15 \times 1.1167 = 1.2842}_{\text{A, then B}}) = 1.285
$$

So the first deposit stays in A although B does better in the second year: selling A pays its tax a year early, and
that costs more than B adds. The second deposit has no gain to be taxed, and buys B:

$$
\text{final} = 10{,}000 \times 1.285 + 10{,}000 \times 1.1167 = 24{,}016.67
$$

A profit of **₪4,016.67**, or **12.82 %** a year. Splitting each deposit evenly between the two and holding leaves
₪22,720.83, and the better of the two stocks alone ₪23,975.00.

**What the tax decides.** With no tax the first deposit does switch, as $1.2 \times 1.1556 = 1.3867$ is more than
$1.38$, and ₪25,422.22 is left. When the tax is on the real gain and the CPI goes from 100 to 103 to 105, selling A
early costs less, and the switch wins again, with ₪24,196.82.

**Would anyone have known?** With all the money in one place at a time there are $3 \times 3 = 9$ routes (A, B or cash on each
date). Both stocks stood still in 2022, so the rule of last year's winner waits in cash on the first date and buys A
on the second: **₪22,250.00**. It beat 5 of the 9 routes (**55.56 %**), about what chance does. The rule of last year's loser
buys B instead and leaves ₪22,333.33.

**A winner that goes on winning?** If, among 5 stocks, the winner was first again in 4 of 10 pairs of periods where chance gives
2, that still happens by luck alone in **12.09 %** of such histories.

## How to read it

- **"Exact"** beside the final sum means that no other plan on these dates could have left more. **Between two sums**
  means that the plan shown is real, and the most is not above the second sum.
- **The ladder** says what the knowledge was worth: the step from an equal split to the one best stock, then to the
  best stock for each deposit, then to switching. A long last step needs the most luck.
- **More dates always leave more.** Deciding every month beats deciding every year here by construction, and says
  nothing about how often to trade.
- **The map** shows the same plan over other years, by its yearly return and by how many times an equal split it left. A
  high return that is hardly above the equal split came from the period, not from the choices.
- **Where a rule that knows nothing stands** is the only part that speaks of something one could have done. A rule
  near the middle of the random routes added nothing to luck.

## Where it comes from

The recursion is R. Bellman's dynamic programming (1957). The bound under a range that is kept is Lagrangian
relaxation, from the duality of linear programmes. That last year's winners tend to go on winning for some months was
measured by N. Jegadeesh and S. Titman ("Returns to Buying Winners and Selling Losers", *Journal of Finance*, 1993),
on hundreds of stocks held together; the test here is on your own short list, where chance is much larger.

The tax is the Planner's: [the cost of what is sold](learn:cost-basis) and [tax by year](learn:tax-years). A high income's
surtax is worked out as in [Income tax](learn:income-tax), and what a study fund saves as in
[Savings vehicles](learn:savings-vehicles).

## Limits

- **The list is chosen today.** Stocks you know did well were picked with the same hindsight, and an index is taken as
  it is now, as if its members had always been in it. Both make every number here too high, the rules' too.
- **Every order is filled at the day's close,** whatever its size, and sums of any size do not move the price.
- **A flat monthly fee, the least commission, whole shares and the surtax** tie all the shekels together. The search
  leaves them out, and the day-by-day account counts them: the plan is then real, and a little more might have been
  possible.
- **Losses from outside the plan** are not known, and lots are sold first in, first out.
- The numbers are a model of the past, not advice.
