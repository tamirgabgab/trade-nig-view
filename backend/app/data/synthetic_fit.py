r"""A synthetic twin (TY5): K2's parameters (``ReturnShape``) fitted to a market symbol's range.

The source's daily simple returns :math:`r_1 \dots r_n` (dividend-adjusted closes) are read
through K2's own layers (``app.data.synthetic_returns``) in reverse, each by a stated method:

* **memory** :math:`\varphi`, least squares (OLS) of :math:`x_t` on :math:`x_{t-1}`, with
  :math:`x = r - \bar r`: :math:`\hat\varphi = \sum x_t x_{t-1} / \sum x_{t-1}^2`; the innovations
  :math:`e_t = x_t - \hat\varphi x_{t-1}`;
* **GARCH(1,1)** :math:`(a, b)`, Gaussian quasi maximum likelihood with K2's variance targeting,
  :math:`q = \overline{e^2}`, :math:`h_1 = q`, :math:`h_{t+1} = q(1-a-b) + a e_t^2 + b h_t`,
  maximising :math:`-\tfrac12 \sum (\log h_t + e_t^2/h_t)` over :math:`a \le 0.5`,
  :math:`b \le 0.99`, :math:`a + b \le 0.998`; an :math:`a` below 0.005, or a gain in
  :math:`\log L` over :math:`a = b = 0` below 3 (a likelihood ratio of 6, about the 5% level of
  :math:`\chi^2_2`), is no clustering (:math:`a = b = 0`: :math:`b` alone changes nothing);
* **the family**, maximum likelihood on the standardised residuals :math:`z = e/\sqrt h` (moved
  to mean 0 and variance 1, as K2's shocks are) of each family's own shape only (the t's
  :math:`\nu`, the skew-normal's :math:`\alpha`; the normal, uniform and Laplace have none), and
  the lowest :math:`\mathrm{AIC} = 2k - 2\log L` chosen (a uniform that cannot hold the largest
  :math:`|z|` has :math:`\log L = -\infty`);
* **the volatility**, moments: the returns' population variance :math:`\hat\gamma_0` is K2's daily
  diffusion variance, so :math:`\sigma = \sqrt{\hat\gamma_0 (n_Y + 2 C(\hat\varphi))}` with
  :math:`n_Y = \operatorname{round}(N)`, :math:`C = \sum_{k=1}^{n_Y-1} (n_Y-k)\hat\varphi^k`;
* **the mean**, moments: :math:`\mu` solved so K2's daily mean (``targets``) is :math:`\bar r`;
* **jumps** are not fitted (0): a Poisson-normal mixture's likelihood has spikes and flat ridges
  on a few thousand days, and its answer would move with the start values.

Each value is clamped to ``ReturnShape``'s bounds, and every clamp is said. :math:`N` is K2's
year (365.25 x 5 / 7 weekdays), so the twin's days have the source's daily statistics; the
yearly figures beside them use the same year, as the dialog's preview does.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np

from app.data.synthetic_returns import (
    family_density,
    family_moments,
    parametric_returns,
    targets,
)
from app.display import fmt
from app.models.bars import FloatArray
from app.models.synthetic import YEAR_BARS, Distribution, ReturnShape

#: Below this ``a``, or a log-likelihood gain over no GARCH below ``MIN_GAIN``, the layer is read
#: as absent: a likelihood ratio of 6 is about the 5% level of chi-squared with 2 degrees.
MIN_ALPHA = 0.005
MIN_GAIN = 3.0
#: The fit's bounds, ``ReturnShape``'s (a + b kept below 1 by a margin).
MEAN_PCT = (-50.0, 100.0)
VOL_PCT = (1.0, 100.0)
MEMORY = 0.9
DF = (2.05, 100.0)
SKEW = 20.0
GARCH_SUM = 0.998
ALPHA_MAX = 0.5
BETA_MAX = 0.99
FAMILIES: tuple[Distribution, ...] = ("normal", "student_t", "uniform", "laplace", "skew_normal")


@dataclass(frozen=True, slots=True)
class Stats:
    """A series of daily returns: its count, yearly mean and volatility (K2's year), skewness,
    excess kurtosis and lag-1 autocorrelation."""

    days: int
    mean_pct: float
    vol_pct: float
    skewness: float | None
    excess_kurtosis: float | None
    autocorrelation: float


@dataclass(frozen=True, slots=True)
class FamilyFit:
    """One family's maximum likelihood on the standardised residuals: its shape (null: none),
    its log-likelihood and AIC (null: it cannot hold them)."""

    distribution: Distribution
    df: float | None
    skew: float | None
    log_likelihood: float | None
    aic: float | None


@dataclass(frozen=True, slots=True)
class Twin:
    """The fitted shape, each parameter's method, every family's fit, the source's statistics and
    of one twin path as long as the range (in the same formulas), and what was clamped or left
    out."""

    shape: ReturnShape
    methods: dict[str, str]
    families: list[FamilyFit]
    source: Stats
    twin: Stats
    notes: list[str]


def stats(r: FloatArray) -> Stats:
    """The statistics of daily returns ``r`` with the dialog preview's formulas."""
    mean, sd = float(r.mean()), float(r.std())
    centred = (r - mean) / sd if sd > 0 else np.zeros_like(r)
    x = r - mean
    lag = float(np.sum(x[1:] * x[:-1]) / np.sum(x[:-1] ** 2)) if sd > 0 else 0.0
    return Stats(
        days=len(r),
        mean_pct=((1 + mean) ** YEAR_BARS - 1) * 100,
        vol_pct=sd * math.sqrt(YEAR_BARS) * 100,
        skewness=float(np.mean(centred**3)),
        excess_kurtosis=float(np.mean(centred**4) - 3),
        autocorrelation=lag,
    )


def fit(r: FloatArray) -> Twin:
    """K2's parameters for daily simple returns ``r`` (the module docstring)."""
    if not r.std() > 0:
        raise ValueError("The range's closes do not move: nothing to fit")
    notes: list[str] = []
    x = r - r.mean()
    memory = float(np.sum(x[1:] * x[:-1]) / np.sum(x[:-1] ** 2))
    memory = _clamp("Memory", memory, -MEMORY, MEMORY, notes)
    e = x[1:] - memory * x[:-1]
    alpha, beta, h = garch(e)
    z = e / np.sqrt(h)
    z = (z - z.mean()) / z.std()
    families = [_family(d, z) for d in FAMILIES]
    best = min((f for f in families if f.aic is not None), key=lambda f: f.aic or math.inf)
    try:
        base = _base(best, float(r.var()), memory, alpha, beta, notes)
    except ValueError:  # a memory too negative for the volatility (K2's MIN_LIFT)
        notes.append("Memory left at 0: K2 cannot carry the volatility with the memory fitted")
        memory = 0.0
        base = _base(best, float(r.var()), memory, alpha, beta, notes)
    mean_pct = _mean_pct(base, float(r.mean()), notes)
    shape = base.model_copy(update={"mean_pct": mean_pct})
    ReturnShape.model_validate(shape.model_dump())  # the bounds and targets(), as a save would
    # One twin path as long as the range (seed 0, exact: its mean and sigma are the targets), with
    # its layers' tails; a moment the family does not have stays None.
    path = parametric_returns(shape.model_copy(update={"exact": True}), len(r), 0).returns
    drawn = stats(path)
    skew, kurt = family_moments(shape)
    twin = replace(
        drawn,
        skewness=None if skew is None else drawn.skewness,
        excess_kurtosis=None if kurt is None else drawn.excess_kurtosis,
    )
    if alpha == 0:
        notes.append("No volatility clustering found: GARCH left at 0")
    notes.append("Jumps are not fitted (left at 0): their likelihood is unstable on a range")
    methods = {
        "mean_pct": "Moments: the mean daily return, K2's yearly mean solved for it",
        "vol_pct": "Moments: the returns' variance, the memory's share of a year added",
        "memory": "Least squares (OLS) of a day's return on the day before's",
        "garch": "Quasi maximum likelihood (Gaussian, variance targeting)",
        "distribution": "Maximum likelihood of each family's shape, the lowest AIC",
        "jumps": "Not fitted",
    }
    return Twin(shape, methods, families, stats(r), twin, notes)


def _base(
    best: FamilyFit, gamma0: float, memory: float, alpha: float, beta: float, notes: list[str]
) -> ReturnShape:
    """The shape before its mean: the family, the volatility by moments, the layers."""
    n = round(YEAR_BARS)
    lags = np.arange(1, n)
    vol_pct = 100 * math.sqrt(gamma0 * (n + 2 * float(np.sum((n - lags) * memory**lags))))
    return ReturnShape(
        distribution=best.distribution,
        df=best.df or 5.0,
        skew=best.skew if best.skew is not None else -4.0,
        vol_pct=_clamp("Volatility", vol_pct, *VOL_PCT, notes),
        memory=memory,
        garch_alpha=alpha,
        garch_beta=beta,
        jumps_per_year=0.0,
    )


def garch(e: FloatArray) -> tuple[float, float, FloatArray]:
    """K2's GARCH(1,1) by Gaussian QMLE (the module docstring): ``a``, ``b`` and the variances
    :math:`h_t` of ``e`` at them. A grid over :math:`(a, b)` refined five times around its best
    (numpy only): the steps end near 1e-5."""
    q = float(np.mean(e**2))
    step = np.array([ALPHA_MAX, BETA_MAX]) / 20
    best = np.array([ALPHA_MAX, BETA_MAX]) / 2
    none = float(nll_grid(e, q, *np.zeros((2, 1)))[0])
    gain = 0.0
    for _ in range(5):
        a, b = (
            g.ravel()
            for g in np.meshgrid(*(best[i] + step[i] * np.arange(-10, 11) for i in (0, 1)))
        )
        keep = (a >= 0) & (a <= ALPHA_MAX) & (b >= 0) & (b <= BETA_MAX) & (a + b <= GARCH_SUM)
        a, b = a[keep], b[keep]
        nll = nll_grid(e, q, a, b)
        at = int(np.argmin(nll))
        best, gain = np.array([a[at], b[at]]), none - float(nll[at])
        step = step / 5
    if best[0] < MIN_ALPHA or gain < MIN_GAIN:
        return 0.0, 0.0, np.full(len(e), q)
    alpha, beta = round(float(best[0]), 4), round(float(best[1]), 4)
    return alpha, beta, variances(e, q, alpha, beta)


def variances(e: FloatArray, q: float, a: float, b: float) -> FloatArray:
    """:math:`h_1 = q`, :math:`h_{t+1} = q(1-a-b) + a e_t^2 + b h_t`."""
    h = np.empty(len(e))
    h[0] = q
    for t in range(1, len(e)):  # recursive: no closed vectorised form
        h[t] = q * (1 - a - b) + a * e[t - 1] ** 2 + b * h[t - 1]
    return h


def nll_grid(e: FloatArray, q: float, a: FloatArray, b: FloatArray) -> FloatArray:
    """The Gaussian negative log-likelihood at every pair :math:`(a_i, b_i)` at once."""
    h = np.full(len(a), q)
    total = np.zeros(len(a))
    c = q * (1 - a - b)
    for x in e**2:  # over the days, vectorised over the grid
        total += np.log(h) + x / h
        h = c + a * x + b * h
    return 0.5 * total


def _maximise(f: Callable[[float], float], lo: float, hi: float) -> tuple[float, float]:
    """The largest ``f`` on ``[lo, hi]``: the best of 41 points, then a golden-section search
    between its neighbours to 1e-4."""
    grid = np.linspace(lo, hi, 41)
    values = [f(float(x)) for x in grid]
    i = int(np.argmax(values))
    left, right = float(grid[max(i - 1, 0)]), float(grid[min(i + 1, 40)])
    ratio = (math.sqrt(5) - 1) / 2
    while right - left > 1e-4:  # noqa: PLR2004
        x1, x2 = right - ratio * (right - left), left + ratio * (right - left)
        if f(x1) >= f(x2):
            right = x2
        else:
            left = x1
    x = (left + right) / 2
    return (x, f(x)) if f(x) >= values[i] else (float(grid[i]), values[i])


def _family(distribution: Distribution, z: FloatArray) -> FamilyFit:
    def log_l(df: float = 5.0, skew: float = -4.0) -> float:
        shape = ReturnShape(distribution=distribution, df=df, skew=skew)
        density = family_density(shape, z)
        if np.any(density <= 0):
            return -math.inf
        return float(np.sum(np.log(density)))

    df = skew = None
    match distribution:
        case "student_t":
            df, value = _maximise(lambda v: log_l(df=v), *DF)
            df = round(df, 3)
        case "skew_normal":
            skew, value = _maximise(lambda v: log_l(skew=v), -SKEW, SKEW)
            skew = round(skew, 3)
        case _:
            value = log_l()
    if not math.isfinite(value):
        return FamilyFit(distribution, df, skew, None, None)
    k = 0 if df is None and skew is None else 1
    return FamilyFit(distribution, df, skew, value, 2 * k - 2 * value)


def _mean_pct(base: ReturnShape, daily_mean: float, notes: list[str]) -> float:
    def gap(mean_pct: float) -> float:
        return targets(base.model_copy(update={"mean_pct": mean_pct})).m - daily_mean

    lo, hi = MEAN_PCT
    for bound, beyond in ((lo, gap(lo) > 0), (hi, gap(hi) < 0)):
        if beyond:
            notes.append(f"Mean held at its bound {fmt(bound, 'number')}%")
            return bound
    for _ in range(80):  # bisection: K2's daily mean rises with mu
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if gap(mid) < 0 else (lo, mid)
    return (lo + hi) / 2


def _clamp(name: str, value: float, lo: float, hi: float, notes: list[str]) -> float:
    if lo <= value <= hi:
        return value
    bound = lo if value < lo else hi
    notes.append(
        f"{name} held at its bound {fmt(bound, 'number')}: the fit gave {fmt(value, 'number')}"
    )
    return bound
