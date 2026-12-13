# Tests on a family: FDR, SPA and StepM

A sweep of 400 points, a leaderboard's rows on a symbol, every setting of the ETF lab: each is a family of strategies
tried on the same bars. Try enough of them and one will look good by luck. The tests here ask the question once for
the whole family: is any of them better than the benchmark, and which ones? Paper only: a member that survives is a
candidate to study, not investment advice.

## What it answers

*"Of the 25 settings I tried, the best beat buy-and-hold by 4% a year. Is that an edge, or the best of 25 coin
tosses?"*

Each member's **excess** over the benchmark on the same bars, $d_{t,k} = r_{t,k} - r_{t,0}$, is one hypothesis:
$H_k: \mathbb E[d_k] \le 0$ (not better than the benchmark). Three answers sit side by side:

- **Survives the family** (Romano-Wolf StepM): the members whose edge holds after every other member was tried too,
  with at most a chance $\alpha$ of naming even one that has none. This decides the words on every screen.
- **q-value** (Benjamini-Hochberg): among the members named at $q$, the expected share named by luck is at most $q$.
- **SPA p-value** (Hansen): the chance that the best of them looks this good when none is better than the benchmark.

## Formula

### The bootstrap

The bars are redrawn $B$ times in blocks (Politis-Romano's stationary bootstrap, mean block $\ell$): each draw $b$
picks a start uniformly and continues to the next bar with probability $1 - 1/\ell$, wrapping at the end. The same
draws serve every member, so their dependence is kept. With $W_{b,t}$ the times bar $t$ is drawn in draw $b$, every
resampled mean at once is one matrix product,

$$
\bar d^*_{b,k} = \frac1n \sum_t W_{b,t}\, d_{t,k}, \qquad \bar D^* = W D / n,
$$

400 members × 2,520 bars × 1,000 draws in a tenth of a second.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $d_{t,k}$ | member $k$'s return less the benchmark's at bar $t$ | a bar |
| $n$ | the bars | hundreds to thousands |
| $B$ | the draws | 1,000 by default |
| $\ell$ | the mean block | 21 trading days by default |
| $W_{b,t}$ | the times bar $t$ is drawn in draw $b$ | 0, 1, 2, ... |
| $\bar d^*_{b,k}$ | member $k$'s resampled mean excess in draw $b$ | a bar |

### Each member alone

$$
\hat\omega_k^2 = \frac nB \sum_b (\bar d^*_{b,k} - \bar d_k)^2, \qquad
t_k = \frac{\sqrt n\,\bar d_k}{\hat\omega_k}, \qquad
z^*_{b,k} = \frac{\sqrt n\,(\bar d^*_{b,k} - \bar d_k)}{\hat\omega_k}
$$

$$
p_k = \frac{1 + \#\{b : z^*_{b,k} \ge t_k\}}{B + 1}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar d_k$ | member $k$'s mean excess over the benchmark | a bar |
| $\hat\omega_k$ | its bootstrap standard deviation (scaled by $\sqrt n$) | a bar |
| $t_k$ | its studentized excess | about −3 to 3 |
| $z^*_{b,k}$ | the centred draws: what $t_k$ looks like with no edge | about −3 to 3 |
| $p_k$ | its p-value alone (Davison and Hinkley's plus one) | $1/(B+1)$ to 1 |

A member with no variation (the benchmark itself, a constant gap) is not tested: $p = 1$.

### Benjamini-Hochberg and Benjamini-Yekutieli

Sort the $m$ p-values, $p_{(1)} \le \dots \le p_{(m)}$; the q-value is

$$
q_{(i)} = \min_{j \ge i} \min\Bigl(1, \frac{c\,m}{j}\, p_{(j)}\Bigr)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $m$ | the members tested | 2 to a few hundred |
| $p_{(j)}$ | the $j$-th smallest p-value | 0 to 1 |
| $c$ | 1 (BH, valid under positive dependence) or $\sum_{j=1}^m 1/j$ (Benjamini-Yekutieli, valid under any dependence, stricter) | 1 to about 6 |
| $q_{(i)}$ | the q-value: the smallest FDR at which member $(i)$ is a discovery | 0 to 1 |

A member is a discovery when its q-value is at most Settings › Quant's false discovery rate.

### Hansen's SPA

$T = \max(\max_k t_k, 0)$. Under the null each member's mean is recentred by $g_k$ and

$$
T^*_b = \max\Bigl(\max_k \frac{\sqrt n\,(\bar d^*_{b,k} - g_k)}{\hat\omega_k}, 0\Bigr), \qquad
p = \frac{1 + \#\{T^*_b \ge T\}}{B + 1}.
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $T$ | the best member's studentized excess (0 if none is ahead) | 0 to about 4 |
| $T^*_b$ | the same in draw $b$, under the null | 0 to about 4 |
| $g_k$ | the recentring of member $k$'s mean | a bar |
| $p$ | the SPA p-value: lower, consistent or upper | 0 to 1 |

Three recentrings give three p-values: **lower** $g_k = \max(\bar d_k, 0)$; **consistent**
$g_k = \bar d_k\,\mathbf 1\{\bar d_k \ge -\hat\omega_k\sqrt{2\ln\ln n / n}\}$ (a clearly poor member no longer
inflates the null); **upper** $g_k = \bar d_k$, White's (2000) Reality Check. Lower ≤ consistent ≤ upper.

### Romano-Wolf StepM

Start with every member active, the set $A$. Reject each active $k$ with $t_k > 0$ and

$$
\frac{1 + \#\{b : \max_{j \in A} z^*_{b,j} \ge t_k\}}{B+1} \le \alpha;
$$

remove the rejected from $A$ and repeat on the rest until none is rejected.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $A$ | the members not yet rejected | shrinks each step |
| $\max_{j \in A} z^*_{b,j}$ | the largest centred draw among them | about 0 to 4 |
| $\alpha$ | the family-wise level | 5% by default |

The rejected members **survive the family**: the chance of naming any member without an edge is at most $\alpha$
(asymptotically), whatever the dependence.

### Harvey, Liu and Zhu

After hundreds of published factors, they argue a new one needs $t > 3$, not 2. Each member with $t_k > 3$ carries
the note "t above 3": a rule of thumb beside the tests, not a test.

## Defaults

| Setting | Default | Where |
|---|---|---|
| False discovery rate $q$ | 10% (0.001 to 0.5) | Settings › Quant › Family of strategies |
| FDR method | Benjamini-Hochberg (or Benjamini-Yekutieli) | same |
| SPA and StepM level $\alpha$ | 5% (0.001 to 0.5) | same |
| Mean block $\ell$ | 21 trading days, a month (1 to 252; scaled to bars on intraday data) | same |
| Draws $B$ and seed | 1,000 (200 to 10,000), seed 0 | Settings › Calculations |
| The "t above 3" note | $t > 3$ | fixed |

The benchmark is buy-and-hold on the same bars (Backtest, Leaderboard), the ETF and 1/N (the ETF lab), and the
constant base rate (the Odds tab's sources, whose p-value is the Diebold-Mariano test of the Brier scores, with the
same FDR).

## Worked example

Six members with $p = (0.01, 0.04, 0.03, 0.04, 1, 0.005)$. Sorted: $0.005, 0.01, 0.03, 0.04, 0.04, 1$, and
$6p_{(i)}/i = 0.03, 0.03, 0.06, 0.06, 0.048, 1$. The running minimum from the right gives q-values
$0.03, 0.03, 0.048, 0.048, 0.048, 1$: at $q = 10\%$ five are discoveries, at 5% five too, at 4% only the first two.

Benjamini-Yekutieli multiplies each by $1 + \tfrac12 + \dots + \tfrac16 = 2.45$ (capped at 1): q-values
about $0.07, 0.07, 0.12, \dots$, so at $q = 10\%$ only two are discoveries.

Bonferroni would compare each $p$ with $0.05/6$ (about 0.008) and keep only the last one: the FDR names more
because it bounds a share, not a single mistake.

## How to read it

- **Survives the family** is the verdict: the member's edge over the benchmark held when the whole family was
  counted. **Does not survive the family** does not mean it loses: it was not shown better. **Not tested**: it did
  not run, had too few bars, or is the benchmark itself.
- Beside the verdict, "(q ..., p ...)": the member's q-value in the family and its p-value alone; ", t above 3" when
  $t_k > 3$.
- A low **q** with **Does not survive the family**: a discovery at the FDR level, not at the stricter family-wise one.
- The summary line: "k of n distinct candidates survive it (Romano-Wolf StepM at α)"; members that traded alike
  (the same returns) are one hypothesis.
- "Hansen's SPA p-value that the best is no better than ...": the consistent one, with the lower and "White's Reality
  Check" (the upper) beside it. Near 0: the best of the family is better than the benchmark. Near 1: the best is what
  luck would give. The upper p-value is the most cautious.
- On the Leaderboard each symbol is its own family (the run's rows on it); the **Survives** column counts the symbols.
  In the ETF lab, **Family vs 1/N** under **Every setting** tests all the settings against 1/N at once.

## Evidence

These are statistical tests: the evidence for them is about error control (proofs and simulations), not about
profit.

- **Error control.** Benjamini and Hochberg (1995) proved that their step-up rule keeps the false discovery rate at
  most $q$ for independent tests; Benjamini and Yekutieli (2001) proved it under positive dependence and gave the
  stricter version for any dependence. Romano and Wolf (2005) proved that StepM keeps the family-wise error at most
  $\alpha$ asymptotically, and rejects at least as many as a single-step test. Hansen (2005) built SPA to be less
  sensitive than White's (2000) Reality Check to poor and irrelevant members in the family.
- **Why it matters on trading rules.** Sullivan, Timmermann and White (1999) applied the Reality Check to an expanded
  universe of the 26 rules of Brock, Lakonishok and LeBaron (1992) on 100 years of the Dow Jones Industrial Average:
  the rules lost their power after the mid-1980s.
- **Why it matters on factors.** Harvey, Liu and Zhu (2016) counted 316 published factors and argued that, with that
  many tried, a new factor needs a t-statistic above 3.0, not 2.
- **What data mining costs.** McLean and Pontiff (2016) studied 97 published return predictors: their returns were
  26% lower out of sample (before publication, after the papers' samples) and 58% lower after publication. Part of
  the first drop is the luck these tests try to discount.

## Decay

The tests themselves do not decay: their error control holds whenever their assumptions do. What a test cannot see
is the future:

- **A survivor's edge still shrinks.** McLean and Pontiff's 26% out-of-sample and 58% post-publication drops apply
  to edges that passed their authors' tests. Chen and Velikov (2023) found that across 204 published anomalies the
  average one nets about 4 bp a month after costs and decay. No study measures how StepM or SPA survivors in
  particular fare afterwards.
- **Regime change.** Technical rules lost their power after the mid-1980s (Sullivan, Timmermann and White 1999):
  a family tested on a past regime says nothing about the next.
- **The family is what was run.** Trying more sweeps and keeping the best one escapes the correction; the Deflated
  Sharpe counts those trials.

## Limits

- **The family is what was run**: a sweep is tested on its own points, not on every sweep tried before it (the
  Deflated Sharpe counts those trials).
- **Finite draws:** with 1,000 draws no p-value is below about 0.001, and the tests are close to their level only on
  long samples; on a few hundred bars BH can name a little more than $q$ by luck.
- **One history:** every test redraws the same past; it does not say the edge will last.
- **Costs:** a member's excess is what its backtest booked; costs it did not model are not in it.
- **Paper only:** a survivor is a candidate to study, not a proven edge and not a recommendation to buy.

## Where it comes from

- Benjamini, Y. and Hochberg, Y. (1995), "Controlling the false discovery rate: a practical and powerful approach to
  multiple testing", *Journal of the Royal Statistical Society, Series B*.
- Benjamini, Y. and Yekutieli, D. (2001), "The control of the false discovery rate in multiple testing under
  dependency", *Annals of Statistics*.
- White, H. (2000), "A reality check for data snooping", *Econometrica*.
- Hansen, P. R. (2005), "A test for superior predictive ability", *Journal of Business and Economic Statistics*.
- Romano, J. P. and Wolf, M. (2005), "Stepwise multiple testing as formalized data snooping", *Econometrica*.
- Politis, D. N. and Romano, J. P. (1994), "The stationary bootstrap", *Journal of the American Statistical
  Association*.
- Davison, A. C. and Hinkley, D. V. (1997), *Bootstrap methods and their application*, Cambridge University Press.
- Harvey, C. R., Liu, Y. and Zhu, H. (2016), "... and the cross-section of expected returns", *Review of Financial
  Studies* 29(1).
- Diebold, F. X. and Mariano, R. S. (1995), "Comparing predictive accuracy", *Journal of Business and Economic
  Statistics*.
- Sullivan, R., Timmermann, A. and White, H. (1999), "Data-snooping, technical trading rule performance, and the
  bootstrap", *Journal of Finance* 54(5); Brock, W., Lakonishok, J. and LeBaron, B. (1992), "Simple technical trading
  rules and the stochastic properties of stock returns", *Journal of Finance* 47(5).
- McLean, R. D. and Pontiff, J. (2016), "Does academic research destroy stock return predictability?", *Journal of
  Finance* 71(1); Chen, A. Y. and Velikov, M. (2023), "Zeroing in on the expected returns of anomalies", *Journal of
  Financial and Quantitative Analysis* 58(3).

ChartLab: `app/backtest/evaluation.py`, ADR 0147.
