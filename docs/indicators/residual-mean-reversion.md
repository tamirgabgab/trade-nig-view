# Residual mean reversion: the s-score (`residual_mr`)

Strip a stock's daily move of what the market and its sector explain. What is left is the stock's own move: news,
flows, a large order. Does that leftover drift back, and how far is it from where it usually sits? The
**s-score** answers this in standard deviations. This is Avellaneda and Lee's statistical arbitrage signal (2010).

It is a research tool, paper only, and not investment advice. The signal is old and widely known; a low s-score
makes a stock a candidate to study, not a cheap stock.

## What it answers
Has this stock moved more than SPY and its sector ETF explain, by more than it usually strays, in a way that has
tended to drift back? A large negative value says the stock fell more than its benchmarks explain: a candidate for a
rebound against them. A large positive value is the mirror case.

Each bar, over the last $w$ daily returns (default 60):
1. **The betas.** The stock's log return is regressed on SPY's and on its sector ETF's. The ETF's return is first
   cleaned of the market's part, so the two betas are stable when SPY and the ETF move together:
   - $\beta_m$: the stock's whole market beta (the sector's market part included).
   - $\beta_s$: its beta to the sector beyond the market.
2. **The residual.** The part of each day's return the two do not explain, $\varepsilon$. Its running sum $X$ is the
   stock's price relative to where SPY and the sector put it.
3. **Mean reversion.** $X$ is fitted as an AR(1), $X_{j+1} = a + b X_j + \zeta$: the discrete
   [Ornstein-Uhlenbeck](glossary:mean-reversion) process. When $0 < b < 1$ it pulls back to its mean $m$ with a
   half-life of $-\ln 2 / \ln b$ bars.
4. **The s-score.** How far $X$ is from $m$, in the standard deviations it has in equilibrium.

## Formula
In the window, with every return less its window mean ($\tilde y$, $\tilde m$, $\tilde s$):

$$
s_\perp = \tilde s - \gamma \tilde m, \quad \gamma = \frac{\sum \tilde s \tilde m}{\sum \tilde m^2}, \qquad
\beta_m = \frac{\sum \tilde y \tilde m}{\sum \tilde m^2}, \qquad
\beta_s = \frac{\sum \tilde y s_\perp}{\sum s_\perp^2}
$$

$$
\varepsilon_k = \tilde y_k - \beta_m \tilde m_k - \beta_s s_{\perp,k}, \qquad X_j = \sum_{k \le j} \varepsilon_k
$$

