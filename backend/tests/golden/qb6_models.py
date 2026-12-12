r"""Golden models of QB6's indicators (ADR 0150): independent scalar loops, written from the
formulas in each module's docstring (TradingView's Pine where it has the indicator), sharing no
code with ``app.indicators``. ``NaN`` = Pine ``na``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

NAN = math.nan
DAY = 86_400


def _rma_from_first(x: Sequence[float], n: int) -> list[float]:
    """Pine ``ta.rma`` of a series that starts with ``na``: the SMA of the first ``n`` values,
    then ``y += (x - y) / n``."""
    out: list[float] = []
    seen: list[float] = []
    level = NAN
    for value in x:
        if math.isnan(value):
            out.append(NAN)
            continue
        if len(seen) < n:
            seen.append(value)
            if len(seen) == n:
                level = sum(seen) / n
            out.append(level if len(seen) == n else NAN)
            continue
        level = level + (value - level) / n
        out.append(level)
    return out


def _ema_seeded(x: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    level = NAN
    for t, value in enumerate(x):
        if t < n - 1:
            out.append(NAN)
            continue
        level = sum(x[:n]) / n if t == n - 1 else level + 2 / (n + 1) * (value - level)
        out.append(level)
    return out


def _tr(h: Sequence[float], lo: Sequence[float], c: Sequence[float], t: int) -> float:
    if t == 0:
        return h[0] - lo[0]
    return max(h[t] - lo[t], abs(h[t] - c[t - 1]), abs(lo[t] - c[t - 1]))


def golden_dmi(
    h: Sequence[float], lo: Sequence[float], c: Sequence[float], n: int, m: int
) -> dict[str, list[float]]:
    """Pine ``ta.dmi(n, m)``: ``ta.tr`` (na on bar 0), RMA, ``fixnan`` on the DIs."""
    plus_dm, minus_dm, tr = [NAN], [NAN], [NAN]
    for t in range(1, len(c)):
        up, down = h[t] - h[t - 1], lo[t - 1] - lo[t]
        plus_dm.append(up if up > down and up > 0 else 0.0)
        minus_dm.append(down if down > up and down > 0 else 0.0)
        tr.append(_tr(h, lo, c, t))
    atr = _rma_from_first(tr, n)
    sp, sm = _rma_from_first(plus_dm, n), _rma_from_first(minus_dm, n)
    plus: list[float] = []
    minus: list[float] = []
    last_p = last_m = NAN
    for t in range(len(c)):
        if not math.isnan(atr[t]) and atr[t] > 0:
            last_p, last_m = 100 * sp[t] / atr[t], 100 * sm[t] / atr[t]
        plus.append(last_p)  # fixnan: the last value where the average true range is 0
        minus.append(last_m)
    dx: list[float] = []
    for p, q in zip(plus, minus, strict=True):
        total = p + q
        dx.append(abs(p - q) / (1.0 if total == 0 else total))
    adx = [100 * v for v in _rma_from_first(dx, m)]
    return {"adx": adx, "plus_di": plus, "minus_di": minus}


def golden_supertrend(
    src: Sequence[float],
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    n: int,
    k: float,
) -> dict[str, list[float]]:
    """Pine ``ta.supertrend(k, n)`` line by line (``nz`` = 0 before the first band)."""
    tr = [_tr(h, lo, c, t) for t in range(len(c))]
    atr = _rma_from_first(tr, n)
    lower_prev = upper_prev = NAN
    st_prev = NAN
    up: list[float] = []
    down: list[float] = []
    for t in range(len(c)):
        if math.isnan(atr[t]):
            up.append(NAN)
            down.append(NAN)
            continue
        lower, upper = src[t] - k * atr[t], src[t] + k * atr[t]
        pl = 0.0 if math.isnan(lower_prev) else lower_prev
        pu = 0.0 if math.isnan(upper_prev) else upper_prev
        before = c[t - 1] if t > 0 else NAN
        lower = lower if lower > pl or before < pl else pl
        upper = upper if upper < pu or before > pu else pu
        if t == 0 or math.isnan(atr[t - 1]):
            direction = 1
        elif st_prev == pu:
            direction = -1 if c[t] > upper else 1
        else:
            direction = 1 if c[t] < lower else -1
        st = lower if direction == -1 else upper
        up.append(st if direction == -1 else NAN)
        down.append(st if direction == 1 else NAN)
        lower_prev, upper_prev, st_prev = lower, upper, st
    return {"up": up, "down": down}


def golden_keltner(
    x: Sequence[float],
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    n: int,
    mult: float,
    atr_n: int,
    bb_n: int,
    bb_mult: float,
) -> dict[str, list[float]]:
    """EMA basis, ATR bands, the squeeze against SMA +- population sigma."""
    basis = _ema_seeded(x, n)
    atr = _rma_from_first([_tr(h, lo, c, t) for t in range(len(c))], atr_n)
    upper = [b + mult * a for b, a in zip(basis, atr, strict=True)]
    lower = [b - mult * a for b, a in zip(basis, atr, strict=True)]
    squeeze: list[float] = []
    for t in range(len(x)):
        if t < bb_n - 1 or math.isnan(upper[t]):
            squeeze.append(NAN)
            continue
        window = x[t - bb_n + 1 : t + 1]
        mean = sum(window) / bb_n
        sigma = math.sqrt(sum((v - mean) ** 2 for v in window) / bb_n)
        inside = mean + bb_mult * sigma < upper[t] and mean - bb_mult * sigma > lower[t]
        squeeze.append(1.0 if inside else 0.0)
    return {"upper": upper, "basis": basis, "lower": lower, "squeeze": squeeze}


def golden_momentum(c: Sequence[float], n: int, s: int) -> list[float]:
    out: list[float] = []
    for t in range(len(c)):
        if t < max(n, s) or c[t - s] <= 0 or c[t - n] <= 0:
            out.append(NAN)
        else:
            out.append(c[t - s] / c[t - n] - 1)
    return out


def golden_high_52w(c: Sequence[float], x: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(c)):
        if t < n - 1:
            out.append(NAN)
            continue
        peak = max(x[t - n + 1 : t + 1])
        out.append(c[t] / peak if peak > 0 else NAN)
    return out


def wall_slot(epoch: int, zone: str) -> int:
    """Seconds since local midnight of a bar's open in ``zone``."""
    local = datetime.fromtimestamp(epoch, UTC).astimezone(ZoneInfo(zone))
    return local.hour * 3600 + local.minute * 60 + local.second


