"""Golden models of QB2b's walk forward and style analysis (``app.analysis.etf_lab``), written
as plain loops, a day and a symbol at a time: an independent implementation of the module
docstring's formulas. The weights themselves come from ``etf_lab.weights`` (each solver has its
own golden model in ``constrained_models``); this one checks the drift, the trades, the costs
and the records."""

from __future__ import annotations

import math

import numpy as np

from app.analysis import etf_lab, optimal
from app.models.bars import FloatArray
from tests.golden import constrained_models as cm


def _std(xs: list[float]) -> float:
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))


def walk(
    r: FloatArray,
    method: etf_lab.Method,
    window: int,
    hold: int,
    start: int,
    per_year: int,
    x: optimal.Inputs,
    limits: etf_lab.Limits,
    cost: float,
    bench: FloatArray,
) -> dict[str, float]:
    """One method's record: each day the book's value moves by each holding's return, the
    holdings drift with their prices, and on each estimate's day the trade's cost is paid."""
    t, n = r.shape
    held: list[float] | None = None
    daily: list[float] = []
    traded = 0.0
    counts: list[float] = []
    shares: list[float] = []
    style: FloatArray | None = None
    for s in range(start, t, hold):
        past = r[s - window : s]
        b = bench[s - window : s]
        fitted = etf_lab.moments(past, s - 1, x)
        style = etf_lab.style_weights(past, b, style)[0]
        w = etf_lab.weights(
            method,
            past,
            fitted,
            limits,
            x.risk_aversion,
            None if held is None else np.array(held),
            b,
        )
        target = [1.0 / n] * n if w is None else [float(v) for v in w]
        trade = 0.0 if held is None else sum(abs(target[i] - held[i]) for i in range(n))
        traded += trade
        counts.append(1 / sum(v * v for v in target))
        shares.append(sum(abs(target[i] - float(style[i])) for i in range(n)) / 2)
        h = list(target)
        for d in range(s, min(s + hold, t)):
            gain = sum(h[i] * float(r[d, i]) for i in range(n))
            day = gain - (cost * trade if d == s else 0.0)
            daily.append(day)
            h = [h[i] * (1 + float(r[d, i])) / (1 + gain) for i in range(n)]
        held = h
    years = (t - start) / per_year
    mean = sum(daily) / len(daily) * per_year
    vol = _std(daily) * math.sqrt(per_year)
    gap = [daily[k] - float(bench[start + k]) for k in range(len(daily))]
    return {
        "mean": mean,
        "vol": vol,
        "sharpe": mean / vol,
        "turnover": traded / years,
        "cost": cost * traded / years,
        "holdings": sum(counts) / len(counts),
        "tracking_error": _std(gap) * math.sqrt(per_year),
        "active_share": sum(shares) / len(shares),
    }


def style(r: FloatArray, bench: FloatArray) -> tuple[FloatArray, float]:
    """Sharpe's style weights by enumerating the active sets (``constrained_models.capped``) on
    the covariances written as sums, and their :math:`R^2`."""
    t, n = r.shape
    mx = [sum(float(r[k, i]) for k in range(t)) / t for i in range(n)]
    my = sum(float(v) for v in bench) / t
    x = [[float(r[k, i]) - mx[i] for i in range(n)] for k in range(t)]
    y = [float(v) - my for v in bench]
    q_mat = [[sum(x[k][i] * x[k][j] for k in range(t)) / t for j in range(n)] for i in range(n)]
    q = [sum(x[k][i] * y[k] for k in range(t)) / t for i in range(n)]
    w = cm.capped(q_mat, q, 1.0)
    rest = [y[k] - sum(w[i] * x[k][i] for i in range(n)) for k in range(t)]
    return np.array(w), 1 - sum(e * e for e in rest) / sum(v * v for v in y)


def held_returns(
    ahead: FloatArray, w: FloatArray, trade_cost: float, borrow: float
) -> tuple[list[float], list[float], bool]:
    """QB10's step (QB-D18, QB-D21), a plain loop: each day every leg moves by its return; the
    day's return is the book's move less the borrow on the short legs' value at the day's start,
    less the trade's cost on the first day; once the equity is at zero or below, that day is
    -100% and every later day 0."""
    t, n = ahead.shape
    legs = [float(v) for v in w]
    equity, ruined = 1.0, False
    out: list[float] = []
    for d in range(t):
        if ruined:
            out.append(0.0)
            continue
        start = sum(legs)
        short = sum(-v for v in legs if v < 0)
        legs = [legs[i] * (1 + float(ahead[d, i])) for i in range(n)]
        day = sum(legs) / start - 1 - borrow * short / start - (trade_cost if d == 0 else 0.0)
        equity *= 1 + day
        if not equity > 0:
            day, ruined = -1.0, True
        out.append(day)
    total = sum(legs)
    return out, [float(v) for v in w] if ruined else [v / total for v in legs], ruined
