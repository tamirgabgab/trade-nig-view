r"""The papers of sales no Israeli tax was withheld from (RM3, ADR 0225): the rows of Form 1325, and
the half-year's report with its advance (section 91(d) of the Income Tax Ordinance). Each rule with
its source is in ``capital_gains.RULES``. An estimate: nothing is filed, sent or paid.

**A row of the form** (:func:`form_row`) is one piece sold (``book.Piece``: a sale out of two lots
is two rows), in shekels and always by the law, whatever Settings > Tax counts the years by: the
cost with its commission :math:`A`, one and the index's rise :math:`B = \max(I_s / I_b, 1)` (the
CPI last published before each day, or the dollar's rate), the adjusted cost :math:`C = AB`, the
proceeds after the commission :math:`D`. The gain is :math:`\max(D - C, 0)`. The loss is the
nominal :math:`\max(A - D, 0)`, less the fall of the index when it fell (circular 10/2025's annex;
``fell`` marks such a row, for the form's own words are "A less D").

**The advance** of the half-years :math:`h = 1, 2` of a tax year (:func:`advances`), with
:math:`G_h` and :math:`L_h` the gains and the losses of the accounts with no tax withheld, the
losses as the year counts them (``BuyBacks.counted``). By the guidance the losses nothing used yet
are one pool, in the order of time: :math:`U_0` is the loss carried into the year, and

.. math::
    N_h = (G_h - L_h - U_{h-1})^+, \qquad U_h = (L_h + U_{h-1} - G_h)^+

and the advance is the gains rate times :math:`N_h`. ``strict``: :math:`U = 0`, the same half-year's
losses only. ``lenient``: also :math:`W_h`, the loss that the accounts with tax withheld had not
used from January to the end of :math:`h`; by the guidance that takes the assessing officer's
approval, so there it is only said how much it would take off. A set-off that Settings > Tax turns
off is off here too, and without a loss carried on, :math:`U_0 = 0`. The surtax is not in the
advance. A later loss does not lower an advance already due: the annual return does.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.ledger.book import Piece
from app.ledger.bought_back import AGORA
from app.ledger.tax import Indexes, shekels, taxable_ils
from app.planner.capital_gains import LossRules

Losses = Literal["guidance", "lenient", "strict"]
HalfNo = Literal[1, 2]
#: A lot bought before this is under transition rules, a part of its gain at 35% (Form 1325).
OLD = date(2006, 1, 1)
#: The last days before the report is due: a warning.
URGENT_DAYS = 7


@dataclass(frozen=True, slots=True)
class Half:
    """January to June (1) or July to December (2) of a tax year."""

    year: int
    half: HalfNo

    @property
    def start(self) -> date:
        return date(self.year, 6 * self.half - 5, 1)

    @property
    def end(self) -> date:
        return date(self.year, 6, 30) if self.half == 1 else date(self.year, 12, 31)

    @property
    def due(self) -> date:
        """The report's day: the end of the month after."""
        return self.end + timedelta(days=31)

    @property
    def report_by(self) -> date:
        """``due``, or the Thursday before it when it is a Friday or a Saturday: no text read
        moves the date to a later day."""
        return self.due - timedelta(days={4: 1, 5: 2}.get(self.due.weekday(), 0))


def half_of(day: date) -> Half:
    return Half(day.year, 1 if day.month <= 6 else 2)  # noqa: PLR2004 - June


def _before(half: Half) -> Half:
    return half_of(half.start - timedelta(days=1))


def reminders(day: date, ahead: int) -> list[Half]:
    """The half-years whose report is due within ``ahead`` days of ``day``, before it or after
    it: a date missed is still to be reported."""
    now = half_of(day)
    return [h for h in (_before(now), now) if ahead > 0 and abs((h.report_by - day).days) <= ahead]


def report_year(day: date, ahead: int) -> int:
    """The tax year whose papers are wanted on ``day``: the last one until its second report is
    ``ahead`` days late (:func:`reminders`), marked as reported or not."""
    last = _before(half_of(day))
    return last.year if day <= last.due + timedelta(days=ahead) else day.year


@dataclass(frozen=True, slots=True)
class FormRow:
    """A piece by the form's columns, in shekels (None: not known)."""

    piece: Piece
    cost: float | None
    rise: float | None
    adjusted: float | None
    proceeds: float | None
    gain: float | None
    loss: float | None
    #: The index fell, and the loss is less than the form's ``cost - proceeds`` by it.
    fell: bool


def form_row(p: Piece, ix: Indexes) -> FormRow:
    """``p`` on the form (module docstring); ``ix`` is by the law."""
    proceeds, cost, indexed = shekels(p, ix)
    value = taxable_ils(p, ix)
    rise = None if cost is None else max(indexed / cost, 1.0) if cost > 0 else 1.0
    nominal = 0.0 if proceeds is None or cost is None else cost - proceeds
    return FormRow(
        p,
        cost,
        rise,
        None if cost is None or rise is None else cost * rise,
        proceeds,
        None if value is None else max(value, 0.0),
        None if value is None else max(-value, 0.0),
        value is not None and nominal - max(-value, 0.0) >= AGORA,
    )


@dataclass(frozen=True, slots=True)
class Results:
    """A half-year's sales of the accounts with no tax withheld, and the others' unused loss from
    January to its end; all of them 0 or more."""

    gains: float
    losses: float
    withheld_loss: float = 0.0


@dataclass(frozen=True, slots=True)
class Advance:
    """A half-year's set-off."""

    #: The losses set against its gains.
    used: float
    #: What the advance is on.
    net: float
    #: The part of ``net`` a loss of the accounts with tax withheld would take off, with approval.
    with_approval: float


def advances(
    halves: Sequence[Results], carried: float, how: Losses, rules: LossRules
) -> list[Advance]:
    """The half-years of one tax year, in order (module docstring); ``carried`` is the loss it
    started with."""
    pool = carried if how != "strict" and rules.set_off and rules.carry else 0.0
    taken = 0.0  # of the withheld accounts' loss, by an earlier half-year
    out: list[Advance] = []
    for h in halves:
        left = h.gains - (h.losses if rules.set_off else 0.0) - pool
        net = max(left, 0.0)
        pool = 0.0 if how == "strict" else max(-left, 0.0)
        other = min(max(h.withheld_loss - taken, 0.0), net) if rules.set_off else 0.0
        if how == "lenient":
            taken += other
            net -= other
        out.append(Advance(h.gains - net, net, other if how == "guidance" else 0.0))
    return out
