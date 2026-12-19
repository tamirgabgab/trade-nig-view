# What counts as better

The Planner used to rank every plan by one number: what it is worth at the end. This page explains the other
objectives it can rank by, how each is computed, and when each one is the right question.

## What it answers

*"Option A ends higher. But I live through the years on the way, and in retirement I live on what I take out. Is
A still better if that is what I care about?"*

The end value ignores the road. Two plans with the same end can differ in how high they stood on the way, how deep
they fell, how much they paid out and how evenly. The objective is the one number a run is ranked by: the
probability of winning, the median difference, the dominance, the histograms and the breakevens all follow it.
It is chosen once for the whole Planner (**What counts as better**, in Compare and in Withdraw), saved with a
scenario, and a new scenario starts from Settings › Planner.

## Formula

Every objective is computed on one realization (a plan as entered, one start of history, or one simulated
world), on its **real** net worth: shekels of the first day. The path $W$ is the net worth on the way, before any
exit cost or tax, held flat back to the first day; $E$ is the net end value, after the exit costs and the tax (the
end value every screen shows). Selling at the end is not a fall: the drawdown and the slope read the path alone, the
average ends at $E$. Times $t_0 = 0 < t_1 < \dots < t_K = T$ are in years.

### Objectives on the net worth

$$
\begin{aligned}
\text{End value} &= E \\[4pt]
\text{Average} &= \frac{1}{T} \sum_{k=1}^{K} \frac{W_{k-1} + W_k}{2}\,(t_k - t_{k-1}),
\quad W_K \text{ replaced by } E \\[4pt]
\text{Drawdown penalty} &= E \max(1 - \lambda D,\ 0) \text{ when } E > 0, \text{ else } E, \qquad
D = \max_k \frac{\max_{j \le k} W_j^+ - W_k^+}{\max_{j \le k} W_j^+} \\[4pt]
\text{Slope} &= \frac{\sum_k (t_k - \bar t)\, W_k}{\sum_k (t_k - \bar t)^2} \quad \text{over } t_k \ge T - N \\[4pt]
\text{Goal} &= \mathbb{1}[\,E \ge G\,]
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $W_k$ | the real net worth at $t_k$, before any exit cost or tax | ₪ of the first day |
| $E$ | the real net end value, after the exit costs and the tax | ₪ of the first day |
| $T$ | the plan's length | years |
| $W^+$ | the net worth with a value below zero read as zero | ₪ |
| $D$ | the deepest fall from a running peak, a share of that peak | 0 % to 100 % |
| $\lambda$ | the drawdown penalty: the share of the end value a full drawdown takes (never below nothing; an end in debt is not penalised further) | 1 by default |
| $N$ | the slope's last years (all points when fewer than two fall inside) | 5 by default |
| $\bar t$ | the mean of the times inside the slope's window | years |
| $G$ | the goal; empty: the money put in (Compare) or what there was on the first day (Withdraw) | ₪ |

### Objectives on the withdrawals (Withdraw only)

$$
\begin{aligned}
\text{Total withdrawals} &= \sum_{m=1}^{M} c_m \\[4pt]
\text{Present value} &= \sum_{m=1}^{M} c_m\,(1 + r)^{-m/12} + \beta\, E\,(1 + r)^{-T} \\[4pt]
\text{Certainty equivalent} &= \Big(\frac{1}{Y} \sum_{y=1}^{Y} \bar c_y^{\,1-\gamma}\Big)^{1/(1-\gamma)}
\quad (\gamma = 1:\ \text{the geometric mean}) \\[4pt]
\text{Worst year} &= \min_y \bar c_y
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $c_m$ | the real income of month $m$, after the tax and the costs | ₪ of the first day |
| $M$ | the plan's months | months |
| $r$ | the real yearly discount rate | 2 % by default |
| $\beta$ | the weight of what is left at the end against the income | 0.5 by default |
| $\bar c_y$ | the mean monthly income of whole year $y$ (a last part of a year is left out; under a year, the months there are, as one) | ₪ a month |
| $Y$ | the number of years | years |
| $\gamma$ | the risk aversion: 0 is the plain mean, larger cares more about the lean years | 2 by default |

