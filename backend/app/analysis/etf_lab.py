r"""Constrained portfolios walked forward net of costs, and an ETF against the optimum of its parts
(QB2b, ADR 0145; the research: ``docs/QB2_RESEARCH.md`` §3 and §4).

**The methods** (each from the window's returns, covariance :math:`\Sigma` and mean :math:`\mu`
of ``app.analysis.optimal``; :math:`q = \mu/\lambda`):

* ``equal`` 1/N; ``min_variance`` and ``optimum``, QB2a's closed forms (shorts allowed);
* ``capped``: the optimum long-only under the cap (``constrained.capped``);
* ``l1``: under :math:`\lVert w\rVert_1 \le \delta` (``constrained.l1_limited``);
* ``l2``: on :math:`\Sigma + \eta\bar\sigma^2 I`, :math:`\bar\sigma^2` the average variance
  (``constrained.ridge``; :math:`\eta` has no unit);
* ``turnover``: capped, with the cost :math:`\tau\bar\sigma^2\lVert w - p\rVert_1` from the
  weights :math:`p` held (1/N in sample);
* ``mad``: the least mean absolute deviation, long-only under the cap (``constrained.mad``);
* ``style``: the ETF's effective weights (below), held as a replica.

**Walked forward net of costs.** From ``start``, every ``hold`` periods (a month) each method's
weights are estimated on the ``window`` returns before; the book trades to them, paying the
engine's commission :math:`c` on the value traded, :math:`c\sum_i\lvert w_i - h_i\rvert` of the
equity, from the held weights :math:`h` (the first estimate is bought from cash for free, as the
ETF is); between estimates the weights drift with the prices,
:math:`h_i \leftarrow h_i(1 + r_i)/(1 + h^\top r)`. A short leg pays the borrow :math:`b` a
year on its value, :math:`\tfrac{b}{P}\sum_i \max(-v_i, 0)/V` a period of the equity :math:`V`
(QB-D21). A book whose value reaches zero inside a hold (shorts can lose more than the equity) is
ruined: that day's return is :math:`-1` and every later one 0, the equity staying at zero
(QB-D18). Each method's daily net returns give its
mean, volatility and Sharpe ratio a year, its turnover a year :math:`\sum\lvert w - h\rvert`, and
the average effective number of holdings :math:`1/\sum w_i^2`. Against an ETF :math:`b`: the
tracking error :math:`\sqrt{252}\,\mathrm{sd}(r_p - r_b)` and the active share
:math:`\tfrac12\sum_i\lvert w_i - s_i\rvert` against the style weights :math:`s` estimated at
the same date (the ETF's holdings are not read: the user's answer to QB_PLAN's question 10).

**Style analysis** (Sharpe 1992): :math:`s = \arg\min \mathrm{Var}(r_b - Rs)` over
:math:`s \ge 0`, :math:`\mathbf 1^\top s = 1`: a capped problem with :math:`Q = \mathrm{Cov}(R)`,
:math:`q = \mathrm{Cov}(R, r_b)`; :math:`R^2 = 1 - \mathrm{Var}(r_b - Rs)/\mathrm{Var}(r_b)` says
how much of the ETF its parts explain (today's members only: a part of the index).

**Reverse optimisation**: :math:`\pi = \lambda\Sigma s`, the means under which the ETF's
weights are the optimum (``constrained.implied_returns``), centred on the window's mean (the
budget's multiplier leaves a constant free).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.analysis import constrained, frontier, optimal
from app.models.bars import FloatArray

Method = Literal[
    "equal", "min_variance", "optimum", "capped", "l1", "l2", "turnover", "mad", "style"
]
#: The constrained portfolios of the Portfolio tab, with 1/N.
CONSTRAINED: tuple[Method, ...] = ("equal", "capped", "l1", "l2", "turnover", "mad")
#: The methods against an ETF.
AGAINST: tuple[Method, ...] = (
    "equal",
    "min_variance",
    "optimum",
    "capped",
    "l1",
    "l2",
    "turnover",
    "mad",
    "style",
)
#: Methods that read the risk aversion.
WITH_LAMBDA: frozenset[Method] = frozenset({"optimum", "capped", "l1", "l2", "turnover"})


@dataclass(frozen=True, slots=True)
class Limits:
    """The constraints' settings (Settings > Quant)."""

    cap: float = 0.25  # each weight's most, a fraction of the book (raised to 1/N)
    delta: float = 1.6  # the L1 limit: 1 long-only, 1.6 130/30
    eta: float = 1.0  # L2, in average variances
    tau: float = 0.5  # the turnover cost, in average variances


