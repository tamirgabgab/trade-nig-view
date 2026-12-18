# Cross-sectional ranking: rank-IC, the composite and the board

The Agents view's **Ranking** tab asks which stock features have ranked the stocks' next returns, tests each one
honestly over the research universe, and ranks today's trading universe by their composite only when that one
pre-registered composite passes its own test. The top candidates then get DT11's calibrated odds, a size and a check
against your limits. Nothing here is an order: the board is shown only, for study on paper, and it is not investment
advice.

## What it answers

*"Has a stock's s-score, its 12-1 momentum, its nearness to the 52-week high or its beta told me anything about which
stocks would do better over the next days, after costs and after counting how many things I tried? If so, which of
today's stocks rank first, what are the odds of a plan on them, and how many shares would my limits allow?"*

## Formula

### Point in time and the forward return

The panel is the market's sessions from Settings › Quant's research year (283 sessions earlier, for the features'
warm-up) by every stock with daily bars. A member of the S&P 500 counts only on its days in the index; a
trading-universe stock outside the index counts on every day. A feature at day $t$ reads closes up to $t$ along the
stock's own bars, and its forward return starts at the next close, so a signal never trades at the close that made
it:

$$
y^{(h)}_{t,i} = \ln\frac{C_{t+1+h,i}}{C_{t+1,i}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_{t,i}$ | stock $i$'s adjusted close on day $t$ | price |
| $h$ | the horizon | 1, 5, 10 or 21 trading days |
| $y^{(h)}_{t,i}$ | the log return from the close after $t$ to $h$ days later | about −0.2 to 0.2 |

### Rank-IC and Newey-West

Each day, Spearman's correlation between the feature and $y^{(h)}$ over the $n_t$ stocks with both (average ranks for
ties), on days with $n_t \ge$ **IC needs at least** (30). Over the $T'$ days with an IC, the mean, its Newey-West
variance and the test:

$$
IC_t = \operatorname{corr}\left(R(f_{t,\cdot}),\, R(y^{(h)}_{t,\cdot})\right), \qquad S = \gamma_0 + 2\sum_{j=1}^{L}\Big(1 - \frac{j}{L+1}\Big)\gamma_j, \qquad t = \frac{\overline{IC}}{\sqrt{S/T'}}
$$

$$
L = \max\big(h-1,\ \lfloor 4(T'/100)^{2/9}\rfloor\big), \qquad p = \operatorname{erfc}\big(\lvert t\rvert/\sqrt2\big), \qquad p_1 = \tfrac12\operatorname{erfc}\big(t/\sqrt2\big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $f_{t,i}$ | the feature's value for stock $i$ on day $t$ | |
| $R(\cdot)$ | the day's ranks, 1 to $n_t$ | |
| $n_t$ | stocks with both values on day $t$ | 30 to about 500 |
| $IC_t$ | the day's rank information coefficient | −1 to 1; useful near 0.02 to 0.05 |
| $\overline{IC}$ | its mean over the $T'$ days | |
| $\gamma_j$ | the ICs' autocovariance at lag $j$ | |
| $L$ | the Newey-West lag: overlapping $h$-day returns correlate neighbouring ICs for $h-1$ days | days |
| $t$ | the mean IC's t-statistic | $\lvert t\rvert$ above 3 is strong |
| $p$ | the two-sided p-value, for a feature alone | 0 to 1 |
| $p_1$ | the one-sided p-value, for the composite, whose direction is set before the data | 0 to 1 |

### The composite and the gate

Each feature's ranks each day as a z-score, signed in the direction set before the data, averaged (a stock missing a
feature counts 0 for it):

$$
z_{t,i} = \tfrac14\left(-z^{s}_{t,i} + z^{mom}_{t,i} + z^{52w}_{t,i} - z^{\beta}_{t,i}\right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $z^{s}$ | the s-score's rank z-score (against SPY and the sector ETF, QB1): low ranks higher | about −1.7 to 1.7 |
| $z^{mom}$ | 12-1 momentum's: high ranks higher | |
| $z^{52w}$ | the 52-week high nearness': high ranks higher | |
| $z^{\beta}$ | the 60-day beta against SPY's: low ranks higher | |
| $z_{t,i}$ | the composite | |

The signs come from the literature, not from this data: the s-score reverts (QB1), 12-1 momentum persists
(Jegadeesh-Titman), the 52-week high's nearness leads (George-Hwang), low beta beats high beta for its risk
(Frazzini-Pedersen). Fixing them makes the composite one hypothesis a horizon, tested one-sided, with
Benjamini-Hochberg (or Benjamini-Yekutieli) over its own horizons (4 by default) at the family's $q$ (0.10). It ranks
the board only when it passes at the board's horizon. Testing one combined, pre-registered score instead of picking
the features that pass keeps the family small (4, not 16) and spends no test on choosing a sign; weak features that
each fail alone can pass together.

**Each feature alone** is tested two-sided, with Benjamini-Hochberg over all sixteen (feature, horizon) pairs, as
information: it does not gate the board.

### Quantiles and the trial

Each day the stocks fall in $q$ groups by the feature's rank; each group's mean $y^{(h)}$, less its stocks' mean round
trip $c_i$, is averaged over the days. A stock's $c_i$ is its measured quoted spread (the median of its sampled days,
half of it a side; A2b) where it has one, else twice Cost a side. **Spread, gross** is the top group's mean less the
bottom's in the set direction; **Spread, net** subtracts both legs' round trips, as a long-short book pays them. A tranche of the top group (in the set direction) is opened each
day at the next close and held $h$ days; the book is the mean of the open tranches, less $c/h$ a day for the tranche
replaced. Its annual Sharpe is recorded in the trials registry under the test's settings (cost, quantiles, minimum
stocks, research year, the s-score's window and band), so the Deflated Sharpe knows how many were tried:

$$
g = \left\lfloor \frac{q\,(R - 1)}{n_t} \right\rfloor, \qquad \text{Sharpe} = \sqrt{252}\,\frac{\bar r}{s_r}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $q$ | the quantile groups (here not the FDR's $q$) | 5 |
| $R$ | a stock's rank that day | 1 to $n_t$ |
| $g$ | its group, 0 the lowest | 0 to $q-1$ |
| $c$ | the round trip's cost | 20 bps at 10 a side |
| $\bar r$, $s_r$ | the book's mean daily return and its population deviation | a day |

### The odds and the board

The board's ranking is the composite on the last day over that day's members and the trading stocks. Each of the top
**Candidates with odds** (20) gets a long plan at the last close $C$, the stop $C e^{-k_s\sigma\sqrt h}$ and the target
$C e^{k_t\sigma\sqrt h}$, and DT11's stacked, calibrated walk-forward $p$ of the target first. Four regime sources join
that stack: the trend over **Regime trend** days of $\ln(\text{TLT}/\text{IEF})$ (the curve), $\ln(\text{HYG}/\text{LQD})$
(credit), $\ln\text{UUP}$ (the dollar) and $\ln(\text{RSP}/\text{SPY})$ (concentration), each kept only when it beats
the constant out of sample after the false discovery rate over the stack's sources (else weight 0). The choice and the
verdict use different rows: the first walk's out-of-sample rows are split in time at the bar $b$ where their later half
starts; the sources are chosen on the rows whose label is known before $b$, and the stack's skill and "beats the base
rate" are judged on the rows from $b$ on, which the choice never saw (judging on the rows that chose would flatter it).
The plan enters at the last close $C$, while the IC tests and the forward record enter at the next close: the board
says so. Then:

$$
E[R] = (1-s_n)\bigl(p\,w + (1-p)\,\ell\bigr) + s_n m_n - c_R, \qquad c_R = \frac{c}{1 - e^{-k_s\sigma\sqrt h}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\sigma$ | DT1's daily volatility at the close | about 0.01 to 0.04 |
| $k_s$, $k_t$ | the stop's and the target's multiple of $\sigma\sqrt h$ | 1 and 1.5 |
| $p$ | DT11's calibrated probability of the target first | 0 to 1 |
| $s_n$, $m_n$ | the past plays' share hitting neither side, and their mean R | |
| $w$, $\ell$ | the mean R of a target and of a stop | about 1.5 and −1 |
| $c_R$ | the round trip's cost in R | |
| $E[R]$ | the expected R net of costs | R |

Its range reads $p$ at the ends of the 95% Wilson interval of $p$'s reliability bin. By $E[R]$, a candidate is taken
when its Ledoit-Wolf correlation (daily log returns over the covariance window) with every one already taken is under
**Most correlation** (0.7), at most **Board size** (10). Each gets DT4's size and DT5's check on Settings › Day
trading's account and today's entries.

## Defaults

| Setting | Default | Why |
| --- | --- | --- |
| Horizons | 1, 5, 10, 21 days | a day to a month: the four horizons of the plan |
| Board horizon | 10 days | the plan's holding period |
| IC needs at least | 30 stocks a day | fewer give a noisy Spearman |
| Quantiles | 5 | quintiles, as in the literature |
| Cost a side | 10 bps | a liquid large cap's spread and slippage |
| Candidates with odds | 20 | DT11 runs per candidate: the slow part |
| Board size | 10 | at most the candidates with odds |
| Most correlation | 0.7 | two candidates above it are mostly one bet |
| Regime trend | 63 days | a quarter |
| Stop, Target | 1, 1.5 σ√h | DT5's least reward to risk is 1.5 |
| Calibration bins | 10 | the reliability bin $p$'s range counts in |
| False discovery rate q, method | 0.10, Benjamini-Hochberg | Settings › Quant › Family of strategies |
| Daily bars from | 2016 | Settings › Quant › Research universe |
| Covariance window | 252 days | Settings › Quant › Portfolio |

All but the last three are Settings › Quant › Ranking. The features' own windows are fixed: 12-1 momentum and the
52-week high at QB6's defaults, beta over 60 days, the s-score at Settings › Quant's regression window and half-life
band.

## Worked example

Four stocks on one day: the feature's ranks $(1, 2, 3, 4)$ and the forward returns' ranks $(2, 1, 4, 3)$. Spearman is
$1 - 6\sum d^2/(n(n^2-1)) = 1 - 6\cdot4/60 = 0.6$. Over 2,300 days with a mean IC of 0.03 and a NW standard error of
0.008, $t = 3.75$: as the composite, its one-sided $p_1 = 0.0001$, and among its 4 horizons its BH q is at most
$4 \times 0.0001 = 0.0004$, so it passes. A feature alone with $t = 2.2$ ($p = 0.028$ two-sided) can fail among 16
($q \le 16 \times 0.028 = 0.45$) while the composite it belongs to passes.

**A quintile.** On a day with $n_t = 400$ stocks and $q = 5$, the stock ranked 1 is in group
$\lfloor 5 \cdot 0/400 \rfloor = 0$, the stock ranked 81 in $\lfloor 5 \cdot 80/400 \rfloor = 1$, and the stock ranked
400 in $\lfloor 5 \cdot 399/400 \rfloor = 4$: 80 stocks a group. If the top group's mean 10-day return is 0.6% and the
bottom's 0.2%, each net of a 20 bps round trip is 0.4% and 0%. **Spread, gross** is $0.6 - 0.2 = 0.4\%$;
**Spread, net** pays both legs' round trips: $0.4 - 0.2 - 0.2 = 0\%$, nothing left for a long-short book.

## How to read it

- **Shown only:** the tab's warning says the candidates are to study on paper, not orders; nothing changes a ticket or
  a paper account.
- **The run:** **Stocks**, **Past members** (how many were left out: bars not their own, or none yet), **Test** and
  **Left out**, then the survivorship line.
- **The gate: the composite, its direction set in advance** and **Each feature alone (information)**: the columns
  **Days ahead**, **Rank-IC**, **NW t**, p, q, **Days**, **Stocks a day**, **Top − bottom, net**, **Sharpe** and
  **Verdict**. The verdict is **Passes**, **Fails** or **Not tested** (no day with enough stocks).
- An IC of 0.02 to 0.05 is a useful feature; above 0.1 over years is rare enough to suspect a leak.
- **Passes** says the ranking was unlikely to be luck among the tests tried; it says nothing about the next month.
  If the composite fails, the tab says so and the board stays empty.
- **The regime as sources:** how many candidates kept each regime source (**Kept**, **Weight 0**, **Left out** in
  each candidate's details).
- **The board:** **Candidate**, **Rank**, **Entry**, **Stop**, **Target**, **P(target first)**, **E[R] net**, **Size**,
  **My limits** and **Why**. A range of $E[R]$ that crosses 0 is not an edge you can count on. **Details** say
  whether the odds **Beats**, **Does not beat** or is **Not yet shown to beat** the base rate out of sample.
- **PASS** means no limit of yours blocks it at night; **BLOCK** names the limit. Recheck with a fresh price inside
  the entry window.
- **The forward record** is the only out-of-sample evidence: compare the board's net return with the trading stocks'
  over many boards, not one.

## Evidence

- **The four features have published evidence, in other samples.** Jegadeesh and Titman (1993) found 3 to 12 month
  momentum significant in US stocks over 1965-1989 (about 1% a month for 6 months formed, 6 held), and Jegadeesh and
  Titman (2001) found it continued in the 1990s, with a reversal 4 to 5 years out. George and Hwang (2004) found the
  nearness to the 52-week high explains a large part of momentum, with no long-run reversal (US 1963-2001). Frazzini
  and Pedersen (2014) found high-beta assets have low alpha in US stocks, 20 international markets, bonds and futures;
  their betting-against-beta alpha is about 55 bp a month as cited by a later replication (Herculano 2024), and
  Novy-Marx and Velikov (2018) argue it leans on micro and nano caps, which the S&P 500 does not hold. For the
  s-score, Avellaneda and Lee (2010) reported a Sharpe of 1.1 for mean reversion of residuals against ETFs (US
  1997-2007), 0.9 for residuals against principal components (2003-2007) and 1.51 for the ETF version with volume
  (2003-2007); the 1.44 often quoted is their 2008 working paper's PCA figure.
- **How much is left after costs.** Chen and Velikov (2023) found that across 204 published anomalies the average one
  nets about 4 bp a month after trading costs and post-publication decay; the best about 10 bp, and combinations about
  20 bp.
- **How many were tried.** Harvey, Liu and Zhu (2016) counted 316 published factors and argued a new one needs a
  t-statistic above 3.0, not 2. The composite's one-sided test and BH answer the same worry inside this tab.
- **Why breadth matters.** Grinold (1989)'s fundamental law of active management: the information ratio is about
  $IC\sqrt{BR}$, with $BR$ the independent bets a year. An IC of 0.03 on 500 stocks rebalanced monthly gives
  $0.03\sqrt{6000} = 2.32$ before costs: an upper bound, since the bets are neither independent nor free.

## Decay

- **After publication.** McLean and Pontiff (2016) found, over 97 predictors, returns 26% lower out of sample and 58%
  lower after publication. All four features here were published long before 2016, the research universe's start:
  expect the smaller, post-publication size.
- **After costs.** Chen and Velikov (2023): about 4 bp a month for the average anomaly once costs and decay are
  counted.
- **Momentum crashes.** Daniel and Moskowitz (2016) found momentum crashes in panic states, after market falls and in
  high volatility (1932, and March to May 2009). A composite with momentum in it can lose most in a sharp rebound.
- The forward record is the tab's own decay check: a composite that passed in sample and loses forward has decayed,
  or never was.

## Limits

- **Survivorship:** the trading universe was chosen today, and past members whose bars are not their own are left
  out (the tab says how many); both flatter the past.
- The costs are a flat cost a side, not each stock's spread.
- **Top − bottom, net** is the difference of two net returns: a flat cost cancels in it, so it is not a long-short
  return after costs.
- The tranche Sharpe turns the whole tranche over each day: an upper bound on the cost.
- Four features on the same stocks are not independent tests; BH holds under positive dependence, BY under any.
- DT11's odds read each stock's own past plays: a stock with a short history gets no calibrated odds and stays off
  the board.
- The research universe starts in 2016: about ten years, one crisis (2020) inside.

## Where it comes from

- Grinold, R. C. (1989), *The fundamental law of active management*, Journal of Portfolio Management 15(3).
- Grinold, R. C. and Kahn, R. N. (2000), *Active Portfolio Management*, 2nd ed., McGraw-Hill, for the information
  coefficient.
- Newey, W. K. and West, K. D. (1987), *A simple, positive semi-definite, heteroskedasticity and autocorrelation
  consistent covariance matrix*, Econometrica 55(3).
- Benjamini, Y. and Hochberg, Y. (1995), *Controlling the false discovery rate*, Journal of the Royal Statistical
  Society B 57(1); Benjamini, Y. and Yekutieli, D. (2001), *The control of the false discovery rate in multiple
  testing under dependency*, Annals of Statistics 29(4).
- Jegadeesh, N. and Titman, S. (1993), *Returns to buying winners and selling losers*, Journal of Finance 48(1);
  (2001), *Profitability of momentum strategies: an evaluation of alternative explanations*, Journal of Finance 56(2).
- George, T. J. and Hwang, C.-Y. (2004), *The 52-week high and momentum investing*, Journal of Finance 59(5).
- Frazzini, A. and Pedersen, L. H. (2014), *Betting against beta*, Journal of Financial Economics 111(1).
- Novy-Marx, R. and Velikov, M. (2018), *Betting against betting against beta*, working paper.
- Avellaneda, M. and Lee, J.-H. (2010), *Statistical arbitrage in the US equities market*, Quantitative Finance 10(7).
- Ledoit, O. and Wolf, M. (2004), *Honey, I shrunk the sample covariance matrix*, Journal of Portfolio Management 30(4).
- McLean, R. D. and Pontiff, J. (2016), *Does academic research destroy stock return predictability?*, Journal of
  Finance 71(1).
- Chen, A. Y. and Velikov, M. (2023), *Zeroing in on the expected returns of anomalies*, Journal of Financial and
  Quantitative Analysis 58(3).
- Harvey, C. R., Liu, Y. and Zhu, H. (2016), *... and the cross-section of expected returns*, Review of Financial
  Studies 29(1).
- Daniel, K. and Moskowitz, T. J. (2016), *Momentum crashes*, Journal of Financial Economics 122(2).
- ChartLab: `app/analysis/ranking.py`, `app/api/ranking.py`, `app/api/ranking_run.py`, `app/agent/ranking_board.py`,
  ADR 0155. The universe it reads: [The research universe](learn:research-universe).
