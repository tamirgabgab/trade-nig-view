"""Golden scalar models of LK4's rolling statistics: plain loops over each window, written from the
formulas in each module's docstring, sharing no code with ``app.indicators``."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

NAN = math.nan
#: A window whose deviation is at most this did not move (the modules' ``core.FLAT``).
FLAT = 1e-12
YEAR = 365.25 * 86_400


def _log_returns(c: Sequence[float]) -> list[float]:
    return [
        math.log(c[t] / c[t - 1]) if t > 0 and c[t] > 0 and c[t - 1] > 0 else NAN
        for t in range(len(c))
    ]


def _windows(x: Sequence[float], n: int, f: Callable[[list[float]], float]) -> list[float]:
    """f of the last n values at every bar; NaN before bar n - 1 or with a NaN in the window."""
    out: list[float] = []
    for t in range(len(x)):
        w = list(x[max(t - n + 1, 0) : t + 1])
        out.append(NAN if len(w) < n or any(math.isnan(v) for v in w) else f(w))
    return out


def _mean(w: Sequence[float]) -> float:
    return math.fsum(w) / len(w)


def _power_sum(w: Sequence[float], p: int) -> float:
    mu = _mean(w)
    return math.fsum((v - mu) ** p for v in w)


def _sd(w: Sequence[float]) -> float:
    return math.sqrt(_power_sum(w, 2) / len(w))


def golden_skew(c: Sequence[float], n: int) -> list[float]:
    """The textbook adjusted form: n / ((n-1)(n-2)) * sum(((r - mean) / s)^3), s the sample
    deviation."""

    def one(w: list[float]) -> float:
        if _sd(w) <= FLAT:
            return NAN
        s = math.sqrt(_power_sum(w, 2) / (n - 1))
        return n / ((n - 1) * (n - 2)) * _power_sum(w, 3) / s**3

    return _windows(_log_returns(c), n, one)


def golden_kurtosis(c: Sequence[float], n: int) -> list[float]:
    """The textbook adjusted form (Excel KURT):
    n(n+1) / ((n-1)(n-2)(n-3)) * sum(((r - mean) / s)^4) - 3(n-1)^2 / ((n-2)(n-3))."""

    def one(w: list[float]) -> float:
        if _sd(w) <= FLAT:
            return NAN
        s = math.sqrt(_power_sum(w, 2) / (n - 1))
        a = n * (n + 1) / ((n - 1) * (n - 2) * (n - 3))
        return a * _power_sum(w, 4) / s**4 - 3 * (n - 1) ** 2 / ((n - 2) * (n - 3))

    return _windows(_log_returns(c), n, one)


def golden_autocorr(c: Sequence[float], n: int) -> dict[str, list[float]]:
    r = _log_returns(c)
    line: list[float] = []
    for t in range(len(r)):
        now = r[max(t - n + 1, 0) : t + 1]
        before = r[t - n : t] if t >= n else []
        if len(before) < n or any(math.isnan(v) for v in (*now, *before)):
            line.append(NAN)
            continue
        a, b = _mean(now), _mean(before)
        top = math.fsum((x - a) * (y - b) for x, y in zip(now, before, strict=True))
        if _sd(now) <= FLAT or _sd(before) <= FLAT:
            line.append(NAN)
            continue
        line.append(top / math.sqrt(_power_sum(now, 2) * _power_sum(before, 2)))
    band = [1.96 / math.sqrt(n) if t >= n + 1 else NAN for t in range(len(r))]
    return {"autocorr": line, "upper": band, "lower": [-b for b in band]}


def golden_vol_of_vol(c: Sequence[float], v: int, n: int) -> list[float]:
    def one(w: list[float]) -> float:
        return 100 * _sd(w) / _mean(w) if _mean(w) > FLAT else NAN

    return _windows(_windows(_log_returns(c), v, _sd), n, one)


def golden_sharpe(
    c: Sequence[float], time: Sequence[float], n: int, risk_free_pct: float
) -> list[float]:
    r = [NAN] + [
        c[t] / c[t - 1] - 1 if c[t] > 0 and c[t - 1] > 0 else NAN for t in range(1, len(c))
    ]
    out: list[float] = []
    for t in range(len(c)):
        if t < n:
            out.append(NAN)
            continue
        first = next(i for i in range(t + 1) if time[i] > time[t] - YEAR)
        first = min(first, t - 1)
        bars = (t - first) / ((time[t] - time[first]) / YEAR)
        rate = math.exp(math.log1p(risk_free_pct / 100) / bars) - 1
        w = r[t - n + 1 : t + 1]
        if any(math.isnan(v) for v in w):
            out.append(NAN)
            continue
        s = math.sqrt(_power_sum(w, 2) / (n - 1))
        excess = _mean([x - rate for x in w])
        out.append(excess / s * math.sqrt(bars) if s > FLAT else NAN)
    return out


def golden_drawdown(c: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(c)):
        peak = max(c[max(t - n + 1, 0) : t + 1])
        out.append(100 * (c[t] - peak) / peak if t >= n - 1 and peak > 0 else NAN)
    return out
