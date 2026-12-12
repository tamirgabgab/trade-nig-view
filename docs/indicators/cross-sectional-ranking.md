# Cross-sectional ranking: rank-IC, the composite and the board

The Agents view's **Ranking** tab asks which stock features have ranked the stocks' next returns, tests each one
honestly over the research universe, and ranks today's trading universe by their composite only when that one
pre-registered composite passes its own test. The top
candidates then get DT11's calibrated odds, a size and a check against your limits. Nothing here is an order.

## What it answers

*"Has a stock's s-score, its 12-1 momentum, its nearness to the 52-week high or its beta told me anything about which
stocks would do better over the next days, after costs and after counting how many things I tried? If so, which of
today's stocks rank first, what are the odds of a plan on them, and how many shares would my limits allow?"*

## Formula

**Point in time.** The panel is the market's sessions from Settings › Quant's research year by every stock with
daily bars. A member of the S&P 500 counts only on its days in the index; a trading-universe stock outside the index
counts on every day. A feature at day $t$ reads closes up to $t$ along the stock's own bars, and its forward return
starts at the next close:

$$y^{(h)}_{t,i} = \ln\frac{C_{t+1+h,i}}{C_{t+1,i}}.$$

**Rank-IC.** Each day, Spearman's correlation between the feature and $y^{(h)}$ over the $n_t$ stocks with both
(average ranks for ties), on days with $n_t \ge$ **IC needs at least** (30):

$$IC_t = \operatorname{corr}\left(R(f_{t,\cdot}),\, R(y^{(h)}_{t,\cdot})\right).$$

