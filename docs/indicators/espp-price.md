# ESPP Price (`espp_price`)

> **Not verified.** The price line is a plan's arithmetic, but the tax rules it is used with (the Equity compare
> panel, [ESPP](learn:espp), [RSU](learn:rsu), [Section 102](learn:section-102)) come from secondary sources only and
> are `verified=False` until ES7. Planning only, not tax advice.

A dashed line of what an employee stock purchase plan (ESPP) would pay for a share at every bar, with the band between
the price and it tinted, and optionally a dotted line of an RSU grant's value on that day.

## What it measures
The question it answers: "if this bar were a purchase day of my plan, what would I pay?" A plan buys at a discount $d$
off the lower of two prices: the price when the offering started, $L$ months before, and the price on the purchase
day (the *lookback*). Every bar is treated as a purchase day whose offering started $L$ calendar months earlier, so
the line rolls with the chart. The gap between the candles and the line is the plan's gain on the day of the
purchase; it widens when the price has risen over the offering, because the lookback then buys at the old price.

## Formula
$$
\textcolor{#7E57C2}{P_t} = (1-d)\cdot\min(S_{t-L},\,S_t), \qquad
\text{effective discount}_t = 1 - \frac{P_t}{S_t} \;\ge\; d
$$

$$
\textcolor{#00897B}{A_t} = \frac{1}{30}\sum_{i=1}^{30} S^{\text{day}}_{D_t - i}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\textcolor{#7E57C2}{P_t}$ | the ESPP price on bar $t$ (`price`, dashed) | price |
| $d$ | the plan's discount (`discount`) | 0–50 %, a US plan at most 15 % |
| $L$ | the lookback in calendar months (`lookback_months`) | 1–60, commonly 6 |
| $S_t$ | the source of bar $t$ (`source`: close, open, $(H+L)/2$ or $(O+C)/2$) | price |
| $S_{t-L}$ | the source of the last bar at or before the time $L$ calendar months before bar $t$ | price |
| $\textcolor{#00897B}{A_t}$ | an RSU grant's 102 reference value (`rsu`, dotted; `rsu_line`) | price |
| $S^{\text{day}}_{D_t - i}$ | `rsu_source` of the $i$-th trading day before bar $t$'s day $D_t$ | price |

**The month step.** $L$ months back from a bar is the same day of the month at the same UTC time of day; a day past
the target month's end is clamped to it (31 August less 6 months is 28 or 29 February). A holiday or a weekend at that
time reads the last bar before it. Every interval uses the same rule, intraday included.

**The RSU line** reads daily bars on every interval (the symbol's own; or else the chart's bars grouped by day), and
the 30 days end the day before bar $t$'s: a grant's work-income value under section 102 is the average of the 30
trading days before the grant.

## Defaults
| Param | Default | Why |
|---|---|---|
| Discount % | 15 | The common plan, and the US §423 maximum |
| Lookback (months) | 6 | The common offering period |
| Source | Close | A plan buys at the close of the purchase day |
| RSU grant value line | Off | An option for an RSU holder |
| RSU source | Close | As the 102 average is usually computed |

## Warm-up
Time, not bars: $P_t$ is empty until a bar lies $L$ months back, and $A_t$ until 30 earlier trading days exist. The
chart loads the whole history for it (as OBV). On an interval whose history is shorter than $L$ months (1 minute,
usually) the line is empty throughout: switch to a longer interval.

## How to read it
- **The tinted band** is what a purchase on that bar gains at once (gross, before tax): $S_t - P_t$.
- **The effective discount** in the legend is at least $d$. Above it, the lookback helped: the price rose during the
  offering.
- **The Equity compare panel** (the chart's sidebar) picks one purchase day and follows a regular buyer, an ESPP buyer
  and an RSU holder from it, with the 102 tax. It runs the same Python as this line.

## Differences vs TradingView
TradingView has no built-in ESPP line. A real plan buys on fixed purchase dates only; the rolling line answers "what
if" for every bar.

## Pitfalls
- A real plan's offering dates are fixed: the line shows every day, not only the plan's purchase days.
- The plan's limits (the contribution, the \$25,000 a year of a US plan, fractions) are not modelled here; ES3 does.
- The tax is not in the line; the Equity compare panel applies it, with rules that are **not verified**.