DEFAULTS = Limits()


def style_weights(
    r: FloatArray, bench: FloatArray, w0: FloatArray | None = None
) -> tuple[FloatArray, float]:
    """(the effective weights, :math:`R^2`) of the ETF's returns ``bench`` on its parts' ``r``
    (module docstring); ``w0``: a warm start."""
    t = len(r)
    xc = r - r.mean(axis=0)
    yc = bench - bench.mean()
    w = constrained.capped(xc.T @ xc / t, xc.T @ yc / t, 1.0, w0=w0).w
    rest = yc - xc @ w
    total = float(yc @ yc)
    return w, (1 - float(rest @ rest) / total if total > 0 else math.nan)


def weights(  # noqa: PLR0911 - one return a method
    method: Method,
    r: FloatArray,
    fitted: Moments,
    limits: Limits,
    risk_aversion: float,
    held: FloatArray | None,
    bench: FloatArray | None = None,
) -> FloatArray | None:
    """One method's weights on the window ``r`` (module docstring); ``held``: the weights held
    (a warm start, and the turnover cost's :math:`p`). None: not defined (``style`` with no
    ETF)."""
    cov, mu = fitted.cov, fitted.mu
    n = len(mu)
    q = constrained.frontier_q(mu, risk_aversion)
    scale = float(np.trace(cov)) / n
    match method:
        case "equal":
            return np.full(n, 1.0 / n)
        case "min_variance":
            return frontier.min_variance(frontier.scalars(cov, mu))
        case "optimum":
            return frontier.optimum(frontier.scalars(cov, mu), risk_aversion)
        case "capped":
            return constrained.capped(cov, q, limits.cap, w0=held).w
        case "l1":
            return constrained.l1_limited(cov, q, limits.delta, w0=held).w
        case "l2":
            return constrained.ridge(cov, q, limits.eta * scale)
        case "turnover":
            p = np.full(n, 1.0 / n) if held is None else held  # may have drifted above the cap
            return constrained.capped(cov, q, limits.cap, p, limits.tau * scale, held).w
        case "mad":
            return constrained.mad(r, limits.cap, w0=held).w
        case "style":
            return None if bench is None else style_weights(r, bench, held)[0]


@dataclass(frozen=True, slots=True)
class Moments:
    """What a window's estimate gives every method."""

    cov: FloatArray
    mu: FloatArray


def moments(r: FloatArray, at: int, x: optimal.Inputs) -> Moments:
    """QB2a's covariance and mean of the window ``r`` (``optimal.estimate``)."""
    est, mu, _ = optimal.estimate(r, at, x)
    return Moments(est.cov, mu)


@dataclass(frozen=True, slots=True)
class Walked:
    """A method's net record walked forward, each a year (module docstring)."""

    mean: float
    vol: float
    sharpe: float
    turnover: float  # sum |w - h| a year
    cost: float  # the costs a year, a fraction of the equity
    holdings: float  # the average 1/sum w^2
    tracking_error: float | None  # against the ETF
    active_share: float | None  # against its style weights
    returns: FloatArray  # the daily net returns
    ruined: bool = False  # its value reached zero: -100% that day, flat after (QB-D18)