$$
X_{j+1} = a + b X_j + \zeta, \qquad m = \frac{a}{1-b}, \qquad
\sigma_{eq} = \sqrt{\frac{\operatorname{Var}(\zeta)}{1-b^2}}, \qquad
\textcolor{#2962FF}{s} = \frac{X_w - m}{\sigma_{eq}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\tilde y$, $\tilde m$, $\tilde s$ | the stock's, SPY's and the sector ETF's daily log returns, less their window means | per bar |
| $\gamma$, $s_\perp$ | the ETF's beta to SPY; the ETF's return with SPY's part taken out | about 1; per bar |
| $w$ | the window | bars, 20–500 (default 60) |
| $\beta_m$, $\beta_s$ | market beta, sector beta beyond the market | about 0.5–1.5; about −1 to 1 |
| $\varepsilon$, $X$ | the residual; its running sum in the window | per bar; log return |
| $a$, $b$ | the AR(1) intercept and slope of the cumulative residual | $b$ under 1 to mean-revert |
| $\zeta$ | the AR(1)'s error | log return |
| $m$, $\sigma_{eq}$ | the equilibrium mean and standard deviation of $X$ | log return |
| $\tau_{1/2} = -\ln 2 / \ln b$ | the half-life | bars; the line exists only for 2–30 (a setting) |
| $\kappa = -\ln b \cdot 252$ | the speed of mean reversion a year | the Residuals tab shows it |
| $s$ | the s-score | about −3 to 3 |

The sector's return is orthogonalised against the market's. The residual is the same as a plain regression on both
returns: the two span the same columns. Only the betas become stable and readable. With the intercept the residuals
sum to zero over the window, so $X_w = 0$ and $s = -m / \sigma_{eq}$, as the paper has it.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Sector ETF | By the stock's sector (the SPDR of its GICS sector: XLK, XLF, …) | the indicator's settings |
| Window, bars | 60 (20 to 500) | the indicator's settings |
| Half-life from, bars / to, bars | 2 and 30 (1 to 500, from not above to) | the indicator's settings |
| Levels | −1.25, −0.5, 0, 0.5, 1.25 | the pane's dashed lines |
| Regression window | 60 days (20 to 500) | Settings › Quant: the Residuals tab, the Odds source, the ranking |
| Shortest half-life / Longest half-life | 2 and 30 days | Settings › Quant |
| Candidate beyond $\lvert s \rvert$ | 1.25 | Settings › Quant: the rows the Residuals tab marks in bold |
| Leaderboard family "Residual mean reversion" | long under −1.25, out over −0.5 or after 30 bars; short mirrored | Position profile |
| The family's grid | entry −1, −1.25, −1.5, −2; exit −0.75, −0.5, −0.25, 0 | each point is a trial |
| Warm-up | $w$ bars | |

The family also has the Position profile's 15 % volatility target and 3 ATR stop.

## Worked example
**The residual of one day.** Over the window, $\beta_m = 1.2$ and $\beta_s = 0.5$. Today, less the window means, the
stock moved −3 %, SPY −1 %, and the ETF beyond SPY's part −0.8 %:

$$
\varepsilon = -3 - 1.2 \cdot (-1) - 0.5 \cdot (-0.8) = -3 + 1.2 + 0.4 = -1.4 \ \%
$$

The market explains −1.2 %, the sector −0.4 %; the stock's own move was −1.4 %.

**The s-score.** Suppose the window's AR(1) fit of $X$ gives $a = 0.3\%$, $b = 0.9$ and a standard deviation of
$\zeta$ of 1 % a day, so $\operatorname{Var}(\zeta) = (1\%)^2$:

$$
\tau_{1/2} = -\frac{\ln 2}{\ln 0.9} = 6.58 \text{ bars}, \qquad \kappa = -\ln 0.9 \cdot 252 = 26.55
$$

$$
m = \frac{0.3\%}{1 - 0.9} = 3\%, \qquad
\sigma_{eq} = \frac{1\%}{\sqrt{1 - 0.81}} = 2.29\%, \qquad
s = \frac{0 - 3}{2.29} = -1.31
$$

The half-life is inside the 2 to 30 band, so the line has a value: −1.31. It is beyond −1.25, so the Residuals tab
marks the row in bold, and the family's long rule would open a long. With $a = 0.2\%$ the mean would be 2 % and
$s = -0.87$: no candidate.

## How to read it
- **The line exists only where the residual mean-reverts fast enough** (half-life 2 to 30 bars). A gap means it
  does not, or its benchmarks' bars are missing. No signal then. On daily and longer bars the fit reads the days
  (weeks, months) the stock, SPY and the ETF all have: a day one of them lacks drops out of the window instead of
  blanking it (QB-D11).
- **The classic rule** (the dashed levels): open a long under −1.25 and close it over −0.5; open a short over 1.25
  and close it under 0.5. In ChartLab the short side is for backtests only; a paper account takes the long side
  only. A short on the s-score pays 1% a year to borrow on the Strategy tab, as on the leaderboard,
  until **Short borrow % a year** is typed under More costs; the family's grid walks both sides, the short mirroring
  the long at every point (over 1.25, out under 0.5 when the long is under −1.25, out over −0.5).
- **Only US stocks.** The ETF is the stock's GICS sector ETF (`Sector ETF` = By the stock's sector), or one you
  choose. On anything else the line is empty and its legend says so.
