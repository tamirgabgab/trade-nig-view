# QB2 research — optimal portfolio weights: the closed forms, why they fail, and what to build

- Status: research, 2026-12-11. Nothing here is built. It widens round QB2 of [QB_PLAN.md](QB_PLAN.md) into QB2a
  and QB2b.
- Asked for by the user on 2026-12-11: "the weights that give the highest expected return and the lowest
  volatility", solved with Lagrange multipliers for the simple case, with a penalty $\lambda$ for each trader's
  risk level; then harder metrics ($L_1$, $L_p$) solved numerically; then the optimal weights of an ETF's members
  against the ETF's real weights; and the choices behind the inputs (the window, O/H/L/C or the H/L mean).
- Paper only, not financial advice (CLAUDE.md §10). Every formula below is checked against its source before it is
  implemented; the ones marked "verify" are quoted from memory.

## 1. The closed forms
$N$ assets, returns with mean $\mu$ and covariance $\Sigma$ (positive definite), weights $w$ with
$\mathbf 1^\top w = 1$. The portfolio has $\mu_p = w^\top\mu$ and $\sigma_p^2 = w^\top\Sigma w$. Three scalars
recur:

$$A = \mathbf 1^\top\Sigma^{-1}\mathbf 1,\quad B = \mathbf 1^\top\Sigma^{-1}\mu,\quad
C = \mu^\top\Sigma^{-1}\mu,\quad D = AC - B^2 > 0.$$

The objective that works is the mean **less** $\lambda$ times the variance. The sum $\mu_p^2 + \sigma_p^2$ is the
second moment $E[r_p^2]$: minimising it punishes a high return too.

1. **Minimum variance** (no $\mu$): $w_{mv} = \Sigma^{-1}\mathbf 1 / A$, with $\sigma_{mv}^2 = 1/A$.
2. **Mean-variance utility**, the user's $\lambda$: $\max_w\ w^\top\mu - \tfrac{\lambda}{2} w^\top\Sigma w$ subject
   to $\mathbf 1^\top w = 1$. The Lagrangian $L = w^\top\mu - \tfrac\lambda2 w^\top\Sigma w - \gamma(\mathbf 1^\top w - 1)$
   gives $\mu - \lambda\Sigma w - \gamma\mathbf 1 = 0$ and $\gamma = (B - \lambda)/A$, so

   $$w^* = w_{mv} + \frac1\lambda\left(\Sigma^{-1}\mu - \frac BA\,\Sigma^{-1}\mathbf 1\right).$$

   Two-fund separation: every trader holds the minimum-variance portfolio plus $1/\lambda$ of one zero-cost
   portfolio; $\lambda\to\infty$ leaves $w_{mv}$.
3. **A target return $m$** (Markowitz 1952): $\min \tfrac12 w^\top\Sigma w$ subject to $w^\top\mu = m$ and
   $\mathbf 1^\top w = 1$:

   $$w(m) = \frac{(C - Bm)\,\Sigma^{-1}\mathbf 1 + (Am - B)\,\Sigma^{-1}\mu}{D},\qquad
   \sigma^2(m) = \frac{Am^2 - 2Bm + C}{D}.$$

   The efficient frontier is the upper branch of this hyperbola in the $(\sigma, \mu)$ plane.
4. **With a risk-free rate $r_f$**: the tangency portfolio has the highest Sharpe ratio,

   $$w_{tan} = \frac{\Sigma^{-1}(\mu - r_f\mathbf 1)}{\mathbf 1^\top\Sigma^{-1}(\mu - r_f\mathbf 1)},\qquad
   S_{max}^2 = (\mu - r_f\mathbf 1)^\top\Sigma^{-1}(\mu - r_f\mathbf 1),$$

   and the best allocation is $w = \tfrac1\lambda\Sigma^{-1}(\mu - r_f\mathbf 1)$ with the rest in cash. $\lambda = 1$
   is the full Kelly bet for several assets; $1/\lambda$ is the fractional Kelly ChartLab already has for one.
