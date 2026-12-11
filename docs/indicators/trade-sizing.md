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

$f$ is the share of the account a loss at the stop may take; a stop exit loses $|\bar L|$ R on average, so the risk
a trade is $K = f / |\bar L|$ of the account, and the row allows $\lfloor K A / r \rfloor$ units.

**A computed example** (the numbers of [Setup history](learn:setup-history)'s example: $\bar W = 1.93R$,
$\bar L = -1.10R$, so $b = 1.75$ and the break-even is 36.3 %):

| Firings (targets) | Configurations tried | Wilson 95 % | ½ Kelly at the estimate | ½ Kelly at the low end | Risk a trade $K$ |
|---|---|---|---|---|---|
| 40 (16) | 1 | 26.3 %–55.4 % | 2.90 % | 0 | 0: blocks |
| 150 (66) | 1 | 36.3 %–52.0 % | 6.04 % | 0.00 % | 0.00 % |
| 1,000 (400) | 1 | 37.0 %–43.1 % | 2.90 % | 0.55 % | 0.50 % |
| 1,000 (400) | 10 | 35.8 %–44.4 % | 2.90 % | 0 | 0: blocks |

The same 40 % hit rate risks nothing on 40 firings and half a percent on a thousand; the estimate alone would have
risked almost 3 % on both. Tried among ten configurations, the thousand firings no longer clear the bar.

## The evidence ladder
| Level | Firings hitting a side | Interval width | Recent hit inside the interval | Risk cap |
|---|---|---|---|---|
| Thin | fewer | wider | no | 25 % of $L_{max}$ |
| Moderate | ≥ 30 | ≤ 0.30 | yes (≥ 10 recent) | 50 % |
| Strong | ≥ 100 | ≤ 0.15 | yes | 100 % |

PBO joins when it is measured for a setup; until then it is skipped. No History Run: thin.

The width is $\overline p - \underline p$ of the same widened Wilson interval; **agreement** is the recent window's
hit rate inside the all-history interval, with at least 10 recent firings hitting a side. A level needs every one
of its conditions; the counts, widths and caps are settings (Settings › Day trading › Sizing). The cap multiplies
the max loss a trade, so with $L_{max} = 1\%$ of the default $10,000 account and a 0.50 risk a share, thin allows
$\lfloor 0.25 \times 100 / 0.50 \rfloor = 50$ shares where strong allows 200. A bigger size follows only from
stronger evidence, by rules set before the trade.

## Correlated positions are one bet
Two longs on stocks that move together lose together. The new trade's loss at its stop plus each open position's
loss times its positive correlation (60 daily returns) must stay within $L_{max}$:

$$
L_{new} + \sum_j \rho^+_j L_j \le L_{max}, \qquad \rho^+_j = \max(0,\ s\, s_j\, \rho_j)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $L_{new},\ L_j$ | the loss at the stop of the new trade and of open position $j$ | money |
| $s,\ s_j$ | +1 long, −1 short | — |
| $\rho_j$ | the correlation of the two symbols' daily log returns over 60 days | −1 to 1 |

A hedge (a negative $s\,s_j\,\rho_j$) adds nothing; it never loosens a limit. The day's limit is the plain sum of the
losses at the stops.

Two cases are set apart (DT16, ADR 0140). A correlation from fewer than 20 common daily returns is **not measured**
(two returns always give $\pm 1$): it counts as $\rho^+_j = 1$, the whole loss, the cautious side, and the check's line
says "not measured: counted whole". A trade a paper account **closed today** is no longer a position: its realised
loss counts in the day's risk and trades, never in the correlated bet, and it is no duplicate of a new
entry on the same symbol and side (the combined review of DT16 and DT17, ADR 0146).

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
- **A stop is a plan, not a guarantee.** The loss at the stop assumes the stop fills at its price; a gap fills past
  it, so the real loss can be larger than every limit above.
- **Kelly is binary here:** it reads the target and the stop exits only; a setup that often ends at neither is
  shown that share and warned above 40 %.
- **Correlation is 60 days of the past.** In a sell-off correlations rise toward 1, so the correlated bet is a
  floor on the shared risk, not its measure.
- **The fresh price's age** is real: Alpaca's free data is 15 minutes late on SIP, live on IEX; a price older than
  the limit blocks rather than size on a guess.
- Not investment advice.

Where it is on the screen: the guide's [Size and check](learn:guide-indicators-and-analysis#size-and-check); the
whole path of a day trade: [Day trading](learn:day-trading).
