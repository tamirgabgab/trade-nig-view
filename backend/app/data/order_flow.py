r"""Order flow: each trade classified as a buy or a sell against the quote in force (E10, ADR 0072).

The trades and the quotes are the SIP's, read by the rules A2a and A2b learned: a trade is
classified only when it **sets the price** (``app.data.seconds.RULES``: a regular sale, a sweep,
an extended-hours trade), and a quote counts when it is two-sided and not crossed
(``app.data.quotes.Quotes.valid``). There is no second set of rules.

**The rule** (Lee and Ready, 1991, without their five-second lag: the SIP stamps both to the
nanosecond). For a price-setting trade at time :math:`\tau` and price :math:`p`, with
:math:`(b, a)` the last quote at or before :math:`\tau` and :math:`m = (a + b) / 2`:

.. math::
    \text{side} = \begin{cases}
        +1\ (\text{buy})  & p > m \\
        -1\ (\text{sell}) & p < m \\
        \text{tick}(\tau) & p = m, \text{ or no quote that counts}
    \end{cases}

(prices within ``TICK`` are equal). **The tick test**: the sign of the last change of price among
the price-setting trades of the session up to this one, :math:`\operatorname{sign}(p - p^-)` with
:math:`p^-` the last price different from :math:`p`; 0, **unclassified**, while the session has
had no change of price. A trade reads only quotes and trades at or before its own time.

**Sums.** For each minute (and each bar, the sum of its minutes) of the trades that count in the
volume (``RULES``):

.. math::
    B = \sum_{\text{side} = +1} s, \qquad S = \sum_{\text{side} = -1} s, \qquad
    U = \sum_{\text{other}} s

:math:`U` holds the price-setting trades the tick test left unclassified and every trade that
counts in the volume without setting the price (an odd lot, an auction print, a late report):
those are not placed on a side. So :math:`B + S` is the classified volume and :math:`B + S + U`
the volume.

**The tick test's state** at the end of a range (the last price and the sign of the last change)
is carried into the next, so a range split anywhere gives the same sums, as long as each part
starts from the quote in force at its start (passed first, as in ``app.data.quotes``).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from app.data.quotes import TICK, Quotes, in_force
from app.data.seconds import NS, RULES, Rule, Trades, flags
from app.models.bars import SECONDS_PER_MINUTE, FloatArray, IntArray


@dataclass(frozen=True, slots=True)
class Carry:
    """The tick test's state: the last price-setting trade's price (None: none yet) and the
    sign of the session's last change of price (0: none yet)."""

    price: float | None = None
    sign: int = 0


@dataclass(frozen=True, slots=True)
class FlowSums:
    """Per minute (its start, UTC epoch seconds, ascending): :math:`B`, :math:`S` and
    :math:`U`."""

    minute: IntArray
    buy: FloatArray
    sell: FloatArray
    other: FloatArray

    @classmethod
    def empty(cls) -> FlowSums:
        return cls(np.empty(0, np.int64), np.empty(0), np.empty(0), np.empty(0))


def tick_signs(price: FloatArray, carry: Carry) -> tuple[IntArray, Carry]:
    """The tick test of each price in time order, from ``carry``; and the state after them."""
    if not len(price):
        return np.empty(0, np.int64), carry
    before = math.nan if carry.price is None else carry.price
    change = np.nan_to_num(np.sign(np.diff(price, prepend=before)))  # no price before: 0
    at = np.maximum.accumulate(np.where(change != 0, np.arange(len(price)), -1))
    sign = np.where(at >= 0, change[np.maximum(at, 0)], carry.sign).astype(np.int64)
    return sign, Carry(float(price[-1]), int(sign[-1]))


def classify(
    time_ns: IntArray, price: FloatArray, quotes: Quotes, carry: Carry
) -> tuple[IntArray, Carry]:
    """+1 (buy), -1 (sell) or 0 (unclassified) for each price-setting trade, in time order (the
    rule above); and the tick test's state after them."""
    counts, bid, ask = in_force(quotes, time_ns)
    off = price - (bid + ask) / 2
    by_quote = np.where(counts & (np.abs(off) > TICK), np.sign(off), 0.0)
    tick, carry = tick_signs(price, carry)
    return np.where(by_quote != 0, by_quote, tick).astype(np.int64), carry


def flow_sums(
    trades: Trades,
    quotes: Quotes,
    carry: Carry = Carry(),
    rules: Mapping[tuple[str, str], Rule] = RULES,
) -> tuple[FlowSums, Carry]:
    """:math:`B`, :math:`S` and :math:`U` of every minute with a trade that counts, and the tick
    test's state after ``trades`` (in time order; ``quotes`` from the one in force at the first
    trade)."""
    sets_price, in_volume = flags(trades, rules)
    side = np.zeros(len(trades), dtype=np.int64)
    side[sets_price], carry = classify(
        trades.time_ns[sets_price], trades.price[sets_price], quotes, carry
    )
    minute = trades.time_ns[in_volume] // (NS * SECONDS_PER_MINUTE) * SECONDS_PER_MINUTE
    if not len(minute):
        return FlowSums.empty(), carry
    size, side = trades.size[in_volume], side[in_volume]
    first = np.flatnonzero(np.concatenate(([True], minute[1:] != minute[:-1])))
    return FlowSums(
        minute=minute[first],
        buy=np.add.reduceat(np.where(side > 0, size, 0.0), first),
        sell=np.add.reduceat(np.where(side < 0, size, 0.0), first),
        other=np.add.reduceat(np.where(side == 0, size, 0.0), first),
    ), carry


def flow_bars(
    sums: FlowSums, done: IntArray, chunk: int, start: IntArray, end: IntArray
) -> FloatArray:
    """(n, 3): :math:`B`, :math:`S` and :math:`U` of each bar ``[start, end)`` (UTC epoch
    seconds), the sums of its minutes. ``done``: the starts (ascending) of the ``chunk``-second
    ranges, on the clock's grid, whose trades are all in ``sums``. A bar not wholly inside them is
    ``NaN``: not downloaded yet is never a zero; a downloaded minute without trades is one."""
    out = np.full((len(start), 3), np.nan)
    if not len(start):
        return out
    first, last = start // chunk * chunk, -(-end // chunk) * chunk
    whole = np.searchsorted(done, last) - np.searchsorted(done, first) == (last - first) // chunk
    whole &= end > start
    # Each minute's bar: the last one starting at or before it, when the minute is inside it
    # (the bars are in time order and do not overlap).
    bar = np.searchsorted(start, sums.minute, side="right") - 1
    inside = (bar >= 0) & (sums.minute < end[np.maximum(bar, 0)])
    for column, values in enumerate((sums.buy, sums.sell, sums.other)):
        total = np.bincount(bar[inside], weights=values[inside], minlength=len(start))
        out[whole, column] = total[whole]
    return out
