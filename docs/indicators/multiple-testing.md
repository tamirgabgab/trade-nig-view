# Tests on a family: FDR, SPA and StepM

A sweep of 400 points, a leaderboard's rows on a symbol, every setting of the ETF lab: each is a family of strategies
tried on the same bars. Try enough of them and one will look good by luck. The tests here ask the question once for
the whole family: is any of them better than the benchmark, and which ones?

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

**The bootstrap.** The bars are redrawn $B$ times in blocks (Politis-Romano's stationary bootstrap, mean block
$\ell$): each draw $b$ picks a start uniformly and continues to the next bar with probability $1 - 1/\ell$, wrapping
at the end. The same draws serve every member, so their dependence is kept. With $W_{b,t}$ the times bar $t$ is drawn
in draw $b$, every resampled mean at once is one matrix product,

$$\bar d^*_{b,k} = \frac1n \sum_t W_{b,t}\, d_{t,k}, \qquad \bar D^* = W D / n,$$

400 members × 2,520 bars × 1,000 draws in a tenth of a second.

**Each member alone.** $\hat\omega_k^2 = \frac nB \sum_b (\bar d^*_{b,k} - \bar d_k)^2$, $t_k = \sqrt n\,\bar d_k /
\hat\omega_k$, and the centred draws $z^*_{b,k} = \sqrt n\,(\bar d^*_{b,k} - \bar d_k)/\hat\omega_k$. Its p-value
counts the draws at least as large, plus one (Davison and Hinkley): $p_k = \bigl(1 + \#\{b : z^*_{b,k} \ge t_k\}\bigr)
/ (B + 1)$. A member with no variation (the benchmark itself, a constant gap) is not tested: $p = 1$.

**Benjamini-Hochberg.** Sort the $m$ p-values, $p_{(1)} \le \dots \le p_{(m)}$; the q-value is

$$q_{(i)} = \min_{j \ge i} \min\Bigl(1, \frac{c\,m}{j}\, p_{(j)}\Bigr),$$

with $c = 1$ (BH, valid under positive dependence) or $c = \sum_{j=1}^m 1/j$ (Benjamini-Yekutieli, valid under any
dependence, stricter). A member is a discovery when $q \le$ Settings › Quant's FDR.

**Hansen's SPA.** $T = \max(\max_k t_k, 0)$. Under the null each member's mean is recentred by $g_k$ and

$$
T^*_b = \max\Bigl(\max_k \frac{\sqrt n\,(\bar d^*_{b,k} - g_k)}{\hat\omega_k}, 0\Bigr), \qquad
p = \frac{1 + \#\{T^*_b \ge T\}}{B + 1}.
$$

Three recentrings give three p-values: **lower** $g_k = \max(\bar d_k, 0)$; **consistent**
$g_k = \bar d_k\,\mathbf 1\{\bar d_k \ge -\hat\omega_k\sqrt{2\ln\ln n / n}\}$ (a clearly poor member no longer
inflates the null); **upper** $g_k = \bar d_k$, White's (2000) Reality Check. Lower ≤ consistent ≤ upper.

**Romano-Wolf StepM.** Start with every member active. Reject each active $k$ with $t_k > 0$ and
$\bigl(1 + \#\{b : \max_{j \in A} z^*_{b,j} \ge t_k\}\bigr)/(B+1) \le \alpha$; remove the rejected from the active set
$A$ and repeat on the rest until none is rejected. The rejected members **survive the family**: the chance of naming
any member without an edge is at most $\alpha$ (asymptotically), whatever the dependence.

**Harvey, Liu and Zhu.** After hundreds of published factors, they argue a new one needs $t > 3$, not 2. Each member
with $t_k > 3$ carries the note "t above 3": a rule of thumb beside the tests, not a test.

## Defaults

| Setting | Default | Where |
|---|---|---|
| False discovery rate $q$ | 10% | Settings › Quant › Family of strategies |
| FDR method | Benjamini-Hochberg | same |
| SPA and StepM level $\alpha$ | 5% | same |
| Mean block $\ell$ | 21 trading days (a month; scaled to bars on intraday data) | same |
| Draws $B$ and seed | 1,000, seed 0 | Settings › Calculations |

The benchmark is buy-and-hold on the same bars (Backtest, Leaderboard), the ETF and 1/N (the ETF lab), and the
constant base rate (the Odds tab's sources, whose p-value is the Diebold-Mariano test of the Brier scores).

## Worked example

Six members with $p = (0.01, 0.04, 0.03, 0.04, 1, 0.005)$. Sorted: $0.005, 0.01, 0.03, 0.04, 0.04, 1$, and
$6p_{(i)}/i = 0.03, 0.03, 0.06, 0.06, 0.048, 1$. The running minimum from the right gives q-values
$0.03, 0.03, 0.048, 0.048, 0.048, 1$: at $q = 10\%$ five are discoveries, at 5% five too, at 4% only the first two.
Benjamini-Yekutieli multiplies each by $1 + \tfrac12 + \dots + \tfrac16 = 2.45$ (capped at 1). Bonferroni would
compare each $p$ with $0.05/6 = 0.0083$ and keep only the last one: the FDR names more because it bounds a share, not
a single mistake.

## How to read it

- **Survives the family** is the verdict: the member's edge over the benchmark held when the whole family was
  counted. **Does not survive the family** does not mean it loses: it was not shown better.
- A low **q** with **Does not survive**: a discovery at the FDR level, not at the stricter family-wise one.
- **SPA consistent** near 0: the best of the family is better than the benchmark. Near 1: the best is what luck would
  give. The upper (White) p-value is the most cautious.
- **k of n distinct candidates**: members that traded alike (the same returns) are one hypothesis.
- On the Leaderboard each symbol is its own family (the run's rows on it); **Survives** counts the symbols.

## Where it comes from

Benjamini and Hochberg (1995), *Controlling the false discovery rate*; Benjamini and Yekutieli (2001), *The control of
the false discovery rate in multiple testing under dependency*; White (2000), *A reality check for data snooping*;
Hansen (2005), *A test for superior predictive ability*; Romano and Wolf (2005), *Stepwise multiple testing as
formalized data snooping*; Politis and Romano (1994), *The stationary bootstrap*; Davison and Hinkley (1997),
*Bootstrap methods and their application*; Harvey, Liu and Zhu (2016), *… and the cross-section of expected returns*;
Diebold and Mariano (1995), *Comparing predictive accuracy*.

## Limits

- **The family is what was run**: a sweep is tested on its own points, not on every sweep tried before it (the
  Deflated Sharpe counts those trials).
- **Finite draws:** with 1,000 draws no p-value is below about 0.001, and the tests are close to their level only on
  long samples; on a few hundred bars BH can name a little more than $q$ by luck.
- **One history:** every test redraws the same past; it does not say the edge will last.
- **Paper only:** a survivor is a candidate to study, not a proven edge and not a recommendation to buy.
