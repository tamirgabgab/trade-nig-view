"""Bars to the second, built from SIP trades (A2a).

Alpaca serves no bars shorter than a minute, so ChartLab builds them from the trades. A trade
:math:`i` has its SIP time :math:`\\tau_i` (nanoseconds), price :math:`p_i`, size :math:`s_i`, tape
(``z``: A = NYSE listings, B = other exchanges' listings, C = Nasdaq listings) and sale conditions
(``c``). Some trades must not move the price (an odd lot, a late report, an average-price trade)
and some do not count in the volume (an official open or close print). A trade sets the price only
if **every** one of its conditions allows it, and counts in the volume likewise (the SIP rule);
:data:`RULES` holds the flag per (tape, condition), learned from Alpaca's own 1m bars
(``app.data.trade_rules``).

For bars of :math:`\\Delta` seconds the key of a trade is :math:`k_i = \\lfloor \\tau_i /
(10^9 \\Delta) \\rfloor` and bar :math:`k` starts at :math:`k\\Delta`. A bar exists only where a
price-setting trade does; then

.. math::
    O_k = p_{first}, \\quad H_k = \\max p, \\quad L_k = \\min p, \\quad C_k = p_{last}
    \\quad \\text{(price-setting trades of } k\\text{, in time order)}, \\qquad
    V_k = \\sum s \\quad \\text{(volume trades of } k\\text{)}.

The volume of a key without a price-setting trade is dropped: a bar is never made up.

A trade Alpaca marks as updated (its ``u`` field, e.g. a cancel) carries ``u=<value>`` as one more
condition, so the same rules decide whether it moves the price or counts in the volume.

Trades arrive in pages; each page is reduced to a :class:`Partial` and the partials are merged, so
a day of trades is never held at once and a second split across two pages comes out whole.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.data.providers.base import parses
from app.data.resample import aggregate
from app.models.bars import BarFrame, FloatArray, IntArray

NS = 1_000_000_000

Rule = tuple[bool, bool]
"""(sets the price, counts in the volume) of one condition on one tape."""
UNSEEN: Rule = (False, True)
"""A condition the rules do not know: kept out of the price, counted in the volume."""
RULES: dict[tuple[str, str], Rule] = {
    ("A", " "): (True, True),  # Regular Sale
    ("A", "4"): (False, True),  # Derivatively Priced
    ("A", "6"): (False, True),  # Market Center Closing Trade
    ("A", "7"): (False, True),  # Qualified Contingent Trade
    ("A", "B"): (False, True),  # Average Price Trade
    ("A", "C"): (False, True),  # Cash Trade (Same Day Clearing)
    ("A", "F"): (True, True),  # Inter-market Sweep Order
    ("A", "I"): (False, True),  # Odd Lot Trade
    ("A", "M"): (False, False),  # Market Center Official Close
    ("A", "O"): (False, True),  # Market Center Opening Trade
    ("A", "Q"): (False, False),  # Market Center Official Open
    ("A", "T"): (True, True),  # Extended Hours Trade
    ("A", "V"): (False, True),  # Contingent Trade
    ("A", "u=canceled"): (False, False),  # cancelled by Alpaca's update flag
    ("A", "u=corrected"): (False, True),  # the corrected record of a trade
    ("A", "u=incorrect"): (False, False),  # the record a correction replaced
    ("B", " "): (True, True),  # Regular Sale
    ("B", "4"): (False, True),  # Derivatively Priced
    ("B", "6"): (False, True),  # Market Center Closing Trade
    ("B", "7"): (False, True),  # Qualified Contingent Trade
    ("B", "B"): (False, True),  # Average Price Trade
    ("B", "C"): (False, True),  # Cash Trade (Same Day Clearing)
    ("B", "F"): (True, True),  # Inter-market Sweep Order
    ("B", "I"): (False, True),  # Odd Lot Trade
    ("B", "M"): (False, False),  # Market Center Official Close
    ("B", "O"): (False, True),  # Market Center Opening Trade
    ("B", "Q"): (False, False),  # Market Center Official Open
    ("B", "T"): (True, True),  # Extended Hours Trade
    ("B", "V"): (False, True),  # Contingent Trade
    ("B", "X"): (False, True),  # Cross Trade
    ("B", "Z"): (False, True),  # Sold (Out Of Sequence)
    ("B", "u=canceled"): (False, False),  # cancelled by Alpaca's update flag
    ("B", "u=corrected"): (False, True),  # the corrected record of a trade
    ("B", "u=incorrect"): (False, False),  # the record a correction replaced
    ("C", "4"): (False, True),  # Derivatively Priced
    ("C", "6"): (False, True),  # Closing Prints
    ("C", "7"): (False, True),  # Qualified Contingent Trade
    ("C", "@"): (True, True),  # Regular Sale
    ("C", "C"): (False, True),  # Cash Sale
    ("C", "F"): (True, True),  # Intermarket Sweep
    ("C", "I"): (False, True),  # Odd Lot Trade
    ("C", "M"): (False, False),  # Market Center Official Close
    ("C", "O"): (False, True),  # Opening Prints
    ("C", "P"): (False, True),  # Prior Reference Price
    ("C", "Q"): (False, False),  # Market Center Official Open
    ("C", "T"): (True, True),  # Form T
    ("C", "U"): (False, True),  # Extended Trading Hours (Sold Out of Sequence)
    ("C", "V"): (False, True),  # Contingent Trade
    ("C", "W"): (False, True),  # Average Price Trade
    ("C", "X"): (False, True),  # Cross Trade
    ("C", "Z"): (False, True),  # Sold (Out of Sequence)
    ("C", "u=canceled"): (False, False),  # cancelled by Alpaca's update flag
    ("C", "u=corrected"): (False, True),  # the corrected record of a trade
    ("C", "u=incorrect"): (False, False),  # the record a correction replaced
}
"""Learned per (tape, condition) by ``app.data.trade_rules`` from Alpaca's 1m bars (ADR 0052):
fitted on 2026-11-24, 2026-11-25 and the half day's close; every regular-hours minute of 2026-11-23
(a day the fit never saw) is rebuilt exactly. Tapes A and B follow the CTA's codes, tape C the UTP's
(Alpaca's names in the comments). A flag the data left undecided has UNSEEN's value."""


Combo = tuple[str, tuple[str, ...]]
"""A trade's tape and its conditions."""


def _codes(row: Mapping[str, Any]) -> tuple[str, ...]:
    """The sale conditions, then ``u=<value>`` if Alpaca marks the trade as updated."""
    codes = tuple(str(c) for c in (row.get("c") or ()))
    return (*codes, f"u={row['u']}") if row.get("u") else codes


@dataclass(frozen=True, slots=True)
class Trades:
    """A page of trades in time order (Alpaca's ``t, p, s, z, c``); ``combo[i]`` indexes
    ``combos``, the distinct (tape, conditions) of the page."""

    time_ns: IntArray
    price: FloatArray
    size: FloatArray
    combo: IntArray
    combos: tuple[Combo, ...]

    @classmethod
    @parses("Alpaca")
    def from_rows(cls, rows: Sequence[Mapping[str, Any]]) -> Trades:
        # "2026-11-24T15:00:00.005760953Z": numpy reads the nanoseconds without the zone letter.
        stamps = np.array([str(r["t"]).rstrip("Z") for r in rows], dtype="datetime64[ns]")
        index: dict[Combo, int] = {}
        combo = np.array(
            [index.setdefault((str(r.get("z", "")), _codes(r)), len(index)) for r in rows],
            dtype=np.int64,
        )
        return cls(
            time_ns=stamps.astype(np.int64),
            price=np.array([float(r["p"]) for r in rows], dtype=np.float64),
            size=np.array([float(r["s"]) for r in rows], dtype=np.float64),
            combo=combo,
            combos=tuple(index),
        )

    def __len__(self) -> int:
        return len(self.time_ns)


def flags(
    trades: Trades, rules: Mapping[tuple[str, str], Rule] = RULES
) -> tuple[np.ndarray[Any, np.dtype[np.bool_]], np.ndarray[Any, np.dtype[np.bool_]]]:
    """(sets the price, counts in the volume) per trade: every condition must allow it."""
    each = [[rules.get((tape, c), UNSEEN) for c in codes] for tape, codes in trades.combos]
    price = np.array([all(r[0] for r in rs) for rs in each], dtype=np.bool_)
    volume = np.array([all(r[1] for r in rs) for rs in each], dtype=np.bool_)
    if not len(trades):
        return price, volume
    return price[trades.combo], volume[trades.combo]


@dataclass(frozen=True, slots=True)
class Partial:
    """One page reduced: price bars (volume zero) and the volume per key, both in time order."""

    bars: BarFrame
    volume_key: IntArray
    volume: FloatArray


def partial(
    trades: Trades,
    price_ok: np.ndarray[Any, np.dtype[np.bool_]],
    volume_ok: np.ndarray[Any, np.dtype[np.bool_]],
    step: int,
) -> Partial:
    """Reduce a page of trades to ``step``-second bars and per-key volume."""
    key = trades.time_ns // (NS * step)
    k, p = key[price_ok], trades.price[price_ok]
    if len(k):
        starts = np.flatnonzero(np.concatenate(([True], k[1:] != k[:-1])))
        ends = np.concatenate((starts[1:], [len(k)])) - 1
        bars = BarFrame(
            time=k[starts] * step,
            open=p[starts],
            high=np.maximum.reduceat(p, starts),
            low=np.minimum.reduceat(p, starts),
            close=p[ends],
            adj_close=p[ends].copy(),
            volume=np.zeros(len(starts)),
        )
    else:
        bars = BarFrame.empty()
    vk, vs = key[volume_ok], trades.size[volume_ok]
    if len(vk):
        vstarts = np.flatnonzero(np.concatenate(([True], vk[1:] != vk[:-1])))
        return Partial(bars, vk[vstarts], np.add.reduceat(vs, vstarts))
    return Partial(bars, np.empty(0, dtype=np.int64), np.empty(0))


def merge(partials: Iterable[Partial], step: int) -> BarFrame:
    """The bars of all pages: a key split across pages is combined, then the volume added."""
    parts = list(partials)
    bars = BarFrame.concat([p.bars for p in parts])
    if len(bars) == 0:
        return bars
    bars = aggregate(bars, bars.time)  # equal times are consecutive: pages come in time order
    vk = np.concatenate([p.volume_key for p in parts])
    vs = np.concatenate([p.volume for p in parts])
    volume = np.zeros(len(bars))
    if len(vk):
        starts = np.flatnonzero(np.concatenate(([True], vk[1:] != vk[:-1])))
        keys, sums = vk[starts], np.add.reduceat(vs, starts)
        at = np.searchsorted(keys, bars.time // step)
        hit = at < len(keys)
        hit[hit] = keys[at[hit]] == bars.time[hit] // step
        volume[hit] = sums[at[hit]]
    return BarFrame(bars.time, bars.open, bars.high, bars.low, bars.close, bars.adj_close, volume)


def bars_from_trades(
    pages: Iterable[Trades], step: int = 1, rules: Mapping[tuple[str, str], Rule] = RULES
) -> BarFrame:
    """``step``-second bars from pages of trades in time order (the formulas above)."""
    return merge((partial(t, *flags(t, rules), step) for t in pages), step)
