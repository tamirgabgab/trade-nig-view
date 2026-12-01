"""Golden scalar models of the auctions (E7): the official price of a day, where each bar meets a
session's auction, and the Auction Volume indicator. Plain loops over dates and lists, a route of
their own (no searchsorted, no period keys)."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any, cast

NAN = math.nan
EPOCH = date(1970, 1, 1)


def golden_official(
    entries: Sequence[Mapping[str, Any]], venue: str, price_code: str, print_code: str
) -> tuple[float, float]:
    """The listing venue's official price (else its print's) and its print's size."""
    price = size = NAN
    print_price = NAN
    for e in entries:
        if e.get("x") != venue:
            continue
        raw: object = e.get("c")
        codes: list[object] = list(cast("list[object]", raw)) if isinstance(raw, list) else [raw]
        if price_code in codes:
            price = float(e["p"])
        if print_code in codes:
            print_price = float(e["p"])
            size = float(e["s"]) if e.get("s") else NAN
    if math.isnan(price):
        price = print_price
    return (price if price > 0 else NAN), size


def golden_ends(
    times: Sequence[int],
    interval: str,
    sessions: Sequence[tuple[int, int, int]],
    seconds: int = 0,
) -> list[tuple[int, int]]:
    """(the session day each bar opens at, the one it closes at; -1: none). ``sessions``: (day,
    open, close) of every session, UTC; ``interval``: 'intraday' (bars of ``seconds``), '1D',
    '1W' or '1M'."""
    out: list[tuple[int, int]] = []
    for t in times:
        if interval == "intraday":
            o = c = -1
            for day, opened, closed in sessions:
                if opened <= t < closed:
                    o = day if t == opened else -1
                    c = day if t + seconds >= closed else -1
            out.append((o, c))
            continue
        bar = EPOCH + timedelta(days=t // 86_400)
        mine = [
            day
            for day, _, _ in sessions
            if _same_period(bar, EPOCH + timedelta(days=day), interval)
        ]
        out.append((mine[0], mine[-1]) if mine else (-1, -1))
    return out


def _same_period(bar: date, day: date, interval: str) -> bool:
    if interval == "1D":
        return bar == day
    if interval == "1W":
        return bar.isocalendar()[:2] == day.isocalendar()[:2]
    return (bar.year, bar.month) == (day.year, day.month)


def golden_share(
    open_size: Sequence[float], close_size: Sequence[float], volume: Sequence[float]
) -> dict[str, list[float]]:
    """The opening and closing auctions' share of each day's volume, in percent."""
    out: dict[str, list[float]] = {"open": [], "close": []}
    for o, c, v in zip(open_size, close_size, volume, strict=True):
        out["open"].append(100 * o / v if v > 0 else NAN)
        out["close"].append(100 * c / v if v > 0 else NAN)
    return out


def utc(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> int:
    return int(datetime(year, month, day, hour, minute, tzinfo=UTC).timestamp())
