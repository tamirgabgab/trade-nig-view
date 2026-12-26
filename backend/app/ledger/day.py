"""The day's change of the real portfolio (QW4, ADR 0253): what the last session made.

**A holding** is measured over its own last session, as the watchlist: from the close before its
last one, on day :math:`t_0`, to its last one, on :math:`t_1`. With ``performance``'s daily value
:math:`V` and :math:`F` the money put into the holding (a buy with its commission; less a sale's net
and a dividend's), in shekels at each day's rate,

.. math::
    \\Delta = V_{t_1} - V_{t_0} - \\sum_{t_0 < t \\le t_1} F_t

so units traded in the session count from their own price. ``performance.split`` parts it into what
the prices made and what the dollar's move made. A holding whose price was typed, or whose last
close is older than the portfolio's newest by more than ``STALE_DAYS``, had no session: it changes
nothing.

**The rest of an account** is its cash, over the last session of the dollar's rate, or a fund's
whole value, on the day of its basket's newest close. A balance typed in it corrects the value and
is not the day's doing, so its gap from the estimate is left out.

**The percent** is of what was there before with the money that came in,
:math:`V_{t_0} + \\max(F, 0)`, as a day of the time-weighted return: a holding's of its own, an
account's of its whole value and the money from outside.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from app.ledger import performance as perf
from app.ledger.performance import EMPTY, Account, FloatArray, PriceOf, Prices, Values


@dataclass(frozen=True, slots=True)
class Move:
    """What the last session made of a holding, or of the rest of its account (``symbol`` None),
    in shekels."""

    account_id: int
    symbol: str | None
    #: Today.
    value: float
    #: The change's two parts.
    prices: float
    dollar: float
    #: What was there before the session and the money that came in during it (below 0: went out):
    #: the holding's own; of the rest, the whole account's and from outside.
    before: float
    flow: float
    #: The last close's day; None: it had no session.
    day: date | None
    #: Of the days: the close before the session (-1: before them all), and the last one.
    start: int = 0
    end: int = 0
    #: What a balance typed in the session corrected (the rest's): not in the change.
    corrected: float = 0.0


def newest(prices: Iterable[Prices | None], today: date) -> date:
    """The newest close of ``prices`` by ``today``, typed ones aside (``today`` itself: none)."""
    n = today.toordinal()
    found = [p for p in prices if p is not None and not p.typed and p.at(n) >= 0]
    return date.fromordinal(max((int(p.days[p.at(n)]) for p in found), default=n))


def session(prices: Prices | None, by: date) -> tuple[date, date] | None:
    """The day of the close before the last one, and of the last one by ``by``; None: typed
    prices, a last close long before ``by``, or no two closes."""
    if prices is None or prices.typed:
        return None
    at = prices.at(by.toordinal())
    if at < 1 or by.toordinal() - int(prices.days[at]) > perf.STALE_DAYS:
        return None
    before, last = (date.fromordinal(int(prices.days[k])) for k in (at - 1, at))
    return before, last


def moves(
    account: Account,
    v: Values,
    days: Sequence[date],
    price_of: PriceOf,
    x: FloatArray,
    dollar: Prices | None,
    by: date,
) -> list[Move]:
    """``account``'s holdings and, last, its rest (module docstring): ``v`` is its value by day,
    ``dollar`` the dollar's rate as prices and ``by`` the portfolio's newest close."""

    def index(day: date) -> int:
        """Of ``day`` in ``days``; -1: before them, when nothing was held."""
        return max((day - days[0]).days, -1)

    def value(part: Values, i: int) -> float:
        return float(part.ils[i] + part.usd[i] * x[i]) if i >= 0 else 0.0

    def flow(part: Values, a: int, b: int) -> float:
        return float(np.sum(perf.in_view(part, x, "ILS")[1][a + 1 : b + 1]))

    end = len(days) - 1
    out: list[Move] = []
    rest = Values(v.ils.copy(), v.usd.copy(), v.flow_ils.copy(), v.flow_usd.copy())
    for symbol, h in v.holdings.items():
        rest.ils -= h.ils
        rest.usd -= h.usd
        rest.flow_ils -= h.flow_ils
        rest.flow_usd -= h.flow_usd
        had = session(price_of(symbol), by)
        a, b = (end, end) if had is None else map(index, had)
        before, put_in = value(h, a), flow(h, a, b)
        if max(abs(value(h, end)), abs(before), abs(put_in)) > EMPTY:  # not one sold long ago
            made = perf.split(h, x, a + 1, b)
            on = None if had is None else had[1]
            out.append(Move(account.id, symbol, value(h, end), *made, before, put_in, on, a, b))
    fund = None if v.holdings else account.basket
    members = () if fund is None else (session(price_of(s), by) for s, _ in fund.members)
    # The day of the basket's newest close alone: its markets need not have traded the day before.
    on = max((m[1] for m in members if m is not None), default=None)
    had = session(dollar, days[-1]) if on is None else (on - timedelta(days=1), on)
    a, b = map(index, had or (days[-1] - timedelta(days=1), days[-1]))
    prices, usd = perf.split(rest, x, a + 1, b)
    corrected = 0.0
    for g in v.anchors:
        if g.anchored and a < (i := index(g.day)) <= b:
            corrected += (g.balance - g.estimate) * (float(x[i]) if g.currency == "USD" else 1.0)
    now = value(rest, end)
    made = (prices - corrected, usd)
    was = (value(v, a), flow(v, a, b))
    return [*out, Move(account.id, None, now, *made, *was, on, a, b, corrected)]


def base(before: float, flow: float) -> float:
    """What the change is a percent of (module docstring); 0: nothing was there."""
    there = before + max(flow, 0.0)
    return there if there > EMPTY else 0.0
