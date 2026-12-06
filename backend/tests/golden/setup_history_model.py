"""Scalar golden model of ``app.analysis.setup_history`` (DT1): one firing and one bar at a time,
straight from the module's docstring; the costs through the engine's own ``Settings.slipped`` and
``Settings.fee`` (B3), the both-bar split through the Trade plan's ``bridge_lookup``."""

from __future__ import annotations

import math
from collections.abc import Sequence
from statistics import NormalDist

import numpy as np

from app.analysis.trade_plan import RANGE_SIGMAS, TINY, bridge_lookup
from app.backtest.engine import Settings

TARGET, STOP, BOTH, NEITHER, OPEN = 0, 1, 2, 3, -1
NO_ENTRY_LAST_S = 15 * 60


def golden_eligible(
    time: Sequence[int],
    session: Sequence[int] | None,
    sigma: Sequence[float],
    calendar: tuple[Sequence[int], Sequence[int]],
) -> list[bool]:
    """``calendar``: the sessions' opens and closes (UTC s)."""
    opens, closes = calendar
    n = len(time)
    out: list[bool] = []
    for t in range(n):
        ok = t + 1 < n and math.isfinite(sigma[t]) and sigma[t] > 0
        if ok and session is not None:
            day = max(i for i in range(len(opens)) if opens[i] <= time[t + 1])
            ok = session[t + 1] == session[t] and time[t + 1] < closes[day] - NO_ENTRY_LAST_S
        out.append(ok)
    return out


def golden_play(  # noqa: PLR0912, PLR0915 - a scalar model, one step a line
    o: Sequence[float],
    hi: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    session: Sequence[int] | None,
    sigma: Sequence[float],
    bars: Sequence[int],
    k_target: float,
    k_stop: float,
    h: int,
    side: str,
    commission: float,
    slippage: float,
    half_open: Sequence[float] | None,
    half_close: Sequence[float] | None,
) -> list[dict[str, float]]:
    n = len(o)
    s = 1 if side == "long" else -1
    engine = Settings(cost=commission, slippage=slippage)
    rows: list[dict[str, float]] = []
    for f in bars:
        e = f + 1
        entry = o[e]
        up, down = k_target * sigma[f], -k_stop * sigma[f]
        last = e
        if session is not None:
            while last + 1 < n and session[last + 1] == session[e]:
                last += 1
        end = min(f + h, last) if session is not None else f + h
        complete = f + h <= n - 1 or (session is not None and last < n - 1)
        end = min(end, n - 1)

        def x(p: float) -> float:
            return s * math.log(p / entry)  # noqa: B023 - the firing's own entry

        def top(j: int) -> float:
            return x(hi[j] if s == 1 else lo[j])

        def bottom(j: int) -> float:
            return x(lo[j] if s == 1 else hi[j])

        code, x_exit, k = NEITHER if complete else OPEN, x(c[end]), end
        gap = False
        best, worst = -math.inf, math.inf
        for j in range(e, end + 1):
            ht, hs = top(j) >= up, bottom(j) <= down
            if not (ht or hs):
                best, worst = max(best, top(j)), min(worst, bottom(j))
                continue
            k = j
            oj = x(o[j])
            if j > e and oj >= up:
                code, x_exit, gap = TARGET, oj, True
            elif j > e and oj <= down:
                code, x_exit, gap = STOP, oj, True
            elif ht and hs:
                code, x_exit = BOTH, down
            elif ht:
                code, x_exit = TARGET, up
            else:
                code, x_exit = STOP, down
            break
        if code in (NEITHER, OPEN):
            best, worst = max(best, top(k)), min(worst, bottom(k))
        elif code == TARGET:
            best, worst = max(best, x_exit), min(worst, bottom(k))
        else:
            best, worst = max(best, top(k)), min(worst, x_exit)

        def money(v: float) -> float:
            return s * math.exp(s * v)

        unit = money(0.0) - money(down)

        def r(v: float) -> float:
            return (money(v) - money(0.0)) / unit  # noqa: B023 - the firing's risk

        p_up = 0.0
        if code == BOTH:
            sb = max((top(k) - bottom(k)) / RANGE_SIGMAS, TINY)
            ok = x(o[k])
            p_up = float(
                bridge_lookup(
                    np.array([(up - ok) / sb]),
                    np.array([(ok - down) / sb]),
                    np.array([(x(c[k]) - ok) / sb]),
                )[0]
            )
        h_in = h_out = 0.0
        if half_open is not None and half_close is not None:
            h_in = half_open[e]
            if code in (NEITHER, OPEN):
                h_out = half_close[k]
            elif gap:
                h_out = half_open[k]
            else:
                h_out = max(half_open[k], half_close[k])

        def net(v: float) -> float:
            e_fill = engine.slipped(entry, s, 0.0, h_in)  # noqa: B023 - this firing's fills
            x_fill = engine.slipped(entry * math.exp(s * v), -s, 0.0, h_out)  # noqa: B023
            pnl = s * (x_fill - e_fill) - engine.fee(1, e_fill) - engine.fee(1, x_fill)
            return pnl / (entry * unit)  # noqa: B023

        rows.append(
            {
                "bar": f,
                "code": code,
                "exit": k,
                "r_gross": r(x_exit),
                "r_net": net(x_exit),
                "p_up": p_up,
                "r_net_target": net(up),
                "mae": -r(worst),
                "mfe": r(best),
            }
        )
    return rows


def golden_counted(rows: list[dict[str, float]]) -> tuple[list[dict[str, float]], int]:
    kept: list[dict[str, float]] = []
    free = -1
    for row in rows:
        if row["bar"] < free:
            continue
        if row["code"] == OPEN:
            return kept, 1
        kept.append(row)
        free = int(row["exit"])
    return kept, 0


def golden_summary(rows: list[dict[str, float]], confidence: float, m: int) -> dict[str, float]:
    """The hit rate, the net break-even, the Šidák-widened Wilson interval and the verdict."""
    wins = [r["r_net"] for r in rows if r["code"] == TARGET]
    losses = [r["r_net"] for r in rows if r["code"] in (STOP, BOTH)]
    decided = len(wins) + len(losses)
    if not wins:  # what the target would have paid the stop exits
        wins_or_paid = [r["r_net_target"] for r in rows if r["code"] in (STOP, BOTH)]
    else:
        wins_or_paid = wins
    w = sum(wins_or_paid) / len(wins_or_paid) if wins_or_paid else math.nan
    lo = sum(losses) / len(losses) if losses else math.nan
    if not w > 0:
        be = math.nan
    elif not losses:
        be = 0.0
    else:
        be = abs(lo) / (w + abs(lo))
    per_test = confidence ** (1 / m)
    z = NormalDist().inv_cdf(1 - (1 - per_test) / 2)
    out = {"hit": math.nan, "lo": math.nan, "hi": math.nan, "break_even": be}
    if decided:
        p = len(wins) / decided
        centre = (p + z * z / (2 * decided)) / (1 + z * z / decided)
        half = (
            z * math.sqrt(p * (1 - p) / decided + z * z / (4 * decided**2)) / (1 + z * z / decided)
        )
        out.update(hit=p, lo=max(0.0, centre - half), hi=min(1.0, centre + half))
    nets = [r["r_net"] for r in rows]
    out["mean_net"] = sum(nets) / len(nets) if nets else math.nan
    out["mean_gross"] = sum(r["r_gross"] for r in rows) / len(rows) if rows else math.nan
    return out
