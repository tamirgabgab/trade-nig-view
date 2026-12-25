"""The trend portfolio kept by hand (BT2): scalar loops, one day after another, the worth after a
rebalance found by bisection. It shares no code with ``app.backtest.trend_portfolio``."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import UTC, datetime

DAY = 86_400
YEAR = 365.25 * DAY


def ends_period(before: int, after: int, rhythm: str) -> bool:
    """Whether the day ``before`` is its period's last trading day (``after``: the next one)."""
    a, b = (datetime.fromtimestamp(t, UTC).date() for t in (before, after))
    if rhythm == "day":
        return True
    if rhythm in ("week", "two_weeks"):
        # Mondays since 1969-12-29 (the Monday of 1970's first week).
        weeks = [(d.toordinal() - 719_160) // 7 for d in (a, b)]
        n = 1 if rhythm == "week" else 2
        return weeks[0] // n != weeks[1] // n
    if rhythm == "month":
        return (a.year, a.month) != (b.year, b.month)
    return (a.year, (a.month - 1) // 3) != (b.year, (b.month - 1) // 3)


def shares(
    closes: Sequence[Sequence[float]], times: Sequence[int], t: int, sets: Sequence[int],
    rate: float, ready: int = 252, vol: int = 63,
) -> list[float]:  # fmt: skip
    """Each symbol's share decided at close ``t``; ``closes[i][t]`` NaN before its first bar."""
    back = max(ready, vol, *sets)
    inverse: list[float] = []
    score: list[float] = []
    for c in closes:
        if t - back < 0 or math.isnan(c[t - back]):
            inverse.append(0.0)
            score.append(0.0)
            continue
        r = [c[k] / c[k - 1] - 1 for k in range(t - vol + 1, t + 1)]
        mean = sum(r) / vol
        sd = math.sqrt(sum((x - mean) ** 2 for x in r) / vol)
        inverse.append(1 / sd if sd > 1e-12 else 0.0)
        yes = 0
        for n in sets:
            cash = (1 + rate) ** ((times[t] - times[t - n]) / YEAR)
            yes += c[t] / c[t - n] > cash
        score.append(yes / len(sets))
    total = sum(inverse)
    return [b / total * s if total > 0 else 0.0 for b, s in zip(inverse, score, strict=True)]


def run(  # noqa: PLR0912, PLR0915 - one account kept in one loop
    opens: Sequence[Sequence[float]], closes: Sequence[Sequence[float]], times: Sequence[int],
    start: int, end: int, sets: Sequence[int], rhythm: str, rate: float, cost: float, slip: float,
    capital: float, late: int = 0, sells_only: Sequence[int] = (),
) -> tuple[list[float], list[float]]:  # fmt: skip
    """(equity, realised) of bars ``start`` to ``end``: a decision at the close of a period's last
    day trades at the next open (``late`` bars later); the first decision is the close before
    ``start``; the last close sells everything. A decision at a day of ``sells_only`` buys
    nothing (BT4)."""
    n = len(closes)
    units, paid = [0.0] * n, [0.0] * n  # paid: what the units held cost, fees and all
    cash = capital
    waiting: dict[int, list[float]] = {start: shares(closes, times, start - 1, sets, rate)}
    selling = {start} if start - 1 in sells_only else set[int]()  # the opens that only sell
    equity: list[float] = []
    realised: list[float] = []
    for t in range(start, end):
        got = 0.0
        if t in waiting:
            want = waiting.pop(t)
            now = [u * o[t] if u else 0.0 for u, o in zip(units, opens, strict=True)]
            worth = cash + sum(now)

            def left(
                after: float, now: list[float] = now, want: list[float] = want, held: float = cash,
                sells: bool = t in selling,
            ) -> float:  # fmt: skip
                """The cash after buying and selling up to ``want`` of ``after``, less its part."""
                if sells:  # the worth it makes less the worth it aims at
                    kept = [min(w * after, x) for w, x in zip(want, now, strict=True)]
                    income = sum(x - k for x, k in zip(now, kept, strict=True))
                    return held + income * (1 - slip) * (1 - cost) + sum(kept) - after
                money = held
                for i in range(n):
                    move = want[i] * after - now[i]
                    if move > 0:
                        money -= move * (1 + slip) * (1 + cost)
                    else:
                        money += -move * (1 - slip) * (1 - cost)
                return money - (1 - sum(want)) * after

            lo, hi = 0.0, worth * 1.01
            for _ in range(200):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if left(mid) > 0 else (lo, mid)
            for i in range(n):
                move = want[i] * lo - now[i]
                if t in selling:
                    move = min(move, 0.0)
                if move == 0 and not units[i]:
                    continue
                q = move / opens[i][t]
                if q > 0:
                    spent = q * opens[i][t] * (1 + slip) * (1 + cost)
                    units[i] += q
                    paid[i] += spent
                    cash -= spent
                elif q < 0:
                    income = -q * opens[i][t] * (1 - slip) * (1 - cost)
                    part = paid[i] * -q / units[i]
                    got += income - part
                    paid[i] -= part
                    units[i] += q
                    cash += income
        interest = cash * ((1 + rate) ** ((times[t] - times[t - 1]) / YEAR) - 1)
        cash += interest
        got += interest
        if t == end - 1:
            for i in range(n):
                if units[i]:
                    income = units[i] * closes[i][t] * (1 - slip) * (1 - cost)
                    got += income - paid[i]
                    cash += income
                    units[i] = 0.0
        equity.append(cash + sum(u * c[t] for u, c in zip(units, closes, strict=True) if u))
        realised.append(got)
        decided = t + 1 < len(times) and ends_period(times[t], times[t + 1], rhythm)
        if decided and t + 1 + late < end:
            waiting[t + 1 + late] = shares(closes, times, t, sets, rate)
            if t in sells_only:
                selling.add(t + 1 + late)
    return equity, realised