def held_returns(
    ahead: FloatArray, w: FloatArray, trade_cost: float, borrow: float
) -> tuple[FloatArray, FloatArray, bool]:
    """One hold's daily net returns of the weights ``w`` bought at its start (paying
    ``trade_cost``, a fraction of the equity), the weights held at its end, and whether its value
    reached zero (module docstring). ``borrow``: a period's rate on the short legs' value."""
    growth = np.cumprod(1 + ahead, axis=0)  # each holding's value, drifting
    legs = growth * w
    value = legs.sum(axis=1)
    before = np.vstack([w, legs[:-1]])  # each leg's value at the period's start
    start = np.concatenate([[1.0], value[:-1]])
    with np.errstate(invalid="ignore", divide="ignore"):
        daily = value / start - 1 - borrow * np.maximum(-before, 0).sum(axis=1) / start
    daily[0] -= trade_cost
    equity = np.cumprod(1 + daily)
    gone = np.flatnonzero(~(equity > 0))
    if len(gone):
        daily[gone[0]] = -1.0
        daily[gone[0] + 1 :] = 0.0
        return daily, w, True
    return daily, legs[-1] / value[-1], False


def walk(
    r: FloatArray,
    methods: Sequence[Method],
    window: int,
    hold: int,
    start: int,
    per_year: int,
    x: optimal.Inputs,
    limits: Limits,
    cost: float,
    bench: FloatArray | None = None,
    borrow: float = 0.0,
) -> dict[Method, Walked]:
    """Each method walked forward from row ``start`` of the returns ``r`` (module docstring);
    ``bench``: the ETF's returns on the same rows; ``cost``: a side, a fraction of the value
    traded; ``borrow``: the short legs' rate a year. ``start >= window``."""
    n = r.shape[1]
    held: dict[Method, FloatArray | None] = dict.fromkeys(methods)
    out: dict[Method, list[FloatArray]] = {m: [] for m in methods}
    traded = dict.fromkeys(methods, 0.0)
    counts: dict[Method, list[float]] = {m: [] for m in methods}
    shares: list[FloatArray] = []
    targets: dict[Method, list[FloatArray]] = {m: [] for m in methods}
    ruined: set[Method] = set()
    for s in range(start, len(r), hold):
        past = r[s - window : s]
        b = None if bench is None else bench[s - window : s]
        fitted = moments(past, s - 1, x)
        ahead = r[s : s + hold]
        if b is not None:
            shares.append(style_weights(past, b, shares[-1] if shares else None)[0])
        for m in methods:
            if m in ruined:  # nothing left to hold: the equity stays at zero
                out[m].append(np.zeros(len(ahead)))
                counts[m].append(counts[m][-1])
                targets[m].append(targets[m][-1])
                continue
            h = held[m]
            w = (
                shares[-1]  # the style weights, estimated once a date
                if m == "style" and b is not None
                else weights(m, past, fitted, limits, x.risk_aversion, h, b)
            )
            if w is None:
                w = np.full(n, 1.0 / n)
            trade = 0.0 if h is None else float(np.abs(w - h).sum())
            traded[m] += trade
            counts[m].append(constrained.effective_count(w))
            targets[m].append(w)
            daily, held[m], gone = held_returns(ahead, w, cost * trade, borrow / per_year)
            out[m].append(daily)
            if gone:
                ruined.add(m)
    years = (len(r) - start) / per_year
    result: dict[Method, Walked] = {}
    for m in methods:
        p = np.concatenate(out[m])
        mean, sd = float(p.mean()) * per_year, float(p.std()) * math.sqrt(per_year)
        te = share = None
        if bench is not None:
            te = float((p - bench[start:]).std()) * math.sqrt(per_year)
            share = float(
                np.mean([np.abs(w - s).sum() / 2 for w, s in zip(targets[m], shares, strict=True)])
            )
        result[m] = Walked(
            mean,
            sd,
            mean / sd if sd > 0 else math.nan,
            traded[m] / years,
            cost * traded[m] / years,
            float(np.mean(counts[m])),
            te,
            share,
            p,
            m in ruined,
        )
    return result


def walk_one(
    r: FloatArray,
    method: Method,
    window: int,
    hold: int,
    start: int,
    per_year: int,
    x: optimal.Inputs,
    limits: Limits,
    cost: float,
    bench: FloatArray | None = None,
    borrow: float = 0.0,
) -> Walked:
    """One method's ``walk`` (a worker process's unit of the grid)."""
    return walk(r, [method], window, hold, start, per_year, x, limits, cost, bench, borrow)[method]
