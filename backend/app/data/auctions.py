r"""The opening and closing auctions of US stocks and ETFs (E7, ADR 0077).

**A day's auctions** (Alpaca's ``/v2/stocks/auctions``) list every venue's prints of the opening
and of the closing auction, each with its venue, condition, price and size. The **official** open
and close are the listing exchange's, what a market-on-open or market-on-close order gets: its
official price (condition ``Q`` at the open, ``M`` at the close) or, without one, its auction print
(``O``, ``6``); the size is the print's. The listing exchange is the universe's ``exchange``.
``scripts/alpaca_auctions_probe.py`` checks the rule against Yahoo's and Alpaca's daily open and
close on the user's machine. Prices come at their day's shares: they are divided by the later
splits' factor :math:`F_d` and the sizes multiplied by it, as the bars are.

**Where a bar meets them** (``ends``): a daily or longer bar opens at its first session's opening
auction and closes at its last session's closing auction. An intraday bar opens at one when it
starts at its session's open, and closes at one when it ends at its session's close (the NYSE
calendar, half days included); any other bar meets none.

**What a bar carries** (``place``, ``BarFrame.auction``): for each bar the official open's price
and size where it opens a session, and the official close's where it closes one; ``NaN`` where it
does not or the day is not stored. The sizes are given on daily bars only (the auction volume
indicator's): a longer bar spans several auctions, an intraday bar a part of the day's volume.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast

import numpy as np

from app.data.resample import period_keys
from app.data.trading_calendar import calendar_for, nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

#: Alpaca's code of each listing exchange the universe names.
VENUES = {"NYSE": "N", "NASDAQ": "Q", "NYSE Arca": "P", "NYSE American": "A", "Cboe BZX": "Z"}
OPEN_OFFICIAL, OPEN_PRINT = "Q", "O"
CLOSE_OFFICIAL, CLOSE_PRINT = "M", "6"
OPEN_PRICE, OPEN_SIZE, CLOSE_PRICE, CLOSE_SIZE = range(4)  # BarFrame.auction's columns


def has_auctions(info: SymbolInfo) -> bool:
    """A US stock or ETF on a listing exchange whose auctions are known here."""
    return (
        info.type in {"stock", "etf"} and calendar_for(info) == "nyse" and info.exchange in VENUES
    )


@dataclass(frozen=True, slots=True)
class DayAuction:
    """A session's official opening and closing auction (``NaN``: none)."""

    day: int  # UTC day number of the session
    open_price: float
    open_size: float
    close_price: float
    close_size: float

    def scaled(self, factor: float) -> DayAuction:
        """At today's shares: the prices divided by the later splits' factor, the sizes times it."""
        return DayAuction(
            self.day,
            self.open_price / factor,
            self.open_size * factor,
            self.close_price / factor,
            self.close_size * factor,
        )


def _codes(entry: Mapping[str, Any]) -> set[str]:
    c: object = entry.get("c")
    return {str(x) for x in cast("list[object]", c)} if isinstance(c, list) else {str(c)}


def official(
    entries: Sequence[Mapping[str, Any]], venue: str, price_code: str, print_code: str
) -> tuple[float, float]:
    """(price, size) of ``venue``'s auction among ``entries``: its official price, else its
    print's; the print's size (``NaN`` where missing)."""
    mine = [e for e in entries if e.get("x") == venue]
    prints = [e for e in mine if print_code in _codes(e)]
    prices = [e for e in mine if price_code in _codes(e)] or prints
    price = float(prices[-1]["p"]) if prices else math.nan
    size = float(prints[-1].get("s") or math.nan) if prints else math.nan
    return (price, size) if price > 0 else (math.nan, size)


def parse_day(row: Mapping[str, Any], venue: str) -> DayAuction:
    """One day of Alpaca's auctions (``d``, ``o``, ``c``) at the listing ``venue``."""
    day = int(np.datetime64(str(row["d"]), "D").astype(np.int64))
    o = official(list(row.get("o") or []), venue, OPEN_OFFICIAL, OPEN_PRINT)
    c = official(list(row.get("c") or []), venue, CLOSE_OFFICIAL, CLOSE_PRINT)
    return DayAuction(day, *o, *c)


def ends(frame: BarFrame, interval: Interval) -> tuple[IntArray, IntArray]:
    """The session day whose opening auction each bar opens at, and the one whose closing auction
    it closes at; -1 where it meets none."""
    days, opens, closes = nyse_hours()
    none = np.full(len(frame), -1, dtype=np.int64)
    if not len(frame):
        return none, none.copy()
    t = frame.time
    if interval.is_intraday:
        at = np.maximum(np.searchsorted(opens, t, side="right") - 1, 0)
        inside = (t >= opens[at]) & (t < closes[at])
        first = inside & (t == opens[at])
        last = inside & (t + interval.seconds >= closes[at])
        return np.where(first, days[at], -1), np.where(last, days[at], -1)
    if interval is Interval.D1:
        on = np.isin(t // SECONDS_PER_DAY, days)
        day = np.where(on, t // SECONDS_PER_DAY, -1)
        return day, day.copy()
    keys, session_keys = period_keys(t, interval), period_keys(days * SECONDS_PER_DAY, interval)
    lo = np.searchsorted(session_keys, keys, side="left")
    hi = np.searchsorted(session_keys, keys, side="right") - 1
    has = hi >= lo
    return (
        np.where(has, days[np.minimum(lo, len(days) - 1)], -1),
        np.where(has, days[np.maximum(hi, 0)], -1),
    )


def place(frame: BarFrame, interval: Interval, stored: list[DayAuction]) -> FloatArray:
    """``BarFrame.auction`` of ``frame`` (bars of ``interval``) from the ``stored`` days, in day
    order."""
    out = np.full((len(frame), 4), np.nan)
    if not stored:
        return out
    known = np.array([a.day for a in stored], dtype=np.int64)
    values = np.array([(a.open_price, a.open_size, a.close_price, a.close_size) for a in stored])
    for day, cols in zip(ends(frame, interval), ((0, 1), (2, 3)), strict=True):
        at = np.minimum(np.searchsorted(known, day), len(known) - 1)
        hit = (day >= 0) & (known[at] == day)
        out[np.ix_(hit, cols)] = values[np.ix_(at[hit], cols)]
    if interval is not Interval.D1:
        out[:, [OPEN_SIZE, CLOSE_SIZE]] = np.nan
    return out
