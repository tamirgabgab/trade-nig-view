"""The bid-ask spread from SIP quotes (A2b, ADR 0054).

A SIP quote row is the national best bid and offer (NBBO): measured in A2b's first stage
(``app.data.quote_rules``), 72% of the rows name two exchanges and a book rebuilt from them is
crossed nearly all the time. Row :math:`i` (time :math:`\\tau_i`, bid :math:`b_i`, ask
:math:`a_i`) holds from :math:`\\tau_i` to :math:`\\tau_{i+1}`; it counts when it is two-sided
(:math:`b_i, a_i > 0`) and not crossed (:math:`b_i \\le a_i`), whatever its condition (the 2016
rows carry ``?`` and are valid). Its spread is :math:`s_i = a_i - b_i` and its mid
:math:`m_i = (a_i + b_i) / 2`.

For each second :math:`k` (UTC epoch seconds) of a range :math:`[lo, hi)`, with :math:`d_{ik}` the
time row :math:`i` holds inside second :math:`k`:

.. math::
    Q_k = \\sum_i s_i d_{ik}, \\qquad R_k = \\sum_i \\frac{s_i}{m_i} d_{ik}, \\qquad
    D_k = \\sum_i d_{ik} \\quad \\text{(counting rows only)}.

A bar of :math:`\\Delta` seconds holds the seconds :math:`k` with
:math:`\\lfloor k / \\Delta \\rfloor \\Delta` equal to its start (sessions open on a whole minute,
so this is the bars' own grid) and its time-weighted spread is :math:`100 \\sum Q / \\sum D` cents
and :math:`10^4 \\sum R / \\sum D` bps. The sums of adjacent ranges add up, so a range split
anywhere gives the same bars, as long as each part starts from the quote in force at its start
(the last row before it, passed first).

What a trade paid against the quote in force at its time (the last row at or before it):
:math:`2|p - m|` dollars, :math:`2|p - m| / m` of the price.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.data.seconds import NS
from app.models.bars import FloatArray, IntArray

TICK = 1e-9
"""Prices equal within this are one price (quoted to four decimals at most)."""


@dataclass(frozen=True, slots=True)
class Quotes:
    """Rows in time order: bid and ask, 0 for a side without a quote."""

    time_ns: IntArray
    bid: FloatArray
    ask: FloatArray

    @classmethod
    def from_rows(cls, rows: Sequence[Mapping[str, Any]]) -> Quotes:
        # "2026-11-24T15:00:00.005760953Z": numpy reads the nanoseconds without the zone letter.
        stamps = np.array([str(r["t"]).rstrip("Z") for r in rows], dtype="datetime64[ns]")
        return cls(
            time_ns=stamps.astype(np.int64),
            bid=np.array([float(r.get("bp") or 0) for r in rows], dtype=np.float64),
            ask=np.array([float(r.get("ap") or 0) for r in rows], dtype=np.float64),
        )

    @classmethod
    def concat(cls, parts: Sequence[Quotes]) -> Quotes:
        return cls(
            time_ns=np.concatenate([p.time_ns for p in parts] or [np.empty(0, np.int64)]),
            bid=np.concatenate([p.bid for p in parts] or [np.empty(0)]),
            ask=np.concatenate([p.ask for p in parts] or [np.empty(0)]),
        )

    def __len__(self) -> int:
        return len(self.time_ns)

    def valid(self) -> np.ndarray[Any, np.dtype[np.bool_]]:
        """Two-sided and not crossed."""
        return (self.bid > 0) & (self.ask > 0) & (self.bid <= self.ask + TICK)


@dataclass(frozen=True, slots=True)
class SpreadSums:
    """Per second: :math:`Q` (dollar-seconds), :math:`R` (seconds) and :math:`D` (seconds)."""

    second: IntArray
    quoted: FloatArray
    rel: FloatArray
    held: FloatArray

    @classmethod
    def empty(cls) -> SpreadSums:
        return cls(np.empty(0, np.int64), np.empty(0), np.empty(0), np.empty(0))

    @classmethod
    def concat(cls, parts: Sequence[SpreadSums]) -> SpreadSums:
        """Parts of adjacent ranges in time order as one; a second split between two parts is
        added up."""
        parts = [p for p in parts if len(p.second)]
        if not parts:
            return cls.empty()
        second = np.concatenate([p.second for p in parts])
        starts = np.flatnonzero(np.concatenate(([True], second[1:] != second[:-1])))
        return cls(
            second=second[starts],
            quoted=np.add.reduceat(np.concatenate([p.quoted for p in parts]), starts),
            rel=np.add.reduceat(np.concatenate([p.rel for p in parts]), starts),
            held=np.add.reduceat(np.concatenate([p.held for p in parts]), starts),
        )


@dataclass(frozen=True, slots=True)
class SpreadSample:
    """A short span of a session: its spread sums, what each price-setting trade paid
    (:func:`paid`: dollars and a share of the mid), and the quote rows read (the one in force
    included)."""

    sums: SpreadSums
    paid: FloatArray
    paid_share: FloatArray
    rows: int


def spread_sums(quotes: Quotes, lo_ns: int, hi_ns: int) -> SpreadSums:
    """:math:`Q_k, R_k, D_k` of every second of ``[lo_ns, hi_ns)`` (the formulas above).

    ``quotes`` starts with the quote in force at ``lo_ns`` when there is one; before the first row
    nothing counts. The range is cut at every row and every whole second, and each piece takes the
    row in force at its start.
    """
    if hi_ns <= lo_ns:
        return SpreadSums.empty()
    edges = np.arange(-(-lo_ns // NS) * NS, hi_ns, NS, dtype=np.int64)
    rows = quotes.time_ns[(quotes.time_ns > lo_ns) & (quotes.time_ns < hi_ns)]
    cuts = np.union1d(np.union1d(rows, edges), np.array([lo_ns, hi_ns], dtype=np.int64))
    start, held = cuts[:-1], np.diff(cuts).astype(np.float64) / NS
    counts, bid, ask = _in_force(quotes, start)
    spread = np.where(counts, np.maximum(ask - bid, 0.0), 0.0)
    mid = np.where(counts, (ask + bid) / 2, 1.0)
    held = np.where(counts, held, 0.0)
    second = start // NS
    starts = np.flatnonzero(np.concatenate(([True], second[1:] != second[:-1])))
    return SpreadSums(
        second=second[starts],
        quoted=np.add.reduceat(spread * held, starts),
        rel=np.add.reduceat(spread / mid * held, starts),
        held=np.add.reduceat(held, starts),
    )


def spread_bars(sums: SpreadSums, step: int) -> tuple[IntArray, FloatArray, FloatArray]:
    """(bar start, cents, bps) per ``step``-second bar; NaN where no quote counted."""
    if not len(sums.second):
        return np.empty(0, np.int64), np.empty(0), np.empty(0)
    key = sums.second // step * step
    starts = np.flatnonzero(np.concatenate(([True], key[1:] != key[:-1])))
    held = np.add.reduceat(sums.held, starts)
    with np.errstate(invalid="ignore", divide="ignore"):
        cents = np.where(held > 0, 100 * np.add.reduceat(sums.quoted, starts) / held, np.nan)
        bps = np.where(held > 0, 1e4 * np.add.reduceat(sums.rel, starts) / held, np.nan)
    return key[starts], cents, bps


def paid(quotes: Quotes, time_ns: IntArray, price: FloatArray) -> tuple[FloatArray, FloatArray]:
    """:math:`2|p - m|` in dollars and as a share of :math:`m` per trade, against the quote in
    force at its time; NaN where that quote does not count (or there is none yet)."""
    counts, bid, ask = _in_force(quotes, time_ns)
    mid = np.where(counts, (bid + ask) / 2, 1.0)
    off = np.where(counts, 2 * np.abs(price - mid), np.nan)
    return off, off / mid


def _in_force(
    quotes: Quotes, time_ns: IntArray
) -> tuple[np.ndarray[Any, np.dtype[np.bool_]], FloatArray, FloatArray]:
    """The row in force at each time (the last at or before it): whether it counts, bid, ask."""
    row = np.searchsorted(quotes.time_ns, time_ns, side="right") - 1
    if not len(quotes):
        none = np.zeros(len(time_ns))
        return np.zeros(len(time_ns), np.bool_), none, none
    at = np.maximum(row, 0)
    return (row >= 0) & quotes.valid()[at], quotes.bid[at], quotes.ask[at]