def golden_rvol(volume: Sequence[float], slots: Sequence[int], n: int) -> list[float]:
    """Each bar over the mean of the last ``n`` earlier bars with the same slot."""
    out: list[float] = []
    for t in range(len(volume)):
        earlier = [volume[i] for i in range(t) if slots[i] == slots[t]][-n:]
        if len(earlier) < n:
            out.append(NAN)
            continue
        base = sum(earlier) / n
        out.append(volume[t] / base if base > 0 else NAN)
    return out


def golden_avwap(
    price: Sequence[float],
    volume: Sequence[float],
    times: Sequence[int],
    sessions: Sequence[int] | None,
    anchor: int,
) -> list[float]:
    """The anchor's bar by a linear scan (``avwap``'s rules), then running sums."""
    start = None
    if anchor > 0 and times:
        for i, time in enumerate(times):
            if sessions is None:
                hit = time // DAY >= anchor // DAY
                too_early = anchor // DAY < times[0] // DAY
            elif anchor % DAY == 0:
                hit = sessions[i] >= anchor // DAY
                too_early = anchor // DAY < sessions[0]
            else:
                hit = time >= anchor
                too_early = anchor < times[0]
            if too_early:
                break
            if hit:
                start = i
                break
    out: list[float] = []
    pv = vol = 0.0
    for i in range(len(price)):
        if start is None or i < start:
            out.append(NAN)
            continue
        pv += price[i] * volume[i]
        vol += volume[i]
        out.append(pv / vol if vol > 0 else NAN)
    return out


def _log_returns(p: Sequence[float]) -> list[float]:
    out = [NAN]
    for t in range(1, len(p)):
        ok = p[t] > 0 and p[t - 1] > 0  # False for NaN
        out.append(math.log(p[t] / p[t - 1]) if ok else NAN)
    return out


def golden_beta_corr(
    p: Sequence[float], b: Sequence[float], w: int
) -> tuple[list[float], list[float]]:
    """Rolling beta and correlation of log returns over ``w`` bars (NaN with a gap)."""
    y, m = _log_returns(p), _log_returns(b)
    betas: list[float] = []
    corrs: list[float] = []
    for t in range(len(p)):
        wy, wm = y[max(t - w + 1, 0) : t + 1], m[max(t - w + 1, 0) : t + 1]
        if t < w - 1 or any(math.isnan(v) for v in (*wy, *wm)):
            betas.append(NAN)
            corrs.append(NAN)
            continue
        my, mm = sum(wy) / w, sum(wm) / w
        sxy = sum((a - my) * (c - mm) for a, c in zip(wy, wm, strict=True))
        sxx = sum((c - mm) ** 2 for c in wm)
        syy = sum((a - my) ** 2 for a in wy)
        moved_m = sxx > 1e-18 * sum(c * c for c in wm)
        moved_y = syy > 1e-18 * sum(a * a for a in wy)
        betas.append(sxy / sxx if moved_m else NAN)
        corrs.append(
            max(-1.0, min(1.0, sxy / math.sqrt(sxx * syy))) if moved_m and moved_y else NAN
        )
    return betas, corrs


def golden_rs(p: Sequence[float], b: Sequence[float], w: int) -> tuple[list[float], list[float]]:
    """The ratio, and the least-squares trend of its log over ``w`` bars (``e^{b(w-1)} - 1``)."""
    ratio = [pi / bi if pi > 0 and bi > 0 else NAN for pi, bi in zip(p, b, strict=True)]
    slope: list[float] = []
    centre = (w - 1) / 2
    denominator = sum((k - centre) ** 2 for k in range(w))
    for t in range(len(p)):
        window = ratio[max(t - w + 1, 0) : t + 1]
        if t < w - 1 or any(math.isnan(v) for v in window):
            slope.append(NAN)
            continue
        bt = sum((k - centre) * math.log(v) for k, v in enumerate(window)) / denominator
        slope.append(math.expm1(bt * (w - 1)))
    return ratio, slope


def golden_align(
    times: Sequence[int], other_times: Sequence[int], other: Sequence[float]
) -> list[float]:
    by_time = dict(zip(other_times, other, strict=True))
    return [by_time.get(t, NAN) for t in times]
