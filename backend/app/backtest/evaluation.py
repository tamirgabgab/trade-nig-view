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
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from statistics import NormalDist

import numpy as np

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
