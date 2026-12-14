r"""Honest evaluation (B4, ADR 0047): pure statistics of luck against skill.

* **Probabilistic and Deflated Sharpe** (Bailey and López de Prado, 2012 and 2014), on a run's
  returns :math:`r_1 \dots r_T` from the capital: the per-bar Sharpe :math:`\widehat{SR}`, its
  skewness :math:`\gamma_3` and (non-excess) kurtosis :math:`\gamma_4`;

  .. math::
      \mathrm{PSR}(SR^*) = \Phi\!\left(\frac{(\widehat{SR} - SR^*)\sqrt{T-1}}
      {\sqrt{1 - \gamma_3 \widehat{SR} + \tfrac{\gamma_4 - 1}{4}\widehat{SR}^2}}\right),\qquad
      SR_0 = \sqrt{V}\left((1-\gamma)\,\Phi^{-1}\!\left(1-\tfrac1N\right)
      + \gamma\,\Phi^{-1}\!\left(1-\tfrac{1}{N e}\right)\right)

  with :math:`N` trials whose per-bar Sharpes vary by :math:`V` and Euler's :math:`\gamma`;
  :math:`\mathrm{DSR} = \mathrm{PSR}(SR_0)` (:math:`SR_0 = 0` for one trial).
* **Minimum track record length** (the same paper of 2012): the returns a Sharpe of this size
  and shape needs for :math:`\mathrm{PSR}(SR^*)` to reach the confidence :math:`1 - \alpha`,

  .. math::
      \mathrm{MinTRL} = 1 + \Big(1 - \gamma_3 \widehat{SR}
      + \tfrac{\gamma_4 - 1}{4}\widehat{SR}^2\Big)
      \left(\frac{z_{1-\alpha}}{\widehat{SR} - SR^*}\right)^{2}

  (infinite when :math:`\widehat{SR} \le SR^*`: no record is long enough).
* **Probability of backtest overfitting** (CSCV, Bailey et al. 2017): the bars split into
  ``blocks`` in order; for each half of them as in-sample, the configuration with the best
  in-sample Sharpe takes its out-of-sample rank :math:`\omega = k / (N + 1)` (1 the worst);
  :math:`\lambda = \ln(\omega / (1 - \omega))`; PBO is the share with :math:`\lambda < 0` (a rank
  at the median, as when every configuration ties, is no evidence either way).
* **Bootstrap**: the trades' returns on the equity drawn with replacement, and the bar returns by
  a stationary block bootstrap (Politis and Romano; blocks of a month on average), ``draws``
  times from a fixed seed: the 5, 50 and 95% points of the net annual return, the total return
  and the deepest drawdown, and the share that lost money.
* **The expectation band** (AG5, ADR 0095): paths of a forward record's length drawn from a
  model's out-of-sample and holdout daily returns by the same block bootstrap; the 5, 50 and 95%
  points at each step, and a **simultaneous** lower band that 95% of the paths never cross over
  the whole record (``simultaneous``), so that leaving it has a false alarm of 5% over the record.
* **Tests on a family** (QB3, ADR 0147): :math:`K` strategies against a benchmark on the same
  :math:`n` bars, :math:`d_{t,k} = r_{t,k} - r_{0,t}`, :math:`\bar d_k` its mean. The stationary
  bootstrap's resampled means :math:`\bar d^*_{k,b}` (``family_means``) give
  :math:`\hat\omega_k^2 = \frac nB \sum_b (\bar d^*_{k,b} - \bar d_k)^2` and the studentized
  :math:`t_k = \sqrt n\,\bar d_k / \hat\omega_k`; a strategy with no variation
  (:math:`\hat\omega_k = 0`, e.g. the benchmark itself) is left out of every maximum with
  :math:`p = 1`. A p-value of a statistic :math:`x` against its draws :math:`x^*_b` is
  :math:`(1 + \#\{b: x^*_b \ge x\})/(B + 1)` (``tail``). Each alone: :math:`p_k` of :math:`t_k`
  against :math:`z^*_{k,b} = \sqrt n(\bar d^*_{k,b} - \bar d_k) / \hat\omega_k`, fed to
  **Benjamini-Hochberg** (``fdr``). **Hansen's SPA** (2005):
  :math:`T = \max(\max_k t_k, 0)` against
  :math:`T^*_b = \max(\max_k \sqrt n(\bar d^*_{k,b} - g(\bar d_k)) / \hat\omega_k, 0)` with
  :math:`g^l(x) = \max(x, 0)`, :math:`g^c(x) = x\,\mathbf 1\{x \ge -\hat\omega_k
  \sqrt{2\ln\ln n / n}\}` and :math:`g^u(x) = x` (the studentized Reality Check of White,
  2000), :math:`p` of :math:`T` against :math:`T^*_b` (1 when no strategy is ahead). **Romano and
  Wolf's StepM** (2005, studentized): with the active set :math:`A` (all at first), every
  :math:`k \in A` whose :math:`t_k` has a p-value of at most :math:`\alpha` against
  :math:`\max_{j\in A} z^*_{j,b}` is rejected and leaves :math:`A`, until a step rejects none
  (the family-wise error stays at most :math:`\alpha`). These are statistics of the whole
  sample, with no value at a bar, so no lookahead test applies to them.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from statistics import NormalDist
from typing import Literal

import numpy as np
import numpy.typing as npt

from app.models.bars import FloatArray, IntArray
from app.models.calc import DRAWS, SEED

EULER = 0.5772156649015329
NORMAL = NormalDist()
BLOCKS = 10
CHUNK = 100  # resamples at a time (memory: CHUNK x bars)
#: AG5's band: blocks of a month of sessions on average (B4's month, answer 78).
BAND_BLOCK = 21


@dataclass(frozen=True, slots=True)
class Moments:
    sharpe: float  # a bar, not annualised
    skew: float
    kurtosis: float  # not excess: 3 for a normal
    count: int


def moments(r: FloatArray) -> Moments:
    """The per-bar Sharpe and the shape of ``r`` (no deviation: a Sharpe of 0, a normal shape)."""
    sd = float(np.std(r, ddof=1)) if len(r) > 1 else 0.0
    if not sd > 0:
        return Moments(0.0, 0.0, 3.0, len(r))
    z = (r - r.mean()) / np.std(r)
    return Moments(float(r.mean()) / sd, float(np.mean(z**3)), float(np.mean(z**4)), len(r))


def psr(m: Moments, benchmark: float) -> float:
    """The probability that the true per-bar Sharpe beats ``benchmark`` (module docstring)."""
    if m.count < 2:  # noqa: PLR2004 - one return says nothing
        return math.nan
    spread = 1 - m.skew * m.sharpe + (m.kurtosis - 1) / 4 * m.sharpe**2
    if not spread > 0:
        return math.nan
    return NORMAL.cdf((m.sharpe - benchmark) * math.sqrt(m.count - 1) / math.sqrt(spread))


def expected_max_sharpe(trials: int, variance: float) -> float:
    """:math:`SR_0`: the best per-bar Sharpe of ``trials`` with no skill, their Sharpes varying by
    ``variance``."""
    if trials <= 1 or not variance > 0:
        return 0.0
    first = NORMAL.inv_cdf(1 - 1 / trials)
    second = NORMAL.inv_cdf(1 - 1 / (trials * math.e))
    return math.sqrt(variance) * ((1 - EULER) * first + EULER * second)


def deflated_sharpe(m: Moments, trials: int, variance: float) -> float:
    return psr(m, expected_max_sharpe(trials, variance))


def min_track_record(m: Moments, benchmark: float, confidence: float = 0.95) -> float:
    """MinTRL: the returns ``m``'s Sharpe and shape need for ``psr(m, benchmark)`` to reach
    ``confidence`` (module docstring); inf when the Sharpe does not beat ``benchmark``."""
    spread = 1 - m.skew * m.sharpe + (m.kurtosis - 1) / 4 * m.sharpe**2
    if not m.sharpe > benchmark or not spread > 0:
        return math.inf
    return 1 + spread * (NORMAL.inv_cdf(confidence) / (m.sharpe - benchmark)) ** 2


def pbo(returns: FloatArray, blocks: int = BLOCKS) -> tuple[float, list[float]]:
    """PBO and every combination's :math:`\\lambda`; ``returns``: one column a configuration, one
    row a bar (each block's sums make every combination cheap)."""
    parts = np.array_split(returns, blocks)
    n = np.array([len(p) for p in parts], dtype=np.float64)[:, None]
    s1 = np.stack([p.sum(axis=0) for p in parts])
    s2 = np.stack([(p**2).sum(axis=0) for p in parts])

    def sharpe(idx: Sequence[int]) -> FloatArray:
        k = list(idx)
        count, total, squares = n[k].sum(), s1[k].sum(axis=0), s2[k].sum(axis=0)
        mean = total / count
        var = np.maximum(squares / count - mean**2, 0.0) * count / max(count - 1, 1)
        sd = np.sqrt(var)
        return np.where(sd > 0, mean / np.where(sd > 0, sd, 1.0), 0.0)

    configs = returns.shape[1]
    lambdas: list[float] = []
    for inside in combinations(range(blocks), blocks // 2):
        outside = [b for b in range(blocks) if b not in inside]
        best = int(np.argmax(sharpe(inside)))
        oos = sharpe(outside)
        mine = float(oos[best])
        below, ties = int(np.count_nonzero(oos < mine)), int(np.count_nonzero(oos == mine))
        rank = 1 + below + 0.5 * (ties - 1)  # ties share their ranks
        omega = rank / (configs + 1)
        lambdas.append(math.log(omega / (1 - omega)))
    return float(np.mean(np.asarray(lambdas) < 0)), lambdas


@dataclass(frozen=True, slots=True)
class Spread:
    p5: float
    p50: float
    p95: float


@dataclass(frozen=True, slots=True)
class Resampled:
    draws: int
    cagr: Spread
    total_return: Spread
    max_drawdown: Spread
    loss_share: float


def _summarise(paths: FloatArray, years: float) -> Resampled:
    """Equity paths (one row a draw, from 1) to their spread."""
    final = paths[:, -1]
    total = final - 1
    with np.errstate(divide="ignore", invalid="ignore"):
        cagr = np.where(final > 0, final ** (1 / years) - 1, -1.0) if years > 0 else total
    peaks = np.maximum.accumulate(np.concatenate((np.ones((len(paths), 1)), paths), axis=1), axis=1)
    deepest = (paths / peaks[:, 1:] - 1).min(axis=1)

    def spread(x: FloatArray) -> Spread:
        p5, p50, p95 = np.percentile(x, (5, 50, 95))
        return Spread(float(p5), float(p50), float(p95))

    return Resampled(
        len(paths), spread(cagr), spread(total), spread(deepest), float(np.mean(total < 0))
    )


def bootstrap_trades(
    returns: FloatArray, years: float, draws: int = DRAWS, seed: int = SEED
) -> Resampled | None:
    """The trades' returns on the equity, drawn with replacement in a new order."""
    if len(returns) == 0:
        return None
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(returns), size=(draws, len(returns)))
    return _summarise(np.cumprod(1 + returns[picks], axis=1), years)


def bootstrap_mean(
    x: FloatArray, draws: int = DRAWS, seed: int = SEED, confidence: float = 0.95
) -> tuple[float, float] | None:
    """The percentile interval of the mean of ``x``: its values drawn with replacement, as
    ``bootstrap_trades`` draws them (NT4's record); None under two values."""
    if len(x) < 2:  # noqa: PLR2004
        return None
    rng = np.random.default_rng(seed)
    means = x[rng.integers(0, len(x), size=(draws, len(x)))].mean(axis=1)
    tail = 100 * (1 - confidence) / 2
    low, high = np.percentile(means, (tail, 100 - tail))
    return float(low), float(high)


def bootstrap_bars(
    returns: FloatArray, years: float, block: int, draws: int = DRAWS, seed: int = SEED
) -> Resampled | None:
    """The bar returns by a stationary block bootstrap: a block starts anywhere and ends with a
    chance of ``1 / block`` at each bar (it wraps around the end)."""
    t = len(returns)
    if t < 2:  # noqa: PLR2004
        return None
    rng = np.random.default_rng(seed)
    rows = [
        np.cumprod(1 + returns[stationary_index(rng, min(CHUNK, draws - done), t, block)], axis=1)
        for done in range(0, draws, CHUNK)
    ]
    return _summarise(np.concatenate(rows), years)


def stationary_index(
    rng: np.random.Generator, k: int, t: int, block: int, n: int | None = None
) -> IntArray:
    """``k`` rows of ``t`` indices into ``n`` bars (``t`` by default): blocks of consecutive bars
    from a uniform start, each ending with a chance of ``1 / block`` at each bar (a mean length of
    ``block``)."""
    n = t if n is None else n
    at = np.arange(t)
    new = rng.random((k, t)) < 1 / max(block, 1)
    new[:, 0] = True
    block_id = np.cumsum(new, axis=1) - 1
    began = np.maximum.accumulate(np.where(new, at, 0), axis=1)
    starts = rng.integers(0, n, size=(k, t))
    return (np.take_along_axis(starts, block_id, axis=1) + at - began) % n


# --- AG5 (ADR 0095): the expectation band, calibration, a sign test ----------------------------


@dataclass(frozen=True, slots=True)
class Band:
    """The growth of 1 after each of ``horizon`` returns: the 5, 50 and 95% points of the
    bootstrap's paths at each step, and the simultaneous ``lower`` band (``simultaneous``)."""

    p5: FloatArray
    p50: FloatArray
    p95: FloatArray
    lower: FloatArray
    draws: int


def band(
    returns: FloatArray, horizon: int, block: int = BAND_BLOCK, draws: int = DRAWS
) -> Band | None:
    """Paths of ``horizon`` returns drawn from ``returns`` by the stationary block bootstrap (the
    module docstring), from the fixed seed; None without two returns or a step."""
    if len(returns) < 2 or horizon < 1:  # noqa: PLR2004
        return None
    rng = np.random.default_rng(SEED)
    rows = [
        np.cumprod(
            1
            + returns[
                stationary_index(rng, min(CHUNK, draws - done), horizon, block, len(returns))
            ],
            axis=1,
        )
        for done in range(0, draws, CHUNK)
    ]
    paths = np.concatenate(rows)
    p5, p50, p95 = np.percentile(paths, (5, 50, 95), axis=0)
    return Band(p5, p50, p95, simultaneous(paths), len(paths))


def simultaneous(paths: FloatArray, alpha: float = 0.05) -> FloatArray:
    r"""The lower band that at most ``alpha`` of ``paths`` (one row a path) ever cross.

    Each column ranked (0 the lowest), a path's depth is its lowest rank over the steps,
    :math:`m_d = \min_t \operatorname{rank}_d(t)`; with :math:`k^*` the largest :math:`k` with
    :math:`\#\{m_d < k\} \le \lfloor \alpha D \rfloor`, the band at each step is the column's
    :math:`k^*`-th lowest value: a path falls below it at a step only where its rank there is under
    :math:`k^*`, so the paths that ever do are those with :math:`m_d < k^*`."""
    d = len(paths)
    ranks = np.argsort(np.argsort(paths, axis=0, kind="stable"), axis=0, kind="stable")
    depth = np.sort(ranks.min(axis=1))
    allowed = math.floor(alpha * d)
    k = int(depth[allowed]) if allowed < d else d - 1  # #{m < depth[allowed]} <= allowed
    return np.sort(paths, axis=0)[k]


@dataclass(frozen=True, slots=True)
class Reliability:
    """Per bin of the forecast probability: its mean, the observed share and the count; the
    Brier score, and the base rate's (the observed share as every forecast)."""

    n: int
    forecast: tuple[float, ...]
    observed: tuple[float, ...]
    count: tuple[int, ...]
    brier: float
    brier_base: float


def reliability(f: FloatArray, o: FloatArray, bins: int = 10) -> Reliability:
    r"""Forecasts :math:`f_i \in [0, 1]` against outcomes :math:`o_i \in \{0, 1\}`: bin
    :math:`\min(\lfloor b f_i \rfloor, b - 1)`; :math:`\text{Brier} = \frac1n\sum (f_i -
    o_i)^2`, the base's :math:`\frac1n\sum(\bar o - o_i)^2` (NaN where a bin is empty)."""
    at = np.minimum((f * bins).astype(np.int64), bins - 1)
    count = np.bincount(at, minlength=bins)
    sum_f = np.bincount(at, weights=f, minlength=bins)
    sum_o = np.bincount(at, weights=o, minlength=bins)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean_f, mean_o = sum_f / count, sum_o / count
    return Reliability(
        n=len(f),
        forecast=tuple(float(v) for v in mean_f),
        observed=tuple(float(v) for v in mean_o),
        count=tuple(int(v) for v in count),
        brier=float(np.mean((f - o) ** 2)),
        brier_base=float(np.mean((o.mean() - o) ** 2)),
    )


def sign_test(wins: int, n: int) -> float:
    """The two-sided binomial p-value of ``wins`` in ``n`` against a coin (1 with no trial)."""
    if n == 0:
        return 1.0
    k = min(wins, n - wins)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


# --- QB3 (ADR 0147): tests on a family of strategies --------------------------------------------

FdrMethod = Literal["bh", "by"]
BoolArray = npt.NDArray[np.bool_]
#: Harvey, Liu and Zhu (2016): a new strategy's t-statistic should pass 3, not 2.
HLZ_T = 3.0


def fdr(p: FloatArray, method: FdrMethod = "bh") -> FloatArray:
    r"""Each p-value's q-value: :math:`q_{(i)} = \min_{j \ge i} \min(1, c_m\,m\,p_{(j)} / j)`
    over the p-values in ascending order, :math:`c_m = 1` (Benjamini and Hochberg, 1995) or
    :math:`\sum_{i=1}^m 1/i` (Benjamini and Yekutieli, 2001, under any dependence); rejecting
    :math:`q \le q^*` keeps the false discovery rate at most :math:`q^*`."""
    m = len(p)
    if m == 0:
        return np.empty(0)
    c = float(np.sum(1 / np.arange(1, m + 1))) if method == "by" else 1.0
    order = np.argsort(p, kind="stable")
    scaled = c * m * p[order] / np.arange(1, m + 1)
    out = np.empty(m)
    out[order] = np.minimum(np.minimum.accumulate(scaled[::-1])[::-1], 1.0)
    return out


def family_means(d: FloatArray, block: int, draws: int = DRAWS, seed: int = SEED) -> FloatArray:
    r"""The resampled means :math:`\bar d^*_{k,b}` (one row a draw) of ``d`` (one column a
    strategy) by the stationary bootstrap (``stationary_index``, from ``seed``, ``CHUNK`` draws at
    a time): with :math:`W_{b,t}` the times bar :math:`t` is drawn in draw :math:`b`,
    :math:`\bar D^* = W D / n`, one matrix product instead of gathering the bars."""
    n = len(d)
    rng = np.random.default_rng(seed)
    out: list[FloatArray] = []
    for done in range(0, draws, CHUNK):
        rows = min(CHUNK, draws - done)
        at = stationary_index(rng, rows, n, block) + n * np.arange(rows)[:, None]
        counts = np.bincount(at.ravel(), minlength=rows * n).reshape(rows, n)
        out.append(counts.astype(np.float64) @ d / n)
    return np.concatenate(out)


def tail(star: FloatArray, stat: FloatArray | float) -> FloatArray:
    r"""The bootstrap p-value :math:`(1 + \#\{b: x^*_b \ge x\}) / (B + 1)` of each column of
    ``star`` (one row a draw) at ``stat`` (Davison and Hinkley 1997, 4.2: at least :math:`1/(B+1)`
    and valid for any :math:`B`, where :math:`\#\{x^* > x\}/B` rejects too often)."""
    return (1 + np.sum(star >= stat, axis=0)) / (len(star) + 1)


@dataclass(frozen=True, slots=True)
class FamilyTest:
    """A family's tests (module docstring); one entry a strategy."""

    bars: int
    draws: int
    block: int
    mean: FloatArray  # the mean excess over the benchmark, a bar
    t: FloatArray  # studentized; NaN: no variation
    p: FloatArray  # each alone, against the benchmark
    q: FloatArray  # its FDR q-value
    fdr_kept: BoolArray  # q <= the level
    stepm_kept: BoolArray  # rejected by StepM: better than the benchmark
    spa_lower: float
    spa_consistent: float
    spa_upper: float


def family_test(
    d: FloatArray,
    means: FloatArray,
    alpha: float,
    level: float,
    method: FdrMethod = "bh",
    block: int = 0,
) -> FamilyTest:
    """The tests of the module docstring on ``d`` (one column a strategy's excess over the
    benchmark, at least two bars) and its resampled ``means`` (``family_means``, drawn in blocks
    of ``block`` bars on average)."""
    n, k = d.shape
    draws = len(means)
    mean = d.mean(axis=0)
    omega = np.sqrt(n * np.mean((means - mean) ** 2, axis=0))
    # No variation beyond rounding: the benchmark itself, or a constant gap.
    spread = np.max(np.abs(d - mean), axis=0, initial=0.0)
    scale = np.max(np.abs(d), axis=0, initial=0.0)
    valid = (spread > 1e-10 * scale) & (omega > 1e-9 * np.sqrt(n) * spread)
    root = math.sqrt(n)
    safe = np.where(valid, omega, 1.0)
    t = np.where(valid, root * mean / safe, np.nan)
    z = root * (means - mean) / safe  # centred, studentized: one row a draw
    p = np.where(valid, tail(z, np.where(valid, t, 0.0)), 1.0)
    q = fdr(p, method)

    def spa(g: FloatArray) -> float:
        if not valid.any():
            return 1.0
        stat = max(float(np.max(t[valid])), 0.0)
        star = np.maximum((root * (means - g) / safe)[:, valid].max(axis=1), 0.0)
        return float(tail(star, stat))

    # Hansen's threshold of a very poor strategy (none under three bars: ln ln n undefined).
    floor = -omega * math.sqrt(2 * math.log(math.log(n)) / n) if n > math.e else np.full(k, -np.inf)
    kept = np.zeros(k, dtype=np.bool_)
    active = valid.copy()
    while active.any():
        top = z[:, active].max(axis=1)
        new = active & (tail(top[:, None], np.where(valid, t, np.inf)) <= alpha)
        if not new.any():
            break
        kept |= new
        active &= ~new
    return FamilyTest(
        bars=n,
        draws=draws,
        block=block,
        mean=mean,
        t=t,
        p=p,
        q=q,
        fdr_kept=q <= level,
        stepm_kept=kept,
        spa_lower=spa(np.maximum(mean, 0.0)),
        spa_consistent=spa(np.where(mean >= floor, mean, 0.0)),
        spa_upper=spa(mean),
    )


def run_family(
    d: FloatArray,
    block: int,
    alpha: float,
    level: float,
    method: FdrMethod = "bh",
    draws: int = DRAWS,
    seed: int = SEED,
) -> FamilyTest:
    """``family_test`` on ``family_means``: the whole family in one call."""
    return family_test(d, family_means(d, block, draws, seed), alpha, level, method, block)
