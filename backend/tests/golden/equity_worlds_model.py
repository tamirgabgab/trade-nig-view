"""A scalar golden model of ES5's worlds (``app.planner.equity_worlds``), written apart from the
vectorised code: the lots from the lot engine's own golden model (``equity_lots_model``), and
plain loops for each anniversary, each lot's sale, the index leg, the cash, the savings and the
concentration; a month-by-month walk for a drawn world's levels."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any

from tests.golden.equity_lots_model import (
    GLot,
    _after,  # pyright: ignore[reportPrivateUsage]
    _on_or_before,  # pyright: ignore[reportPrivateUsage]
    golden_espp,
    golden_rsu,
    golden_sale,
    golden_settle,
)

CAPITAL = 0.25


def _contributions(
    time: Sequence[int], *, start: int, contribution: float, lookback: int, monthly: float,
    growth: float, year0: int,
) -> list[tuple[int, float]]:  # fmt: skip
    """Each month of every offering that bought: its end (the next month's first second) and
    its shekels."""
    out: list[tuple[int, float]] = []
    month = 0
    while _after(start, month + lookback) <= time[-1]:
        first = _on_or_before(time, _after(start, month))
        for j in range(lookback):
            when = _after(start, month + j)
            y = (date(1970, 1, 1) + timedelta(seconds=when)).year
            if first >= 0:
                out.append(
                    (_after(when, 1), contribution * monthly * (1.0 + growth) ** (y - year0))
                )
        month += lookback
    return out


def golden_evaluate(
    time: Sequence[int], s: Sequence[float], rate: Sequence[float], index: Sequence[float],
    index_rate: Sequence[float], *, espp: dict[str, Any] | None, rsu: dict[str, Any] | None,
    monthly: float, growth: float, year0: int, years: int, savings: float, anchor: int,
    insurance: bool = True, cpi: Sequence[float] | None = None,
) -> tuple[list[list[float]], list[list[float]]]:  # fmt: skip
    """Hold's and diversify's wealth and concentration at each anniversary of one stock's
    plans (``index`` on the stock's bars, 0 before it has a price), on every bar given (each
    anniversary reads the bars up to it)."""
    starts = [p["start"] for p in (espp, rsu) if p is not None]
    start = min(starts)
    time, s, rate = list(time), list(s), list(rate)
    lots: list[tuple[GLot, int]] = []  # (lot, sale bar)
    paid: list[tuple[int, float]] = []
    if espp is not None:
        e = dict(espp)
        sale, hold = e.pop("sale"), e.pop("hold_years")
        got, _, _ = golden_espp(time, s, rate, monthly=monthly, growth=growth, year0=year0, **e)
        lots += [(lot, golden_sale(time, lot, sale, hold)) for lot in got]
        paid = _contributions(
            time, start=e["start"], contribution=e["contribution"], lookback=e["lookback"],
            monthly=monthly, growth=growth, year0=year0,
        )  # fmt: skip
    if rsu is not None:
        u = dict(rsu)
        sale, hold = u.pop("sale"), u.pop("hold_years")
        got, _, _ = golden_rsu(time, s, **u)
        lots += [(lot, golden_sale(time, lot, sale, hold)) for lot in got]

    def level(t: int) -> float:
        j = max(_on_or_before(time, t), 0)
        return index[j] * index_rate[j]

    wealth: list[list[float]] = [[], []]
    conc: list[list[float]] = [[], []]
    for k in range(1, years + 1):
        t = _after(start, 12 * k)
        b = _on_or_before(time, t)
        other = savings * level(t) / level(anchor) if level(anchor) > 0 else savings
        for way in (0, 1):
            cash = sum(a for when, a in paid if when <= t)
            held = [(lot, sale) for lot, sale in lots if lot.bar <= b]
            cash -= sum(lot.spent for lot, _ in held)
            cut = [sale if way == 1 and 0 <= sale <= b else -1 for _, sale in held]
            rows = (
                golden_settle(
                    time[: b + 1],
                    s[: b + 1],
                    rate[: b + 1],
                    [lot for lot, _ in held],
                    cut,
                    monthly=monthly,
                    growth=growth,
                    year0=year0,
                    points=2.25,
                    insurance=insurance,
                    cpi=None if cpi is None else cpi[: b + 1],
                )
                if held
                else []
            )
            w, stock, rest = cash, 0.0, cash
            for row, j in zip(rows, cut, strict=True):
                if j < 0:
                    w += row["net"]
                    stock += row["proceeds"]
                    continue
                buy = index[j] * index_rate[j]
                if buy > 0:
                    units = row["net"] / buy
                    gross = units * index[b] * index_rate[b]
                    gain = units * (index[b] - index[j]) * index_rate[b]
                else:
                    gross, gain = row["net"], 0.0
                w += gross - CAPITAL * gain
                rest += gross
            wealth[way].append(w + other)
            total = stock + rest + other
            conc[way].append(stock / total if total > 0 else 0.0)
    return wealth, conc


def golden_drawn(
    last_close: float, growth: Sequence[float], grid: Sequence[int], days: Sequence[int]
) -> list[float]:
    """A drawn series on ``days``: the levels on the month dates ``grid`` by a running product,
    and on a day between two of them the geometric step from one to the next."""
    levels = [last_close]
    for g in growth[: len(grid) - 1]:
        levels.append(levels[-1] * g)
    out: list[float] = []
    for d in days:
        k = 0
        while k + 2 < len(grid) and grid[k + 1] <= d:
            k += 1
        share = (d - grid[k]) / (grid[k + 1] - grid[k])
        out.append(levels[k] * math.exp(share * math.log(levels[k + 1] / levels[k])))
    return out
