"""Replacing a mortgage track by a new loan: what is left of the gain after the fee (MG4, ADR 0303).

**The gain.** After payment :math:`m` a track owes :math:`B` and has the payments :math:`o_k` left.
A new loan of :math:`B` has the payments :math:`w_k`. Both are worth, on the day, what they are at
the average rate of new mortgages :math:`A` (effective yearly) for the time the old track has left:

.. math:: G = \\sum_k (o_k - w_k)\\,D_k - c, \\qquad D_k = (1 + A)^{-k/12}\\;(I_0 / I_k)

with :math:`c` the fee (``prepay.early_fee``) and any other cost. The index is in :math:`D_k` when
the old track is linked, as its average rate is real; the new loan's payments are discounted by the
same :math:`D_k` whatever its kind, so the two are compared by one price of money. With the fee
**in the loan** the new one is of :math:`B + c` and nothing is paid on the day.

**Where it comes from.** :math:`G` is the sum of what the old payments are worth above :math:`B`,
what is borrowed above the worth of the new ones, less the fee and the costs. For a fixed track the
first is the fee's discounting :math:`F` when :math:`A` was not lower at the grant, and the second
is 0 at :math:`A` itself. So **at the average rate the gain is the reduction alone**, :math:`d F`,
less the ₪60: a fall of the rates gives nothing more.

**The rate from which it pays** is the new loan's at which :math:`G = 0` (a spread, for prime):
below it refinancing gains. **The fee is back** at the first month from which the payments saved
so far, in the same value, cover it to the end; never when :math:`G < 0`.

**Waiting** until payment :math:`m + j` is worth :math:`D_j G_{m+j}` today: until then both ways pay
the old track. Its fee has another reduction, or none of the discounting on the day a rate changes.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from functools import cached_property

import numpy as np

from app.models.bars import FloatArray
from app.planner.mortgage import Schedule, Track, amortize
from app.planner.prepay_data import Path

#: The rate that pays is looked for between these: a month's rate is never below 0.
LOWEST, HIGHEST = -1.0, 1.0


@dataclass(frozen=True)
class Switch:
    """A track replaced right after its payment ``month``."""

    track: Track
    #: Its amount is not read: what is borrowed is what is left of the track.
    offer: Track
    #: From the track's first day to the last payment of either.
    path: Path
    month: int
    #: The effective yearly rate the payments are discounted by; real for a linked track.
    yearly: float
    fee: float
    #: Paid on the day, whatever the fee is paid by.
    costs: float = 0.0
    in_loan: bool = False

    @cached_property
    def _table(self) -> Schedule:
        return amortize(self.track, *self.path)

    @property
    def left(self) -> float:
        return float(self._table.balance[self.month - 1]) if self.month else self.track.amount

    @property
    def borrowed(self) -> float:
        return self.left + (self.fee if self.in_loan else 0.0)

    @property
    def cash(self) -> float:
        """Paid on the day."""
        return self.costs + (0.0 if self.in_loan else self.fee)

    @property
    def old(self) -> FloatArray:
        """The payments left of the track."""
        return self._table.payment[self.month :]

    def new(self, rate: float | None = None) -> Schedule:
        """The offered loan, at another ``rate`` when one is given."""
        offer = replace(
            self.offer, amount=self.borrowed, rate=self.offer.rate if rate is None else rate
        )
        return amortize(offer, *(line[self.month :] for line in self.path))

    @cached_property
    def discounts(self) -> FloatArray:
        """:math:`D_1, D_2, ...`"""
        index = self.path.cpi[self.month :]
        flat = (1.0 + self.yearly) ** (-np.arange(1.0, len(index)) / 12.0)
        return flat * (index[0] / index[1:]) if self.track.linked else flat

    def worth(self, payments: FloatArray) -> float:
        return float(payments @ self.discounts[: len(payments)])

    @cached_property
    def _old_worth(self) -> float:
        return self.worth(self.old)

    @property
    def above(self) -> float:
        """What the payments left are worth above the debt."""
        return self._old_worth - self.left

    def below(self, rate: float | None = None) -> float:
        """What is borrowed above the worth of the new payments."""
        return self.borrowed - self.worth(self.new(rate).payment)

    def gain(self, rate: float | None = None) -> float:
        return self.above + self.below(rate) - self.fee - self.costs

    def saved(self) -> FloatArray:
        """Month by month, in the value of the day."""
        new = self.new().payment
        out = np.zeros(max(len(self.old), len(new)))
        out[: len(self.old)] += self.old
        out[: len(new)] -= new
        return out * self.discounts[: len(out)]


def back(saved: FloatArray, cash: float) -> int | None:
    """The month from which ``saved`` covers ``cash`` to the end; None: it does not."""
    short = np.flatnonzero(np.concatenate(([0.0], np.cumsum(saved))) < cash - 1e-6)
    month = int(short[-1]) + 1 if len(short) else 0
    return month if month <= len(saved) else None


def _root(gain: Callable[[float], float]) -> float | None:
    """Where ``gain``, which falls as the rate rises, is 0; None: not even at a rate of 0."""
    low, high = LOWEST, HIGHEST
    if gain(low) <= 0.0:
        return None
    while high - low > 1e-10:  # noqa: PLR2004
        middle = (low + high) / 2.0
        low, high = (middle, high) if gain(middle) > 0.0 else (low, middle)
    return (low + high) / 2.0


def pays_below(switch: Switch) -> float | None:
    """The offer's rate (a spread, for prime) at which nothing is gained."""
    return _root(switch.gain)


def waited(now: Switch, later: Switch) -> float:
    """What ``later``'s gain, of the same track, is worth on ``now``'s day, for a shekel of it."""
    return float(now.discounts[later.month - now.month - 1])


def may_rise(later: Sequence[tuple[float, Switch]], gain: float) -> float | None:
    """By how much every offer may rise until ``later`` (each with ``waited``'s value) before
    waiting leaves less than ``gain``; below 0: by how much they have to fall."""
    return _root(lambda by: sum(d * s.gain(s.offer.rate + by) for d, s in later) - gain)
