# Sizing a trade and the pre-trade check

The Trade plan's **Size & check** tab answers the two questions after "is this setup worth taking?": *how much*,
and *may I enter now?* It sizes the drawing under every limit you set and checks it against today's entries. It is
a paper tool: ChartLab sends no order anywhere, and a size is a plan, not a guarantee: a stop can fill past its
price on a gap.

## The size: the smallest any limit allows
With the entry $E$, the stop $S$, the risk a share $r = |E - S|$ and the account $A$:

| Limit | Units it allows |
|---|---|
| Max loss a trade ($L_{max}$: % of $A$ or $, the stricter) | $\lfloor L_{max} / r \rfloor$ |
| Position cap (% or $) | $\lfloor C / E \rfloor$ |
| Largest order ($) | $\lfloor O / E \rfloor$ |
| Cash less the buffer | $\lfloor \text{cash}\,(1 - b) / E \rfloor$ |
| Kelly at the lower bound | $\lfloor K A / r \rfloor$ |
| Evidence ladder | $\lfloor c_{level} L_{max} / r \rfloor$ |
| Correlated with open risk | $\lfloor (L_{max} - \sum_j \rho^+_j L_j) / r \rfloor$ |

The size is the smallest; the tab marks the one that binds. Whole shares; a coin in fractions.

## Kelly from the lower bound
With the History tab's last Run of the drawing, the share of the account to risk is

$$
f = \varphi \cdot \max\!\left(0,\; \underline{p} - \frac{1 - \underline{p}}{b}\right), \qquad b = \frac{\bar W}{|\bar L|}, \qquad K = \frac{f}{|\bar L|}
$$

| Symbol | Meaning |
|---|---|
| $\underline p$ | the low end of the hit rate's interval (Wilson, widened by the configurations tried) |
| $\bar W,\ \bar L$ | the mean net R of the target exits and of the stop exits |
| $\varphi$ | the share of Kelly (½) |

The low end, not the estimate: a hit rate measured on a few firings is uncertain, and full Kelly on an overstated
edge loses money ([position sizing](learn:position-sizing)). Firings that hit neither side are left out and shown
beside it. No edge at the low end gives 0 and blocks.

## The evidence ladder
| Level | Firings hitting a side | Interval width | Recent hit inside the interval | Risk cap |
|---|---|---|---|---|
| Thin | fewer | wider | no | 25 % of $L_{max}$ |
| Moderate | ≥ 30 | ≤ 0.30 | yes (≥ 10 recent) | 50 % |
| Strong | ≥ 100 | ≤ 0.15 | yes | 100 % |

PBO joins when it is measured for a setup; until then it is skipped. No History Run: thin.

## Correlated positions are one bet
Two longs on stocks that move together lose together. The new trade's loss at its stop plus each open position's
loss times its positive correlation (60 daily returns) must stay within $L_{max}$. A hedge (a negative
correlation) adds nothing. The day's limit is the plain sum of the losses at the stops.

## The fresh price
For an entry now at the market the size uses the newest price: IEX's live minute, else the newest cached bar, if
younger than 15 minutes, and the worse of it and the plan's entry (higher for a long). If the price already ran
toward the target, reward to risk falls and the move may have happened. A resting order keeps its price. Every
price shows its age.

## The pre-trade check
PASS or BLOCK, each reason with how to fix it: the stop on the wrong side, a loss over the max, reward to risk under
the minimum (1.5), today's risk at the stops over its limit (3 %), more trades than a day allows (5), outside the
entry window (09:45 to 15:30 New York; an early close moves the end as much; coins have none; futures and forex are
not checked), a second entry on the same symbol and side today, a stale or missing price, no edge at Kelly's lower
bound, the ladder's cap, the correlated bet. Selling what a paper account holds is an exit: never blocked, only warned (today's list records entries, not
closes, so its other side is not one).

**Today's entries** are what you add by hand once you took a ticket (on paper); a paper account you choose adds its
positions. **Check a list** splits a budget by weight (the buffer off the top, each slice at most the position cap,
a slice under the minimum dropped and shared out) and sizes and checks the rows in order, each passed one taken as filled (its risk and cash count for the next).

## The pattern day trader rule
FINRA's Regulatory Notice 26-10 (published 2026-04-20, effective 2026-06-04, phased in to 2027-10-20) replaces the
pattern day trader rule's 4 day trades in 5 days and its $25,000 minimum with an intraday margin standard. The
check has no PDT rule; your broker's own margin rules still apply.

## Pitfalls
- The size reads history: an edge that held may not hold. Thin evidence risks little on purpose.
- A day of entries you did not add is a day the check cannot count.
- Not investment advice.
