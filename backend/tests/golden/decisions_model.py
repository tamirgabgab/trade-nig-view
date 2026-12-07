"""Scalar golden models of the decision journal (DT13): a decision's fill and outcome bar by bar,
the constant, the Brier score, the reliability bins and their Wilson intervals. Plain Python, one
step a line, written from ``app.analysis.decisions``'s docstring, not from its code."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Gold:
    code: str
    known_at: int
    both: bool = False
    fill: int = -1
    price: float = math.nan
    exit: int = -1
    r: float | None = None
    exit_price: float = math.nan


def golden_outcome(  # noqa: PLR0911, PLR0912, PLR0915 - a scalar model, one step a line
    time: Sequence[int],
    opens: Sequence[int],
    closes: Sequence[int],
    o: Sequence[float],
    hi: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    session: Sequence[int] | None,
    at: int,
    side: str,
    entry: float,
    stop: float,
    target: float,
    h: int,
    immediate: bool,
    reference: float,
) -> Gold | None:
    n = len(o)
    e = -1
    for j in range(n):
        if opens[j] > at:
            e = j
            break
    if e < 0:
        return None
    end = e + h - 1
    complete = end <= n - 1
    if session is not None:
        last = e
        while last + 1 < n and session[last + 1] == session[e]:
            last += 1
        complete = complete or last < n - 1
        end = min(end, last)
    end = min(end, n - 1)
    if end < e:
        return Gold("not_filled", closes[e])
    fill, price = -1, math.nan
    if immediate:
        fill, price = e, o[e]
    else:
        below = entry < reference
        kind = ("limit" if below else "stop") if side == "long" else ("stop" if below else "limit")
        rises = (side == "long") == (kind == "stop")  # the price must rise to the entry
        for j in range(e, end + 1):
            if rises and hi[j] >= entry:
                fill, price = j, max(o[j], entry)
                break
            if not rises and lo[j] <= entry:
                fill, price = j, min(o[j], entry)
                break
    if fill < 0:
        if not complete:
            return None
        return Gold("not_filled", closes[end])
    s = 1 if side == "long" else -1
    up, down = s * math.log(target / price), s * math.log(stop / price)
    if up <= 0 or down >= 0:
        code = "target" if up <= 0 else "stop"
        return Gold(code, closes[fill], fill=fill, price=price, exit=fill)

    def x(p: float) -> float:
        return s * math.log(p / price)

    code, x_exit, k, both = "", x(c[end]), end, False
    for j in range(fill, end + 1):
        top = x(hi[j] if s == 1 else lo[j])
        if j == fill and price != o[fill]:  # a fill inside the bar: its best is the close's
            top = max(0.0, x(c[j]))
        bottom = x(lo[j] if s == 1 else hi[j])
        if top < up and bottom > down:
            continue
        k = j
        oj = x(o[j])
        if j > fill and oj >= up:
            code, x_exit = "target", oj
        elif j > fill and oj <= down:
            code, x_exit = "stop", oj
        elif top >= up and bottom <= down:
            code, x_exit, both = "stop", down, True
        elif top >= up:
            code, x_exit = "target", up
        else:
            code, x_exit = "stop", down
        break
    if code == "":
        if not complete:
            return None
        code = "neither"

    def m(v: float) -> float:
        return s * math.exp(s * v)

    r = (m(x_exit) - m(0.0)) / (m(0.0) - m(down))
    return Gold(code, closes[k], both, fill, price, k, r, price + r * (price - stop))


def golden_constants(
    times: Sequence[int], known: Sequence[int], hits: Sequence[int]
) -> list[float]:
    out: list[float] = []
    for t in times:
        w = k = 0
        for kn, hit in zip(known, hits, strict=True):
            if kn < t:
                k += 1
                w += hit
        out.append((w + 1) / (k + 2))
    return out


def golden_brier(f: Sequence[float], o: Sequence[int]) -> float:
    total = 0.0
    for fi, oi in zip(f, o, strict=True):
        total += (fi - oi) ** 2
    return total / len(f)


def golden_wilson(hits: int, n: int, z: float) -> tuple[float, float]:
    p = hits / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def golden_bins(
    f: Sequence[float], o: Sequence[int], bins: int, min_bin: int, z: float
) -> list[dict[str, float | int | None]]:
    out: list[dict[str, float | int | None]] = []
    for b in range(bins):
        fs: list[float] = []
        os_: list[int] = []
        for fi, oi in zip(f, o, strict=True):
            at = min(int(fi * bins), bins - 1)
            if at == b:
                fs.append(fi)
                os_.append(oi)
        count = len(fs)
        if count < min_bin:
            out.append({"count": count, "forecast": None, "observed": None, "low": None,
                        "high": None})  # fmt: skip
            continue
        hits = sum(os_)
        low, high = golden_wilson(hits, count, z)
        out.append({"count": count, "forecast": sum(fs) / count, "observed": hits / count,
                    "low": low, "high": high})  # fmt: skip
    return out