5. **A penalty on the standard deviation** ($\max\ \mu_p - \kappa\sigma_p$, the "with a root" variant): the solution
   stays on the frontier, where its slope is $\kappa$; it is the normal VaR with $z = \kappa$. Without cash it
   exists only for $\kappa > \sqrt{D/A}$ (the asymptote's slope). With cash it is degenerate: unbounded leverage for
   $\kappa < S_{max}$, all cash for $\kappa > S_{max}$. So the variance penalty is the default.

## 2. Why the closed forms fail on real data
They assume $\mu$ and $\Sigma$ are known.
- **$\mu$ can hardly be estimated.** The standard error of a yearly mean is $\sigma/\sqrt{\text{years}}$: 25 %
  volatility and 10 years give ±8 % a year.
- **$\Sigma^{-1}$ amplifies errors** (Michaud 1989, the "error maximiser"): the optimum bets most on the assets whose
  estimates are most wrong, with extreme long-short weights. The condition number of $\Sigma$ says how badly.
- **The in-sample Sharpe is biased upwards**: about $E[\hat S^2] \approx S^2 + N/T$ in per-period units (Kan and
  Zhou 2007; verify the exact adjusted estimator at implementation).
- **1/N is hard to beat** out of sample (DeMiguel, Garlappi and Uppal 2009: about 3,000 months of data for 25 assets
  before mean-variance wins). Every method is shown beside 1/N, and says so when it loses.

## 3. Extensions solved numerically
All in numpy (no scipy at runtime: Smart App Control).

| Extension | Problem | What it gives | Solver |
|---|---|---|---|
| $L_2$ on the weights | $\min w^\top\Sigma w + \eta\lVert w\rVert_2^2$ | Still closed form: $\Sigma \to \Sigma + \eta I$; from minimum variance ($\eta = 0$) to 1/N ($\eta\to\infty$) | closed form |
| $L_1$ on the weights | $\lVert w\rVert_1 \le \delta$ | Sparse and stable (Brodie et al. 2009); with $\mathbf 1^\top w = 1$, $\delta = 1$ is long-only and $\delta = 1.6$ is 130/30 | proximal gradient (soft threshold) |
| Long-only and a cap | $0 \le w_i \le c$ | Equivalent to shrinking $\Sigma$ (Jagannathan and Ma 2003) | projected gradient on the simplex (Duchi et al. 2008) |
| $L_1$ on the turnover | $\tau\lVert w - w_{prev}\rVert_1$ | Trading costs inside the objective | proximal gradient |
| An $L_p$ risk | $\left(E\lvert r_p - \mu_p\rvert^p\right)^{1/p}$ | $p = 1$: mean absolute deviation (Konno and Yamazaki 1991); $p = 2$: the standard deviation; $p\to\infty$: minimax (Young 1998) | subgradient, or a linear program over scenarios |
| One-sided risk | semivariance, CVaR/ES | Punishes losses only (Rockafellar and Uryasev 2000) | linear program; the costliest, deferred |

## 4. An ETF's real weights against the optimum
Four traps:
1. **In sample the optimum always wins.** Only a walk-forward comparison is fair: estimate on a window, hold a
   month, rebalance, pay the engine's costs.
2. **500 members need more than 500 days** for $\Sigma$ to be invertible at all: shrinkage and long-only are needed.
3. **Survivorship**: today's members are yesterday's winners (the warning the Sectors view already carries).
4. **The real weights are a new data source** (the issuer's holdings files): a new host, the user's decision.

Three ways that need no holdings:
- **SPY against the 11 sector ETFs** (all in the universe, $N = 11$, a well-conditioned matrix): where SPY sits
  against their frontier.
- **Returns-based style analysis** (Sharpe 1992): a constrained regression ($w \ge 0$, summing to 1) of the ETF's
  returns on its parts estimates the effective weights from returns alone.
- **Reverse optimisation**: $\pi = \lambda\Sigma w_{etf}$, the expected returns under which the ETF's weights are
  optimal (the prior of Black and Litterman 1992).

The comparison's measures: active share $\tfrac12\sum\lvert w_i - b_i\rvert$, tracking error
$\sqrt{(w-b)^\top\Sigma(w-b)}$, the out-of-sample Sharpe, turnover, and the effective number of holdings
$1/\sum w_i^2$.

## 5. The inputs: the window and O/H/L/C
- **The mean**: close-to-close on adjusted closes only (dividends in). A return on the H/L mean lowers the variance
  artificially and adds false autocorrelation.
- **The variance**: here the range helps. Parkinson, Garman-Klass and Yang-Zhang are 5 to 14 times as efficient as
  close-to-close, and `indicators/hv.py` already has them.
- **The covariance**: no range estimator exists for a pair from daily bars. The hybrid $\Sigma = D\,C\,D$: $D$ from
  Yang-Zhang volatilities, $C$ the shrunk correlation of close-to-close returns.
- **The window**: 1 to 3 years of daily returns, or an EWMA, for $\Sigma$. No window is good for $\mu$: shrink it
  (Bayes-Stein, Jorion 1986, towards the minimum-variance portfolio's mean; or the implied returns of §4) or leave
  it out (minimum variance, ERC, HRP, 1/N).
- **Tel Aviv against New York**: the trading days differ, so a daily correlation is biased; weekly returns for a
  pair across markets.

## 6. What this adds to QB2
- **QB2a**: the covariance estimators (sample, Ledoit-Wolf, EWMA, the Yang-Zhang hybrid) with their condition
  numbers; the closed forms of §1 with $\lambda$ and the frontier; ERC and HRP; the portfolio's VaR and ES with
  marginal and component VaR; one screen with the frontier and the points 1/N, minimum variance, tangency, ERC and
  HRP.
- **QB2b**: the numerical constraints of §3 (long-only and a cap, $L_1$, $L_2$, turnover); the walk-forward
  comparison with an ETF, style analysis and reverse optimisation; every (method, window, $\lambda$) a trial in the
  registry, judged with the deflated Sharpe like any strategy.

## Sources
Markowitz (1952); Sharpe (1992); Black and Litterman (1992); Jorion (1986); Michaud (1989); Konno and Yamazaki
(1991); Young (1998); Rockafellar and Uryasev (2000); Jagannathan and Ma (2003); Ledoit and Wolf (2004); Kan and
Zhou (2007); Duchi, Shalev-Shwartz, Singer and Chandra (2008); Brodie, Daubechies, De Mol, Giannone and Loris
(2009); DeMiguel, Garlappi and Uppal (2009); DeMiguel, Garlappi, Nogales and Uppal (2009); Lopez de Prado (2016,
HRP); Maillard, Roncalli and Teiletche (2010, ERC).