- **The Sectors view's Residuals tab** shows every US stock of the universe side by side: ETF, β market, β sector,
  R², Residual vol/yr, Half-life (in days, "—" where the residual does not mean-revert), κ/yr and s-score. Click a
  stock for its s-score and its cumulative residual return by day. The tab's note says it plainly: "A candidate
  (bold) is beyond ±1.25; a stock is not cheap because its s-score is low."
- **The Residual mean reversion family** in the leaderboard (Position profile): the entry and exit levels are walked
  forward, and every grid point counts as a trial.
- **The Odds tab** (DT11): the source "Residual s-score (QB1)", on daily bars with Settings › Quant's window and
  band, kept only if it improves the out-of-sample Brier score. A stock that is not a US stock with a sector ETF,
  or whose SPY or ETF bars are not on disk, leaves it out, with the reason.
- **The paper agent's ranking** (Agents › Ranking, QB8): the feature "s-score vs SPY and sector (QB1)". Its
  direction was set before the data: "lower ranks higher (set in advance)", since the s-score reverts.

## Evidence
Avellaneda and Lee (2010) tested the signal on US stocks:
- **Sector-ETF residuals:** a Sharpe ratio of 1.1 from 1997 to 2007.
- **Residuals from principal components (PCA):** 0.9 from 2003 to 2007. The 1.44 sometimes quoted is the 2008
  working paper's PCA figure, after costs, for 1997 to 2007, not the published paper's.
- **Sector ETFs with trading volume** taken into account: 1.51 from 2003 to 2007.

ChartLab's line is the sector-ETF variant, with SPY added beside the ETF (the residual is the same two-factor
regression's). The leaderboard and the Odds tab judge it out of sample like every other source; nothing here
assumes the paper's Sharpe ratios.

## Decay
There is no study of this signal's decay after 2010 in ChartLab's sources. The paper's own figures hint at a decline
inside its sample: the PCA version's 0.9 for 2003–2007 is well under the working paper's 1.44 for the whole decade
(two versions of the paper, so the comparison is rough). In general, across 97 published predictors, returns were on
average 26 % lower out of sample and 58 % lower after publication (McLean and Pontiff 2016), and the average anomaly
nets about 4 bp a month after costs and decay (Chen and Velikov 2023). Expect less than the paper's figures.

## Limits
- **Survivorship.** The universe holds today's stocks: the ones that fell and never came back are missing, and
  missing delisting returns for stocks dropped for poor performance are large (Shumway 1997). The Residuals tab says
  so above its table ([survivorship bias](glossary:survivorship-bias)).
- **One window, many assumptions.** The betas move; the regression assumes they did not inside the window.
- **Costs.** A reversion of half a standard deviation is a small move: commissions, the spread and the borrow eat
  much of it.
- **Many trials.** The family's 16 grid points are 16 tries; the leaderboard counts each one, so the best is judged
  against luck, not alone.
- **Long only on paper.** The paper's strategy is long-short; the paper accounts take the long side only, which keeps
  some market and sector risk.

## Where it comes from
- M. Avellaneda and J.-H. Lee, *Statistical arbitrage in the US equities market*, Quantitative Finance 10(7), 2010
  (a 2008 working paper before it).
- R. D. McLean and J. Pontiff, *Does academic research destroy stock return predictability?*, Journal of Finance
  71(1), 2016.
- A. Y. Chen and M. Velikov, *Zeroing in on the expected returns of anomalies*, Journal of Financial and Quantitative
  Analysis 58(3), 2023.
- T. Shumway, *The delisting bias in CRSP data*, Journal of Finance 52(1), 1997.
- ChartLab: `app/analysis/beta.py`, `app/indicators/residual_mr.py`, ADR 0142, `docs/QB_PLAN.md` (QB1); the
  Residuals tab: `frontend/src/research/ResidualsTab.tsx`.
