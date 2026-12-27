# How much can be taken

One withdrawal plan on one history says what happened once. Run it on every start history allows, or on many
simulated worlds, and it says how often the plan lasts, what is usually left, and how much could be taken a month
and still last in most of them. This page is what the Withdraw tab's *Run history* and *Simulate* report.

## What it answers

*"How much can I take a month from my capital and still be fairly sure it lasts thirty years?"*

The **sustainable amount**: the largest fixed amount that lasts in a share of the realizations you choose, 95 % by
default. Beside it, the share of the realizations still paying in each year, a histogram of what is left at the
end, and for a percent rule the spread of the income year by year.

## Formula

### Still paying

A realization $w$ (a window of history or a simulated world) lasts when its last month is paid in full; its money
ends in month $k_{\text{end},w}$ otherwise ([withdrawals](learn:withdrawals)). The share still paying at month $k$:

$$
\text{paying}(k) = \frac{1}{N} \cdot \#\big\{\, w : k_{\text{end},w} \text{ is none, or later than } k \,\big\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $w$, $N$ | a realization, and how many there are | 1 to 5,000 |
| $k_{\text{end},w}$ | the month realization $w$'s money ends; none when its last month is paid in full | month |
| $\text{paying}(k)$ | the share of the realizations still paying in full at month $k$; $\text{paying}(T)$ is the share that lasts | 0 to 1 |

The page reads it at the start, at every year's end and on the last month, at the cost share entered and at both
tax bounds.

### The sustainable amount

Lasting can only get harder as the amount rises, so the largest amount that still lasts in a share $\alpha$ of the
realizations is found by halving an interval until it is half a shekel wide:

$$
R^* = \max\big\{\, R : \text{paying}_R(T) \ge \alpha \,\big\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $R$ | a fixed amount a month, net, in shekels of the first day | ₪ |
| $\text{paying}_R(T)$ | the share that lasts when the plan takes $R$ | 0 to 1 |
| $\alpha$ | the share of the realizations the amount must last in | 50 to 100 %, 95 % by default |
| $R^*$ | the sustainable amount, at the cost share entered | ₪ a month |

### Rules that move with the market

Three rules change the amount with the account (TY2). **Guardrails** (J. Guyton and W. Klinger, 2006) start at a
rate $r_0$ of the first day's value and rise with the CPI. Once a year, in months $13, 25, \dots$, the year's rate is
the amount over the account, and the amount moves when it leaves the rails:

$$
\begin{aligned}
A_1 &= r_0 V_0 / 12, \qquad \text{due}_k = A\, x_k \\[4pt]
r_k &= 12\, A\, x_k / V_k \\[4pt]
A &\leftarrow A\,(1 - c) \quad \text{when } r_k > r_0 (1 + \rho) \text{ and more than } P \text{ years are left} \\[4pt]
A &\leftarrow A\,(1 + c) \quad \text{when } r_k < r_0 (1 - \rho)
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_0$ | the initial rate, a year | 5 % by default |
| $V_0$, $V_k$ | the account on the first day, and in the decision month before its sale | ₪ |
| $A$ | the amount a month in shekels of the first day | ₪ a month |
| $x_k$ | the CPI since the first day (1 when the amount does not rise with it) | index, about 1 |
| $\rho$ | the rails' width either side of $r_0$ | 20 % by default |
| $c$ | the cut or the raise | 10 % by default |
| $P$ | the last years with no cut | 15 by default |

The skip rule: after a year in which the account lost, an amount above $r_0$ gives back that year's rise with the
CPI ($A \leftarrow A\, x_{k-12}/x_k$) before the rails are read. With rails that never bind and no skip rule it is a
fixed amount of $r_0 V_0 / 12$.

**Variable percentage withdrawal** (VPW, the Bogleheads' rule) shares the account out once a year over the $N$
months left as an annuity at an assumed real return $g$ that leaves a bequest $B$ at the end, and holds the amount
for the year:

$$
m = (1 + g)^{1/12} - 1, \qquad \ddot a_N = \sum_{j=0}^{N-1} (1 + m)^{-j}, \qquad
A = \max\!\Big(\frac{V_k / x_k - B\,(1 + m)^{-(N-1)}}{\ddot a_N},\ 0\Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $g$ | the assumed real return, a year | 3 % by default |
| $N$ | the plan's months left, this one included | months |
| $\ddot a_N$ | an annuity due of $N$ months at $m$ ($N$ when $m = 0$) | months |
| $B$ | the bequest, in shekels of the first day | ₪, 0 by default |

A market that returns exactly $g$ a year real, with no costs, pays the same real amount every month and ends at $B$.
The rule sells a share of the account, so it never empties it early.

**A percent with a floor and a ceiling** sells the percent $p$ a year, a twelfth a month, but its real amount moves
from the month before by at most a twelfth of a year's rise $u$ or fall $d$:

$$
a_k = \operatorname{clip}\!\Big(\frac{p}{12}\, \frac{V_k}{x_k},\ a_{k-1}(1 - d)^{1/12},\ a_{k-1}(1 + u)^{1/12}\Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $p$ | the percent sold a year | 4 % by default |
| $a_k$ | the real amount sold in month $k$ (never more than the account) | ₪ a month |
| $u$, $d$ | the most the real amount rises, and falls, a year | 5 % each by default |

With $d = 100\,\%$ and no ceiling it is the plain percent. Vanguard's "dynamic spending" (C. Jaconetti and others,
2020) uses a ceiling of 5 % and a floor of 2.5 % a year; the Planner's defaults are the same 5 % both ways, and both
are fields.

### The horizon and the capital needed

The **horizon** is the longest term the share $\alpha$ pays through. Each realization lasts $L_w$ months (all $T$
when it lasts, else one less than its end); sorted from the longest, the horizon is the one at $\lceil \alpha N \rceil$:

$$
H = L_{(\lceil \alpha N \rceil)}, \qquad L_w = \begin{cases} T & \text{it lasts} \\ k_{\text{end},w} - 1 & \text{else} \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $L_w$ | the months realization $w$ pays in full from the start | 0 to $T$ |
| $H$ | the horizon | months |

The **capital needed** is the smallest starting capital that lasts in the share $\alpha$, found from the capital
entered by doubling (or halving while it still lasts) and then halving an interval to a ten-thousandth of it. A rule
of a share sells the same fraction of any capital, and guardrails and a target of the first day's value scale with
it too, so the search needs an amount in shekels: a fixed amount, a typed target, or a dated need. Otherwise the
results say it was not looked for.

### The return needed

The lowest constant yearly return with which the plan lasts, with its own rule, fees, tax and cost. For a flat amount
with no fees and no tax it is the rate of an annuity:

$$
H_0 = \sum_{k=1}^{T} \frac{\text{net}_k}{(1 + r_{\text{needed}})^{k/12}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_{\text{needed}}$ | the return needed: every asset grows at it, with no dividends, before the fees and the tax | a year, in shekels |
| $\text{net}_k$ | what month $k$ asks for | ₪ |

With fees and tax there is no closed form: the plan is run at returns from −50 % to 100 % a year, and each change
between lasting and not lasting is narrowed to a thousandth of a percent. A rule of a share has no return needed: it pays less
instead of running out, unless a dated need is owed too.

### The order of the months

The same months of the market in reverse order, the CPI as it was. With no fees and no tax on the way, a percent
rule ends where it would have ended anyway, because its balance is a product of the months:

$$
H_T = H_0 \cdot \prod_{k=1}^{T} \text{growth}_k \cdot \Big(1 - \frac{\omega}{12}\Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $H_0$, $H_T$ | the account at the start and at the end | ₪ |
| $\text{growth}_k$ | what one shekel in the market on date $k - 1$ is worth on date $k$ | about 0.9 to 1.1 |
| $\omega$ | the percent rule's yearly share sold | 2 to 8 % a year |

A fixed amount sells more units after a fall than after a rise, so for it the order matters: bad years first cost
more than the same years last. That is the **sequence risk**, and the tab's table *The order of the months* shows it
for the plan on screen.

### The income by year

For a percent rule, each realization's mean monthly income of each year, in shekels of the first day, and over the
realizations its percentiles:

$$
\text{fan}_t = \big(Q_5,\ Q_{25},\ Q_{50},\ Q_{75},\ Q_{95}\big) \ \text{of year } t\text{'s mean monthly income}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t$ | a year of the plan | 1 to 100 |
| $Q_p$ | the percentile $p$ over the realizations | ₪ a month |
| $\text{fan}_t$ | the five percentiles of year $t$, drawn as two bands around the median | ₪ a month |

### How much evidence there is

Windows of history overlap, and worlds are cut from the same history, so neither holds as many independent terms
as it has realizations ([overlapping windows](learn:overlapping-windows), [simulated worlds](learn:simulated-worlds)):

$$
\begin{aligned}
\text{windows:} &\quad n_{\text{eff}} = \frac{S + T}{T} \\[4pt]
\text{a bootstrap:} &\quad n_{\text{eff}} = \frac{\text{history}}{T}
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $S$ | the span of the starts: from the first to the last | months |
| $\text{history}$ | the months of history a bootstrap's worlds are cut from | months |
| $T$ | the plan's term | months |
| $n_{\text{eff}}$ | about how many separate terms the windows, or the history, hold | 1 to 10 |

A modelled market has no history behind its worlds, and the page prints no such number for it.

## Worked example

Two worlds of ten years from **1,200,000**, all of it cost. In one the account never moves; in the other it halves
in the first month and never moves again. ₪10,000 a month lasts in the first and not in the second, which holds
only 600,000; ₪5,000 lasts in both. So:

| Target share $\alpha$ | Sustainable amount $R^*$ |
|---|---|
| 100 % (both) | **5,000** |
| 50 % (one of two) | **10,000** |

The **capital needed** for ₪5,000 a month in the same two worlds: the one that never moves needs
$120 \times 5{,}000 = 600{,}000$, and the one that halves needs twice that, since only half of it is left after the
first month.

| Target share $\alpha$ | Capital needed |
|---|---|
| 100 % (both) | **1,200,000** |
| 50 % (one of two) | **600,000** |

The order of the months, taxes aside: 100,000 in a market that rises 50 % and then falls 50 %, and the same two
months the other way round.

| Rule | As it happened | In reverse |
|---|---|---|
| 10,000 a month | **60,000** left | **50,000** left |
| 120 % a year (10 % a month) | **60,750** left | **60,750** left |

$$
100{,}000 \times 1.5 \times 0.9 \times 0.5 \times 0.9 = 60{,}750
$$

The rules that move, on **1,200,000** all of it cost, no tax and no costs, the CPI flat:

| Rule | What happens | Amount |
|---|---|---|
| Guardrails at 5 % | the first year | **5,000** a month |
| Guardrails, no protected years | the account halves after it: 60,000 / 570,000 = 10.5 % > 6 % | cut to **4,500** |
| VPW at 0 % real, bequest 400,000 | 1,000,000 over 24 months, flat | **25,000** a month, **400,000** left |
| 12 % a year, floor 5 % | 1,000,000 halves in month 2 | **9,957** instead of 4,950 |

The **return needed** for ₪5,000 a month from ₪1,000,000 over twenty years, not raised with the CPI: **1.89 %** a
year with no tax, and **3.84 %** when half of the capital is gain and the tax is 25 %.

Three starts of ten years, one ending in month 80: at 95 % the horizon is the third longest, **79** months.

## How to read it

- **Lasts in** is $\text{paying}(T)$ at the cost share entered; its note gives the two tax bounds.
- **Return needed** is not a forecast. A plan whose return needed is far below what you believe has room; one that
  needs more than the market ever gave over such a term does not. It assumes the same return every year, so a bad
  first decade needs more than it says.
- **The histogram** counts what is left at the end, as a percent of the start or in shekels. The ones that ran out
  are a bar of their own; with an apartment they still hold its worth and stay among the bars.
- **Still paying, by year** falls where realizations run out; the band is the two tax bounds.
- **Independent terms** says how much of that to believe: for example, 179 windows of ten years, whose starts span
  178 months, are about **2.5** separate terms, not 179; worlds cut from 298 months of history hold about the same.

## Where it comes from

The rules that move: J. Guyton and W. Klinger, "Decision Rules and Maximum Initial Withdrawal Rates", *Journal of
Financial Planning*, March 2006 (the capital preservation and prosperity rules, the inflation rule, and no cut in the
last 15 years); the Bogleheads wiki's "Variable percentage withdrawal" (an annuity of what is left, at an assumed
return); C. Jaconetti, F. Kinniry, M. DiJoseph and others, Vanguard, "A more dynamic approach to spending for
investors in retirement" (2020).

The question is the one W. Bengen asked of US history in 1994: an inflation-indexed withdrawal of about 4 % of the
starting capital lasted thirty years from every start he tried. P. Cooley, C. Hubbard and D. Walz (1998, the
"Trinity study") turned it into success rates; W. Pfau (2010) found the same rate much less safe outside the United
States. Those numbers are for US data and are not carried into the Planner: it runs the user's own mix, on the
user's own history or worlds. The bisection works because $\text{paying}_R(T)$ can only fall as $R$ rises: a larger
amount sells more of every month, and a realization that runs out at $R$ runs out at every larger amount.

## Limits

- History is short: for 20 or 30 years it is an illustration, not evidence, and the bootstrap inherits that.
- A modelled market is lognormal; real markets fall harder than such a model does.
- From a Market plan the studies use one capital at its overall cost share, not its lots.
- The sustainable amount is at the cost share entered; at a lower one it is lower.
- The rules that move decide once a year (a floor and a ceiling every month) on the account alone: they do not see
  an apartment or the needs.
- The numbers are a model, not advice.