**Newey-West.** The mean $\overline{IC}$ over the $T'$ days, its HAC variance with
$L = \max(h-1, \lfloor 4(T'/100)^{2/9}\rfloor)$ lags (the overlapping $h$-day returns correlate neighbouring ICs),
$t = \overline{IC}/\sqrt{S/T'}$, the two-sided $p = \operatorname{erfc}(|t|/\sqrt2)$ for a feature alone, and the
one-sided $p_1 = \tfrac12\operatorname{erfc}(t/\sqrt2)$ for the composite, whose direction is set before the data.

**The composite, the gate.** Each feature's ranks each day as a z-score, signed in the direction set before the
data, averaged (a stock missing a feature counts 0 for it):

$$z_{t,i} = \tfrac14\left(-z^{s}_{t,i} + z^{mom}_{t,i} + z^{52w}_{t,i} - z^{\beta}_{t,i}\right).$$

The signs come from the literature, not from this data: the s-score reverts (QB1), 12-1 momentum persists
(Jegadeesh-Titman), the 52-week high's nearness leads (George-Hwang), low beta beats high beta for its risk
(Frazzini-Pedersen). Fixing them makes the composite one hypothesis a horizon, tested one-sided, with
Benjamini-Hochberg (or Benjamini-Yekutieli) over its own horizons (4 by default) at the family's $q$ (0.10). It ranks
the board only when it passes at the board's horizon. Testing one combined, pre-registered score instead of
picking the features that pass keeps the family small (4, not 16) and spends no test on choosing a sign; weak
features that each fail alone can pass together.

**Each feature alone** is tested two-sided, with Benjamini-Hochberg over all sixteen (feature, horizon) pairs, as
information: it does not gate the board.

**Quantiles.** Each day the stocks fall in $q$ groups by the feature's rank, $g = \lfloor q(R-1)/n_t\rfloor$; each
group's mean $y^{(h)}$, less the round trip's cost (twice the cost a side), averaged over the days.

**The trial.** A tranche of the top group (in the set direction) is opened each day at the next close and held $h$ days;
the book is the mean of the open tranches, less $c/h$ a day for the tranche replaced. Its annual Sharpe
$\sqrt{252}\,\bar r/s_r$ is recorded in the trials registry under the test's settings (cost, quantiles, minimum
stocks, research year, the s-score's window and band), so the Deflated Sharpe knows how many were tried.

**The board's ranking** is the composite on the last day over that day's members and the trading stocks.

**The odds.** Each of the top **Candidates with odds** (20) gets a long plan at the last close $C$, the stop
$C e^{-k_s\sigma\sqrt h}$ and the target $C e^{k_t\sigma\sqrt h}$ ($\sigma$ DT1's daily volatility, $k_s = 1$,
$k_t = 1.5$), and DT11's stacked, calibrated walk-forward $p$ of the target first. Four regime sources join that stack,
the trend over **Regime trend** days of $\ln(\text{TLT}/\text{IEF})$, $\ln(\text{HYG}/\text{LQD})$, $\ln\text{UUP}$
and $\ln(\text{RSP}/\text{SPY})$, each kept only when it beats the constant out of sample after the false discovery
rate over the stack's sources. With $s_n$ the past plays' share hitting neither side (mean R $m_n$), $w$ and $\ell$
the mean R of a target and a stop, and $c_R$ the cost in R,

$$E[R] = (1-s_n)\bigl(p\,w + (1-p)\,\ell\bigr) + s_n m_n - c_R,$$

its range read at the ends of the 95% Wilson interval of $p$'s reliability bin.

**The board.** By $E[R]$, a candidate is taken when its Ledoit-Wolf correlation (daily log returns over the
covariance window) with every one already taken is under **Most correlation** (0.7), at most **Board size** (10).
Each gets DT4's size and DT5's check on Settings › Day trading's account and today's entries.

## Defaults

| Setting | Default | Why |
| --- | --- | --- |
| Horizons | 1, 5, 10, 21 days | a day to a month: the four horizons of the plan |
| Board horizon | 10 days | the plan's holding period |
| IC needs at least | 30 stocks a day | fewer give a noisy Spearman |
| Quantiles | 5 | quintiles, as in the literature |
| Cost a side | 10 bps | a liquid large cap's spread and slippage |
| Most correlation | 0.7 | two candidates above it are mostly one bet |
| Stop, Target | 1, 1.5 σ√h | DT5's least reward to risk is 1.5 |

## Worked example

Four stocks on one day: the feature's ranks $(1, 2, 3, 4)$ and the forward returns' ranks $(2, 1, 4, 3)$. Spearman is
$1 - 6\sum d^2/(n(n^2-1)) = 1 - 6\cdot4/60 = 0.6$. Over 2,300 days with a mean IC of 0.03 and a NW standard error of
0.008, $t = 3.75$: as the composite, its one-sided $p_1 = 0.0001$, and among its 4 horizons its BH q is at most
$4 \times 0.0001 = 0.0004$, so it passes. A feature alone with $t = 2.2$ ($p = 0.028$ two-sided) can fail among 16
($q \le 16 \times 0.028 = 0.45$) while the composite it belongs to passes.

## How to read it

- An IC of 0.02 to 0.05 is a useful feature; above 0.1 over years is rare enough to suspect a leak.
- **Passes** says the ranking was unlikely to be luck among the tests tried; it says nothing about the next month.
- A board candidate's range of $E[R]$ that crosses 0 is not an edge you can count on.
- **PASS** means no limit of yours blocks it at night; recheck with a fresh price inside the entry window.
- The forward record is the only out-of-sample evidence: compare the board's net return with the trading stocks'
  over many boards, not one.

## Where it comes from

Grinold and Kahn, *Active Portfolio Management* (2000), for the information coefficient; Newey and West (1987);
Benjamini and Hochberg (1995); Jegadeesh and Titman (1993) for momentum; George and Hwang (2004) for the 52-week high;
Avellaneda and Lee (2010) for the s-score; Frazzini and Pedersen (2014) for low beta; Ledoit and Wolf (2004).

## Limits

- **Survivorship:** the trading universe was chosen today, and past members whose bars are not their own are left
  out (the tab says how many); both flatter the past.
- The costs are a flat cost a side, not each stock's spread.
- The tranche Sharpe turns the whole tranche over each day: an upper bound on the cost.
- Four features on the same stocks are not independent tests; BH holds under positive dependence, BY under any.
- DT11's odds read each stock's own past plays: a stock with a short history gets no calibrated odds and stays off
  the board.
