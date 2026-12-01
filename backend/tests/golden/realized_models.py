"""Golden models of the realized variance and its HAR-RV forecast (E6): scalar loops written from
the definitions in ``app/analysis/realized.py``'s docstring, sharing no code with it. The
regression is solved from its normal equations on centred columns, by Gaussian elimination: a
different route from the DUT's least squares to the same fit.

Also the 5m bars the tests run on (``five_minute_bars``): synthetic, on a real exchange calendar.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence

import numpy as np

from app.models.bars import BarFrame

NAN = math.nan
STEP = 300
FLOOR = 1e-12
LAGS = (1, 5, 22)
REFIT = 20
MIN_TRAIN = 60
MIN_INDEPENDENT = 30


def golden_daily_rv(
    time: Sequence[int],
    open_: Sequence[float],
    close: Sequence[float],
    session: Sequence[int],
    days: Sequence[int],
    calendar: tuple[Sequence[int], Sequence[int], Sequence[int]],
) -> list[float]:
    """:math:`RV_d` per entry of ``days``, one session of the calendar at a time."""
    cal_days, opens, closes = calendar
    row = {int(d): k for k, d in enumerate(cal_days)}
    rv: dict[int, float] = {}
    closed: dict[int, float] = {}  # calendar row -> the close of its closing bar
    for d in sorted({int(s) for s in session}):
        if d not in row:
            continue
        k = row[d]
        start, end = int(opens[k]), int(closes[k])
        bars = [i for i in range(len(time)) if int(session[i]) == d and start <= int(time[i]) < end]
        if not bars:
            continue
        slots = (end - start) // STEP
        last_in_place = int(time[bars[-1]]) >= end - 2 * STEP
        if last_in_place:
            closed[k] = close[bars[-1]]
        complete = (
            len(bars) >= math.ceil(0.9 * slots)
            and int(time[bars[0]]) < start + 2 * STEP
            and last_in_place
        )
        if not complete or k - 1 not in closed:
            continue
        total = math.log(open_[bars[0]] / closed[k - 1]) ** 2
        total += math.log(close[bars[0]] / open_[bars[0]]) ** 2
        for a, b in itertools.pairwise(bars):
            total += math.log(close[b] / close[a]) ** 2
        rv[d] = total
    return [rv.get(int(d), NAN) for d in days]


def golden_known(x: Sequence[float]) -> list[float]:
    out = list(x)
    for i in range(1, len(x)):
        if not math.isfinite(x[i]):
            out[i] = x[i - 1]
    return out


def _mean(x: Sequence[float], first: int, last: int) -> float:
    """Mean of x[first..last] (NaN outside the data or with a NaN inside)."""
    if first < 0 or last >= len(x):
        return NAN
    total = 0.0
    for i in range(first, last + 1):
        if not math.isfinite(x[i]):
            return NAN
        total += x[i]
    return total / (last - first + 1)


def golden_sigma_window(rv: Sequence[float], m: int) -> list[float]:
    out: list[float] = []
    for t in range(len(rv)):
        v = _mean(rv, t - m + 1, t)
        out.append(math.sqrt(v) if math.isfinite(v) else NAN)
    return out


def _log(v: float) -> float:
    return math.log(max(v, FLOOR)) if math.isfinite(v) else NAN


def golden_features(rv: Sequence[float], t: int) -> list[float]:
    return [_log(_mean(rv, t - m + 1, t)) for m in LAGS]


def golden_target(rv: Sequence[float], t: int, h: int) -> float:
    return _log(_mean(rv, t + 1, t + h))


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting."""
    n = len(b)
    m = [[*row, rhs] for row, rhs in zip(a, b, strict=True)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(col + 1, n):
            f = m[r][col] / m[col][col]
            for c in range(col, n + 1):
                m[r][c] -= f * m[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))) / m[r][r]
    return x


