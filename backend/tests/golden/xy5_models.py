"""Golden scalar models of XY5's and XY6's indicators (ADR 0176): plain loops over the bars, written
from the formulas in each module's docstring (Pine's ``ta.sar`` line by line for the SAR), sharing
no code with ``app.indicators``."""

from __future__ import annotations

import math
from collections.abc import Sequence

NAN = math.nan


def _window_mid(h: Sequence[float], lo: Sequence[float], t: int, n: int) -> float:
    if t < n - 1:
        return NAN
    return (max(h[t - n + 1 : t + 1]) + min(lo[t - n + 1 : t + 1])) / 2


def golden_ichimoku(
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    conversion: int,
    base: int,
    span_b: int,
    displacement: int,
) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {k: [] for k in ("tenkan", "kijun", "span_a", "span_b")}
    for t in range(len(c)):
        tenkan = _window_mid(h, lo, t, conversion)
        kijun = _window_mid(h, lo, t, base)
        out["tenkan"].append(tenkan)
        out["kijun"].append(kijun)
        out["span_a"].append((tenkan + kijun) / 2)
        out["span_b"].append(_window_mid(h, lo, t, span_b))
    d = displacement - 1
    for name in ("a", "b"):
        span = out[f"span_{name}"]
        out[f"cloud_{name}"] = [span[t - d] if t >= d else NAN for t in range(len(c))]
    out["chikou"] = list(c)
    return out


def golden_psar(  # noqa: PLR0912 - Pine's branches, one for one
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    start: float,
    inc: float,
    cap: float,
) -> list[float]:
    """Pine's reference ``pine_sar`` (the ``ta.sar`` page), transcribed."""
    out = [NAN] * len(c)
    result = max_min = acceleration = NAN
    is_below = False
    for bar in range(1, len(c)):
        is_first_trend_bar = False
        if bar == 1:
            if c[1] > c[0]:
                is_below, max_min, result = True, h[1], lo[0]
            else:
                is_below, max_min, result = False, lo[1], h[0]
            is_first_trend_bar = True
            acceleration = start
        result = result + acceleration * (max_min - result)
        if is_below:
            if result > lo[bar]:
                is_first_trend_bar, is_below = True, False
                result = max(h[bar], max_min)
                max_min, acceleration = lo[bar], start
        elif result < h[bar]:
            is_first_trend_bar, is_below = True, True
            result = min(lo[bar], max_min)
            max_min, acceleration = h[bar], start
        if not is_first_trend_bar:
            if is_below:
                if h[bar] > max_min:
                    max_min = h[bar]
                    acceleration = min(acceleration + inc, cap)
            elif lo[bar] < max_min:
                max_min = lo[bar]
                acceleration = min(acceleration + inc, cap)
        if is_below:
            result = min(result, lo[bar - 1])
            if bar > 1:
                result = min(result, lo[bar - 2])
        else:
            result = max(result, h[bar - 1])
            if bar > 1:
                result = max(result, h[bar - 2])
        out[bar] = result
    return out


def golden_aroon(h: Sequence[float], lo: Sequence[float], n: int) -> dict[str, list[float]]:
    up: list[float] = []
    down: list[float] = []
    for t in range(len(h)):
        if t < n:
            up.append(NAN)
            down.append(NAN)
            continue
        hi_ago = lo_ago = 0
        for k in range(n + 1):  # newest first: a tie keeps the newer bar
            if h[t - k] > h[t - hi_ago]:
                hi_ago = k
            if lo[t - k] < lo[t - lo_ago]:
                lo_ago = k
        up.append(100 * (n - hi_ago) / n)
        down.append(100 * (n - lo_ago) / n)
    return {"up": up, "down": down}


def golden_cci(x: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(x)):
        if t < n - 1:
            out.append(NAN)
            continue
        window = x[t - n + 1 : t + 1]
        mean = sum(window) / n
        md = sum(abs(v - mean) for v in window) / n
        out.append(NAN if md <= 1e-12 * abs(mean) else (x[t] - mean) / (0.015 * md))
    return out


def golden_mfi(
    h: Sequence[float], lo: Sequence[float], c: Sequence[float], v: Sequence[float], n: int
) -> list[float]:
    p = [(h[i] + lo[i] + c[i]) / 3 for i in range(len(c))]
    out: list[float] = []
    for t in range(len(c)):
        if t < n:
            out.append(NAN)
            continue
        pos = neg = 0.0
        for i in range(t - n + 1, t + 1):
            if p[i] > p[i - 1]:
                pos += p[i] * v[i]
            elif p[i] < p[i - 1]:
                neg += p[i] * v[i]
        if math.isnan(pos) or math.isnan(neg) or pos == neg == 0:
            out.append(NAN)
        elif neg == 0:
            out.append(100.0)
        else:
            out.append(100 - 100 / (1 + pos / neg))
    return out


def golden_willr(
    h: Sequence[float], lo: Sequence[float], x: Sequence[float], n: int
) -> list[float]:
    out: list[float] = []
    for t in range(len(x)):
        if t < n - 1:
            out.append(NAN)
            continue
        hh, ll = max(h[t - n + 1 : t + 1]), min(lo[t - n + 1 : t + 1])
        out.append(NAN if hh == ll else 100 * (x[t] - hh) / (hh - ll))
    return out


def golden_roc(x: Sequence[float], n: int) -> list[float]:
    """TradingView's form, :math:`100 (x_t - x_{t-n}) / x_{t-n}`."""
    return [
        NAN if t < n or x[t - n] == 0 else 100 * (x[t] - x[t - n]) / x[t - n] for t in range(len(x))
    ]