A year with no income at all makes the certainty equivalent 0 when $\gamma \ge 1$: no even income is worth a year
of nothing. Compare has no withdrawals: an objective of withdrawals there is scored as the end value, and the run
says so.

### Which objectives the breakevens follow

A breakeven is found by bisection on the difference of the two options' objectives. The end value, the average, the
drawdown penalty and the slope change smoothly with an input, and the breakevens follow them. A goal is met or not:
its difference jumps from one value to another with no crossing to find, so the breakevens keep the end value then.
The sustainable amount always keeps its own rule (the share of realizations that last), and the sensitivity always
moves the end value.

## Worked example

Two options over three years, real, in thousands of shekels, with no exit cost or tax (so $E$ is the last point):

| Year | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| A | 100 | 140 | 110 | 150 |
| B | 100 | 115 | 125 | 140 |

- **End value:** A 150, B 140. A is better.
- **Average:** A's trapezoids are $120 + 125 + 130 = 375$ over three years, **125**; B's are $107.5 + 120 + 132.5$,
  **120**. A is still better.
- **Drawdown penalty** ($\lambda = 1$): A fell from 140 to 110, $D = 30/140$, so it scores
  $150\,(1 - 30/140) =$ **117.86**. B never fell and keeps **140**. B is better.
- **Slope** over the last two years ($N = 2$, the points of years 1 to 3): A rises by $(150 - 140)/2 =$ **5** a
  year, B by $(140 - 115)/2 =$ **12.5**. B is better.
- **Goal** of 145: A meets it, B does not.

A Withdraw plan of two years pays 10,000 a month in the first year and 6,000 in the second, and leaves 100,000:

- **Total withdrawals:** $12 \times 10{,}000 + 12 \times 6{,}000 =$ **192,000**.
- **Certainty equivalent:** the plain mean ($\gamma = 0$) is **8,000** a month; the geometric mean ($\gamma = 1$)
  **7,746**; with $\gamma = 2$ the harmonic mean, $2 / (1/10{,}000 + 1/6{,}000) =$ **7,500**.
- **Worst year:** **6,000** a month.
- **Present value** ($r = 2\,\%$, $\beta = 0.5$): the income is worth **188,558** today and half of what is left
  **48,058**, together **236,616**.

The same two options rank differently by objective: that is the point of choosing one.

## How to read it

- **End value** asks what you would have if you stopped at the end. It is the default and the old answer.
- **Average** asks what you would have if you stopped at a random time along the way: the exit date is uncertain.
- **Drawdown penalty** asks the end value of someone who cannot bear a deep fall; raise $\lambda$ to care more.
- **Slope** asks which plan is still growing at the end, and how fast.
- **Goal** asks only whether you got there: P(A > B) is then the share where A met it and B did not, ties half.
- **Total withdrawals** counts every shekel taken, early or late alike. **Present value** prefers an early shekel and
  weighs the bequest. **Certainty equivalent** prefers an even income to one that swings. **Worst year** looks only
  at the leanest year.

## Where it comes from

- The average over the exit time is the expected value of the net worth when the exit month is drawn evenly: the
  same idea as the time-averaged net worth in [Overlapping windows](learn:overlapping-windows).
- The certainty equivalent with constant relative risk aversion (CRRA) is the standard measure of how much a spread
  of outcomes is worth to a risk-averse person; [Risk metrics](learn:risk-metrics) uses it on the end values.
- The drawdown is the one of [Risk metrics](learn:risk-metrics), on the real path.
- Discounting the income and adding a weighted bequest is the usual lifetime-utility shape of retirement studies.

## Limits

- Every objective is a model of what you care about, not a measure of it: the defaults are guesses to change.
- The path between month ends is a straight line: the average misses a fall and a recovery inside one month.
- The withdrawals' objectives see only what reached the hand; a plan that runs out scores the months it paid.
- The tornado (what the answer depends on) still moves the end value, whatever the objective.
- Not financial advice.