def golden_fit(
    rv: Sequence[float], h: int, origin: int
) -> tuple[float, list[float], list[float]] | None:
    """(intercept, slopes, residuals) on the rows s with s + h <= origin."""
    rows: list[tuple[list[float], float]] = []
    for s in range(max(0, origin - h + 1)):
        x, y = golden_features(rv, s), golden_target(rv, s, h)
        if all(math.isfinite(v) for v in (*x, y)):
            rows.append((x, y))
    if len(rows) < max(MIN_TRAIN, MIN_INDEPENDENT * h):
        return None
    k = len(LAGS)
    mx = [math.fsum(x[j] for x, _ in rows) / len(rows) for j in range(k)]
    my = math.fsum(y for _, y in rows) / len(rows)
    a = [
        [math.fsum((x[i] - mx[i]) * (x[j] - mx[j]) for x, _ in rows) for j in range(k)]
        for i in range(k)
    ]
    b = [math.fsum((x[i] - mx[i]) * (y - my) for x, y in rows) for i in range(k)]
    slopes = _solve(a, b)
    intercept = my - sum(s * m for s, m in zip(slopes, mx, strict=True))
    resid = [y - intercept - sum(s * v for s, v in zip(slopes, x, strict=True)) for x, y in rows]
    return intercept, slopes, resid


def golden_har_series(rv: Sequence[float], h: int) -> list[float]:
    """The walk-forward forecast of the mean variance of the next h bars, refitted every
    ``REFIT`` bars."""
    out = [NAN] * len(rv)
    for t in range(0, len(rv), REFIT):
        fit = golden_fit(rv, h, t)
        if fit is None:
            continue
        intercept, slopes, resid = fit
        smear = math.fsum(math.exp(e) for e in resid) / len(resid)
        for s in range(t, min(t + REFIT, len(rv))):
            x = golden_features(rv, s)
            if all(math.isfinite(v) for v in x):
                y = intercept + sum(b * v for b, v in zip(slopes, x, strict=True))
                out[s] = math.exp(y) * smear
    return out


def golden_qlike(realised: Sequence[float], forecast: Sequence[float]) -> float:
    total = 0.0
    for y, f in zip(realised, forecast, strict=True):
        total += y / f - math.log(y / f) - 1
    return total / len(realised)


# --- the 5m bars of the tests -------------------------------------------------------------------


def five_minute_bars(
    calendar: tuple[np.ndarray, np.ndarray, np.ndarray],
    first: int,
    count: int,
    seed: int,
    *,
    drop: float = 0.0,
) -> BarFrame:
    """Synthetic regular 5m bars of ``count`` sessions from calendar row ``first``: a random walk
    whose daily volatility clusters (an AR(1) in logs), with an overnight gap, half days as the
    calendar has them, and a share ``drop`` of the bars missing at random."""
    rng = np.random.default_rng(seed)
    days, opens, closes = calendar
    time: list[int] = []
    open_: list[float] = []
    close: list[float] = []
    session: list[int] = []
    price, level = 100.0, 0.0
    for k in range(first, first + count):
        level = 0.95 * level + 0.25 * float(rng.normal())
        sigma = 0.012 * math.exp(level)
        slots = int(closes[k] - opens[k]) // STEP
        price *= math.exp(float(rng.normal(0, 0.4 * sigma)))
        for j in range(slots):
            o = price
            price = o * math.exp(float(rng.normal(0, sigma / math.sqrt(78))))
            if rng.random() < drop:
                continue
            time.append(int(opens[k]) + STEP * j)
            open_.append(o)
            close.append(price)
            session.append(int(days[k]))
    c = np.array(close)
    o = np.array(open_)
    frame = BarFrame.from_columns(
        time, o, np.maximum(o, c), np.minimum(o, c), c, volume=np.full(len(c), 1000.0)
    )
    return frame.with_session(np.array(session, dtype=np.int64))


def daily_from(five: BarFrame) -> BarFrame:
    """The daily bars of ``five`` (one per session, at 00:00 UTC of its day)."""
    assert five.session is not None
    first = np.flatnonzero(np.concatenate(([True], five.session[1:] != five.session[:-1])))
    last = np.concatenate((first[1:], [len(five)])) - 1
    return BarFrame.from_columns(
        five.session[first] * 86_400,
        five.open[first],
        np.maximum.reduceat(five.high, first),
        np.minimum.reduceat(five.low, first),
        five.close[last],
        volume=np.add.reduceat(five.volume, first),
    )
