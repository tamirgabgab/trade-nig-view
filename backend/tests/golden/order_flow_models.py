"""Golden models of the order flow (E10): one trade at a time, written from the rule in
``app/data/order_flow.py``'s docstring, sharing no code with it; and the indicator's sums, one
bar at a time."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

NS = 1_000_000_000
TICK = 1e-9
NAN = math.nan
TradeRow = tuple[int, float, float, str, tuple[str, ...]]
"""(time in ns, price, size, tape, conditions)."""
QuoteRow = tuple[int, float, float]
"""(time in ns, bid, ask); 0 for a side without a quote."""
UNSEEN = (False, True)


def golden_flow(
    trades: Sequence[TradeRow],
    quotes: Sequence[QuoteRow],
    rules: Mapping[tuple[str, str], tuple[bool, bool]],
    last_price: float = NAN,
    sign: int = 0,
) -> tuple[dict[int, list[float]], float, int]:
    """(minute -> [B, S, U], the last price-setting price, the sign of the last change)."""
    minutes: dict[int, list[float]] = {}
    for t, p, size, tape, codes in trades:
        each = [rules.get((tape, c), UNSEEN) for c in codes]
        side = 0
        if all(r[0] for r in each):  # sets the price: it is classified
            quote = None
            for row in quotes:  # the last quote at or before the trade
                if row[0] > t:
                    break
                quote = row
            if quote is not None:
                _, bid, ask = quote
                if bid > 0 and ask > 0 and bid <= ask + TICK:
                    mid = (bid + ask) / 2
                    if p > mid + TICK:
                        side = 1
                    elif p < mid - TICK:
                        side = -1
            if not math.isnan(last_price) and p != last_price:
                sign = 1 if p > last_price else -1
            last_price = p
            if side == 0:
                side = sign
        if all(r[1] for r in each):  # counts in the volume
            row = minutes.setdefault(t // (60 * NS) * 60, [0.0, 0.0, 0.0])
            row[{1: 0, -1: 1, 0: 2}[side]] += size
    return minutes, last_price, sign


def golden_indicator(flow: Sequence[Sequence[float]], n: int) -> dict[str, list[float]]:
    """buy, sell (below zero), imbalance % and unclassified % over the last n bars."""
    out: dict[str, list[float]] = {"buy": [], "sell": [], "imbalance": [], "unclassified": []}
    for t in range(len(flow)):
        window = flow[max(0, t - n + 1) : t + 1]
        b = sum(row[0] for row in window)
        s = sum(row[1] for row in window)
        u = sum(row[2] for row in window)
        if t < n - 1 or any(math.isnan(v) for v in (b, s, u)):
            b = s = u = NAN
        out["buy"].append(b)
        out["sell"].append(-s)
        out["imbalance"].append(100 * (b - s) / (b + s) if b + s > 0 else NAN)
        out["unclassified"].append(100 * u / (b + s + u) if b + s + u > 0 else NAN)
    return out
