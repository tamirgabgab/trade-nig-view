"""Golden scalar models of LK3's classic momentum indicators: plain loops over the bars, written
from the formulas in each module's docstring (TradingView's built-ins and everget's Chandelier
Exit), sharing no code with ``app.indicators``."""

from __future__ import annotations

import math
from collections.abc import Sequence

NAN = math.nan


def _smoothed(x: Sequence[float], n: int, alpha: float) -> list[float]:
    """An exponential average seeded by the SMA of the first n finite values in a row; a NaN input
    is NaN out and the recursion starts again after it."""
    out: list[float] = []
    run, level = 0, NAN
    for t, v in enumerate(x):
        if math.isnan(v):
            run = 0
            out.append(NAN)
            continue
        run += 1
        if run < n:
            out.append(NAN)
            continue
        level = sum(x[t - n + 1 : t + 1]) / n if run == n else level + alpha * (v - level)
        out.append(level)
    return out


def _ema(x: Sequence[float], n: int) -> list[float]:
    return _smoothed(x, n, 2 / (n + 1))


def _rma(x: Sequence[float], n: int) -> list[float]:
    return _smoothed(x, n, 1 / n)


def _window(x: Sequence[float], n: int, t: int) -> list[float] | None:
    """The last n values up to t, or None before bar n - 1 or when one is NaN."""
    if t < n - 1:
        return None
    w = list(x[t - n + 1 : t + 1])
    return None if any(math.isnan(v) for v in w) else w


def _sma(x: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(x)):
        w = _window(x, n, t)
        out.append(NAN if w is None else sum(w) / n)
    return out


def _wma(x: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(x)):
        w = _window(x, n, t)
        out.append(
            NAN if w is None else sum((j + 1) * v for j, v in enumerate(w)) / (n * (n + 1) / 2)
        )
    return out


def _roc(x: Sequence[float], r: int) -> list[float]:
    return [NAN if t < r or x[t - r] == 0 else 100 * (x[t] / x[t - r] - 1) for t in range(len(x))]


def _rsi(x: Sequence[float], n: int) -> list[float]:
    change = [NAN] + [x[t] - x[t - 1] for t in range(1, len(x))]
    up = _rma([NAN if math.isnan(c) else max(c, 0.0) for c in change], n)
    down = _rma([NAN if math.isnan(c) else max(-c, 0.0) for c in change], n)
    out: list[float] = []
    for u, d in zip(up, down, strict=True):
        if math.isnan(u) or math.isnan(d):
            out.append(NAN)
        elif d == 0:
            out.append(100.0)
        elif u == 0:
            out.append(0.0)
        else:
            out.append(100 - 100 / (1 + u / d))
    return out


def golden_stoch_rsi(
    c: Sequence[float], rsi_length: int, stoch_length: int, k_smoothing: int, d_smoothing: int
) -> dict[str, list[float]]:
    """An RSI moves only with its source, so a window over which the closes stopped has no range:
    read from the closes, not from the rounding that is left in the RSI (ADR 0252)."""
    r = _rsi(c, rsi_length)
    raw: list[float] = []
    for t in range(len(c)):
        w = _window(r, stoch_length, t)
        stopped = all(c[i] == c[i - 1] for i in range(max(t - stoch_length + 2, 1), t + 1))
        if w is None or stopped or max(w) == min(w):
            raw.append(NAN)
        else:
            raw.append(100 * (r[t] - min(w)) / (max(w) - min(w)))
    k = _sma(raw, k_smoothing)
    return {"k": k, "d": _sma(k, d_smoothing)}


def golden_trix(c: Sequence[float], n: int) -> list[float]:
    log = [math.log(v) if v > 0 else NAN for v in c]
    triple = _ema(_ema(_ema(log, n), n), n)
    return [NAN] + [10_000 * (triple[t] - triple[t - 1]) for t in range(1, len(c))]


def golden_kst(
    c: Sequence[float], rocs: Sequence[int], smas: Sequence[int], signal: int
) -> dict[str, list[float]]:
    legs = [_sma(_roc(c, r), s) for r, s in zip(rocs, smas, strict=True)]
    kst = [sum((i + 1) * leg[t] for i, leg in enumerate(legs)) for t in range(len(c))]
    return {"kst": kst, "signal": _sma(kst, signal)}


def golden_coppock(c: Sequence[float], wma: int, long: int, short: int) -> list[float]:
    a, b = _roc(c, long), _roc(c, short)
    return _wma([u + v for u, v in zip(a, b, strict=True)], wma)


def golden_cmo(c: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(c)):
        if t < n:
            out.append(NAN)
            continue
        moves = [c[i] - c[i - 1] for i in range(t - n + 1, t + 1)]
        up = sum(m for m in moves if m > 0)
        down = sum(-m for m in moves if m < 0)
        out.append(NAN if up + down == 0 else 100 * (up - down) / (up + down))
    return out


def golden_ultimate(
    h: Sequence[float], lo: Sequence[float], c: Sequence[float], lengths: Sequence[int]
) -> list[float]:
    bp = [NAN] + [c[t] - min(lo[t], c[t - 1]) for t in range(1, len(c))]
    tr = [NAN] + [max(h[t], c[t - 1]) - min(lo[t], c[t - 1]) for t in range(1, len(c))]
    out: list[float] = []
    for t in range(len(c)):
        total = 0.0
        for n, weight in zip(lengths, (4, 2, 1), strict=True):
            b, r = _window(bp, n, t), _window(tr, n, t)
            if b is None or r is None or sum(r) <= 0:
                total = NAN
                break
            total += weight * sum(b) / sum(r)
        out.append(100 * total / 7)
    return out


def golden_chandelier(
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    n: int,
    mult: float,
    use_close: bool,
) -> dict[str, list[float]]:
    tr = [h[0] - lo[0]] + [
        max(h[t] - lo[t], abs(h[t] - c[t - 1]), abs(lo[t] - c[t - 1])) for t in range(1, len(c))
    ]
    atr = _rma(tr, n)
    tops, bottoms = (c, c) if use_close else (h, lo)
    size = len(c)
    out = {name: [NAN] * size for name in ("long", "short", "signals", "direction")}
    long_stop = short_stop = NAN
    direction = 1
    for t in range(size):
        if t < n - 1 or math.isnan(atr[t]):
            continue
        raw_long = max(tops[t - n + 1 : t + 1]) - mult * atr[t]
        raw_short = min(bottoms[t - n + 1 : t + 1]) + mult * atr[t]
        prev_long = raw_long if math.isnan(long_stop) else long_stop
        prev_short = raw_short if math.isnan(short_stop) else short_stop
        before_close = c[t - 1] if t > 0 else NAN
        long_stop = max(raw_long, prev_long) if before_close > prev_long else raw_long
        short_stop = min(raw_short, prev_short) if before_close < prev_short else raw_short
        before = direction
        if c[t] > prev_short:
            direction = 1
        elif c[t] < prev_long:
            direction = -1
        if direction != before:
            out["signals"][t] = float(direction)
        out["direction"][t] = float(direction)
        if direction == 1:
            out["long"][t] = long_stop
        else:
            out["short"][t] = short_stop
    return out
