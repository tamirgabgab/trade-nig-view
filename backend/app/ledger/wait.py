r"""A sale today against the same sale on a later day that changes its tax (TX3, ADR 0311). Nothing
here recommends either.

**The days.** At one price the tax of a sale is flat but where the year turns; where a half-year
turns, for an account with no tax withheld, whose advance is then due half a year later; and where
the days of a loss bought back end (``bought_back``). Each is held against a sale *today*.

**What stays** of a sale at the price :math:`q` is its proceeds less the fee and the tax it adds to
its year, :math:`N(q) = G(q) - f(q) - T(q)`. Here :math:`T < 0`, what a loss saves, is in it;
Simulate sale leaves it out of its "What stays".

**What waiting is worth**, at the same price :math:`p`, the same dollar and the same index:
:math:`W_0 = N_{\text{later}}(p) - N_{\text{now}}(p)`. In it a loss :math:`L` that its year did not
use is worth nothing. With gains next year just enough to use it, it saves :math:`S`, the tax they
would have paid: the gains' rate, and the surtax where that year's income and they pass its
threshold (ADR 0312). So

.. math:: W_1 = W_0 + S(L_{\text{later}} - L_{\text{now}}), \qquad S(-L) = -S(L)

(:math:`W_1 = W_0` where Settings > Tax carries no loss on). The two are cases and not bounds:
larger gains can pass a threshold that these do not. And a sale in a year with dividends sets its
loss against them too, which a loss carried on never is: next year's are not known, and are in
neither.

**The price that uses it up**, :math:`p^\ast`, has :math:`N_{\text{later}}(p^\ast) =
N_{\text{now}}(p)`. It is the only one: a shekel more of proceeds adds less than a shekel of fee and
tax, so :math:`N_{\text{later}}` rises with the price. Where :math:`U` units are taxed at
:math:`\tau` on the margin, the fee is a share :math:`\varphi` of the sale and the price's currency
is worth :math:`e` shekels,

.. math:: p - p^\ast = \frac{W}{e\,U\,(1 - \varphi)(1 - \tau)}

with :math:`\tau = 0` for a loss that nothing uses. Below 0 it is how much the price must rise. The
general case is found by bisection, and the closed form is its test.

**How often** the price moved that far in as many days: over every day :math:`t` of its past closes,
the share of :math:`c_{t+n} / c_t` at or past :math:`p^\ast / p`. The periods overlap, and what was
is not the chance of what comes.

**An advance put off** :math:`n` days is worth its interest, :math:`A\,((1+i)^{n/365} - 1)`, where
:math:`A` is the part of it that both sales have. What one of them alone has is paid early and
returned by the yearly report, on a day nothing here knows, so its interest is not counted.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

#: The periods that do not overlap a past must have, for a share of it to be said.
ENOUGH = 5
#: A price this many times today's is none: a fee can be typed as all of the sale.
_TOO_HIGH = 1e6
_YEAR = 365.0


@dataclass(frozen=True, slots=True)
class Side:
    """A sale on one day; shekels."""

    gross: float
    fee: float
    #: What it adds to its year's tax; below 0: saved.
    tax: float
    #: What it adds to the loss its year does not use.
    unused: float

    @property
    def stays(self) -> float:
        """What stays, a saving in it and an unused loss worth nothing."""
        return self.gross - self.fee - self.tax


def even_price(stays: Callable[[float], float], now: float, price: float) -> float | None:
    """The price at which ``stays``, rising with it, is ``now``; 0: it is more at any price; None:
    it is less at any."""
    low, high = 0.0, price
    if stays(low) >= now:
        return 0.0
    while stays(high) < now:
        low, high = high, 2.0 * high
        if high > _TOO_HIGH * price:
            return None
    while high - low > 1e-9 * price:
        middle = (low + high) / 2.0
        if stays(middle) >= now:
            high = middle
        else:
            low = middle
    return high


@dataclass(frozen=True, slots=True)
class Past:
    """How often a price moved so far in so many days."""

    share: float
    #: The periods counted, one from each close.
    periods: int
    #: The first close, an ordinal day.
    since: int


def past(
    days: NDArray[np.int64], close: NDArray[np.float64], ratio: float, wait: int
) -> Past | None:
    """The share of the periods of ``wait`` days whose last close over the first one was ``ratio``
    or beyond it: a fall below 1, a rise above it. None: fewer than ``ENOUGH`` such periods fit one
    after another."""
    if not len(days) or (last := int(days[-1])) - int(days[0]) < ENOUGH * wait:
        return None
    periods = int(np.searchsorted(days, last - wait, side="right"))
    end = np.searchsorted(days, days[:periods] + wait, side="right") - 1
    moved: NDArray[np.float64] = close[end] / close[:periods]
    hits = np.count_nonzero(moved <= ratio if ratio < 1.0 else moved >= ratio)
    return Past(hits / periods, periods, int(days[0]))


def put_off(now: float, later: float, yearly: float, days: int) -> float:
    """What ``days`` later is worth to an advance of ``now``, or ``later`` (below 0: taken off it);
    below 0: what a relief that comes later costs."""
    both = max(min(now, later), 0.0) + min(max(now, later), 0.0)
    return both * ((1.0 + yearly) ** (days / _YEAR) - 1.0)
