r"""The tax page of one year (TX2, ADR 0310): who takes the year's tax, and how much room is left in
it. Everything stands on ``tax.Taxed``: a year of some accounts is the same year with their rows
alone, and a gain's tax is what it adds.

**Who takes it.** With :math:`Y` the year's tax (``TaxYear.due``), :math:`B_a` the tax of account
:math:`a` closed by itself, as a bank that withholds does it (no other account, no loss of an
earlier year, no surtax), and :math:`O` the tax of the accounts with none withheld taken together,
with the loss carried into the year and the whole portfolio's surtax (which is all of it where there
is no such account),

.. math::
    Y = \sum_a B_a + O + D

:math:`D` is what closing the accounts together changes: one account's loss, or an earlier year's,
against the gains and dividends of another. No bank does that by itself, only the yearly return. It
is mostly below 0. It is above 0 when a loss that took dividends in its own account meets another's
gain instead, for the year's losses meet its gains first (section 92(a)(1)), and the carried loss
that would have taken that gain is left unused; or when a loss from abroad is spent first on another
account's dividends from abroad, where it returns less (``LossRules.foreign_first``).

**The gain with no tax** is the largest :math:`g` whose sale adds nothing to the year's tax, for a
gain in Israel and for one from abroad: the two meet the year's losses in another order. It is not
the year's unused loss: when losses already took dividends, a gain first takes them back and their
tax returns, though a carried loss is still unused. The tax never falls with :math:`g`, so a
bisection finds it.

**The room until the surtax** is :math:`H - W - K`: the year's threshold less the yearly income of
Settings > Tax and the portfolio's own income that the surtax counts (``TaxYear.capital``). Above it
each shekel pays 3%, and 2% more once :math:`K` alone passes :math:`H`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date

from app.ledger.bought_back import AGORA
from app.ledger.tax import Income, Taxed, TaxYear
from app.planner.income_tax import tax_year

#: Shekels of tax that are none: a rounding error of the year's sums.
_NOTHING = 1e-6


def only(base: Taxed, accounts: Sequence[int], year: int, mine: Callable[[int], bool]) -> Taxed:
    """``base`` with one year's rows of the accounts ``mine`` picks: nothing from before it, no tax
    paid and no surtax; ``accounts``: whose each of ``base.pieces`` is."""
    return replace(
        base,
        pieces=[
            p for p, a in zip(base.pieces, accounts, strict=True) if p[0].year == year and mine(a)
        ],
        dividends=[d for d in base.dividends if d.day.year == year and mine(d.account_id)],
        interest=[i for i in base.interest if i.day.year == year and mine(i.account_id)],
        paid=(),
        carried=None,
        income=None,
    )


@dataclass(frozen=True, slots=True)
class Split:
    """Who takes a year's tax, in shekels (module docstring)."""

    #: Each account with tax withheld.
    banks: dict[int, float]
    own: float
    between: float


def own_side(
    base: Taxed, accounts: Sequence[int], withholds: Mapping[int, bool], y: TaxYear
) -> Taxed:
    """The accounts with no tax withheld, with the loss carried into the year (no surtax)."""
    rest = only(base, accounts, y.year, lambda a: not withholds[a])
    return replace(rest, carried=(y.carried_in, y.year))


def split(base: Taxed, accounts: Sequence[int], withholds: Mapping[int, bool], y: TaxYear) -> Split:
    year = y.year
    banks = {
        a: only(base, accounts, year, lambda b, a=a: b == a).year(year).due
        for a, held in withholds.items()
        if held
    }
    own = own_side(base, accounts, withholds, y).year(year).due + (y.surtax or 0.0)
    return Split(banks, own, y.due - sum(banks.values()) - own)


def free_gain(base: Taxed, y: TaxYear, *, abroad: bool) -> float | None:
    """The largest gain of the year ``y`` that adds no tax to it; None: no gain would."""
    year = y.year
    alone = replace(
        only(base, [0] * len(base.pieces), year, lambda _: True),
        carried=(y.carried_in, year),
        income=base.income,
    )

    def taxed(gain: float) -> bool:
        return alone.added(year, [(date(year, 12, 31), gain, abroad)]).tax > _NOTHING

    low, high = 0.0, y.carried_in - y.losses + 1.0  # past every loss there is
    if not taxed(high):
        return None
    while high - low > AGORA:
        middle = (low + high) / 2
        low, high = (low, middle) if taxed(middle) else (middle, high)
    return low


@dataclass(frozen=True, slots=True)
class SurtaxRoom:
    """How far the year is from the surtax, in shekels."""

    threshold: float
    income: float
    capital: float
    #: Below 0: what is above the threshold already.
    left: float


def surtax_room(income: Income | None, y: TaxYear) -> SurtaxRoom | None:
    """None without a yearly income, or in a year it was not typed for."""
    if income is None or y.year < income.since:
        return None
    threshold = tax_year(y.year).surtax_threshold
    return SurtaxRoom(threshold, income.amount, y.capital, threshold - income.amount - y.capital)
