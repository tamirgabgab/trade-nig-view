r"""A loss whose security was bought again near its sale (RM2, ADR 0222).

No official text sets a number of days: the assessing officer may refuse a loss when improperly
lowering the tax was one of the sale's main purposes (section 86, circular 10/2025 §5). So the days
are the user's own caution (Settings > Tax, 7 at first), and so is what is done with such a loss
(``Rule``).

**The units bought again.** For a piece of :math:`u` units sold on day :math:`D` at a loss, and the
units :math:`b_p` of each purchase :math:`p` of its symbol (a day's buys in one real account),

.. math::
    r = \sum_{|d_p - D| \le n,\ p \ne p_{\text{own}}} \max(b_p - s_p - m_p,\ 0), \qquad
    \text{share} = \min(r / u,\ 1)

with :math:`s_p` the units of the purchase already sold by the end of day :math:`D` (a lot bought
and sold inside the days replaces nothing), and :math:`m_p` the ones an earlier loss was matched
with: a unit bought replaces one unit sold, the day's largest loss a unit first (RM11), whatever
the order its sales were typed in. The piece's own purchase is out: what is left of it was
not bought *again*. The **loss at risk** is the share of the piece's loss.

A sale tried out today knows the buys until today, not a later one.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from itertools import groupby
from typing import Literal

from app.ledger.book import Piece, Txn
from app.ledger.tax import Sold
from app.planner.capital_gains import LENIENT, STRICT, LossRules

#: A loss at risk is counted as any other, counted and marked, or not counted.
Rule = Literal["count", "mark", "exclude"]
#: A loss below this (shekels) is a rounding error, and is matched with nothing.
AGORA = 0.005


def rule_of(losses: LossRules) -> Rule:
    """The rule each mode of Settings > Tax stands for, until the user picks one."""
    if not losses.dividends:  # two of the rules are about the dividends' tax alone
        losses = replace(losses, funds=False, pro_rata_credit=False)
    if losses == STRICT or not losses.set_off:
        return "exclude"
    return "count" if losses == LENIENT else "mark"


@dataclass(frozen=True, slots=True)
class Row:
    """A piece sold, with what it is to the tax."""

    piece: Piece
    #: Its taxable shekels (None: unknown).
    taxable: float | None
    #: Its issuer is outside Israel.
    abroad: bool
    #: Sold in an exempt account: never taxed, but its units are gone.
    exempt: bool = False


@dataclass(frozen=True, slots=True)
class Counted:
    """The taxed pieces as ``tax.Taxed`` takes them."""

    #: By the rule.
    sold: list[Sold]
    #: With no loss at risk counted.
    without: list[Sold]
    #: With every loss counted.
    whole: list[Sold]
    #: Each loss at risk: its symbol, its sale's day and its shekels, above 0 (none under
    #: ``count``).
    risks: list[tuple[str, date, float]]
    #: Of each of ``sold``, the row it is of (WV8 explains them).
    of: list[Row] = field(default_factory=list[Row], compare=False)

    @property
    def at_risk(self) -> float:
        return sum(loss for _, _, loss in self.risks)


@dataclass(frozen=True)
class BuyBacks:
    """The buys of every real account, and what the user's settings do with a loss near one."""

    txns: Iterable[Txn]
    rule: Rule
    days: int
    #: The units of each account's buys of a symbol on a day.
    _bought: dict[tuple[str, date], dict[int, float]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        bought: dict[tuple[str, date], dict[int, float]] = defaultdict(lambda: defaultdict(float))
        for t in sorted(self.txns, key=lambda t: t.account_id):
            if t.kind in {"buy", "opening_lot"}:
                bought[t.symbol or "", t.day][t.account_id] += t.units or 0.0
        object.__setattr__(self, "_bought", dict(bought))

    def shares(self, rows: Sequence[Row]) -> list[float]:
        """Of each row's units, the share bought again (module docstring), in the sales' order."""
        # shortcut: units are as traded, so a split inside the days is not adjusted for; and the
        # ledger has no hours, so units bought again on their lot's own day, in its account, are
        # that lot's.
        out = [0.0] * len(rows)
        spent: dict[tuple[str, date, int], float] = defaultdict(float)  # sold, or matched
        order = sorted(range(len(rows)), key=lambda i: rows[i].piece.day)
        for _, sales in groupby(order, key=lambda i: rows[i].piece.day):
            same_day = list(sales)
            for i in same_day:
                p = rows[i].piece
                spent[p.symbol, p.buy_day, p.account_id] += p.units
            # Losses the same to nine digits keep the sales' order: their last bits say nothing.
            for i in sorted(
                same_day,
                key=lambda i: float(f"{(rows[i].taxable or 0.0) / rows[i].piece.units:.9g}"),
            ):
                if rows[i].exempt or (rows[i].taxable or 0.0) > -AGORA:
                    continue
                p = rows[i].piece
                left = p.units
                for k in range(-self.days, self.days + 1):
                    day = p.day + timedelta(days=k)
                    for account, units in self._bought.get((p.symbol, day), {}).items():
                        if (day, account) == (p.buy_day, p.account_id):
                            continue
                        purchase = (p.symbol, day, account)
                        take = min(left, max(units - spent[purchase], 0.0))
                        spent[purchase] += take
                        left -= take
                out[i] = 1.0 - left / p.units
        return out

    def counted(self, rows: Sequence[Row], before: Sequence[Row] = ()) -> Counted:
        """``rows`` for the tax, the sales of ``before`` made as well. When a loss of ``before``
        is not counted and ``rows`` sell the units that had replaced it, it counts again: it is
        then in the answer too, so the year moves as if ``rows`` were written in the ledger."""
        if self.rule == "count":
            of = [r for r in rows if not r.exempt]
            whole = [(r.piece.day, r.taxable, r.abroad) for r in of]
            return Counted(whole, whole, whole, [], of)
        symbols = {r.piece.symbol for r in rows}
        earlier = [r for r in before if r.piece.symbol in symbols]
        shares = self.shares([*earlier, *rows])
        whole: list[Sold] = []
        without: list[Sold] = []
        risks: list[tuple[str, date, float]] = []
        of: list[Row] = []
        if self.rule == "exclude":
            for r, was, now in zip(earlier, self.shares(earlier), shares, strict=False):
                if now < was and r.taxable is not None:
                    whole.append((r.piece.day, r.taxable * (was - now), r.abroad))
                    of.append(r)
            without += whole
        for r, share in zip(rows, shares[len(earlier) :], strict=True):
            if r.exempt:
                continue
            day, value = r.piece.day, r.taxable
            of.append(r)
            whole.append((day, value, r.abroad))
            without.append((day, value if value is None else value * (1.0 - share), r.abroad))
            if value is not None and share > 0.0:
                risks.append((r.piece.symbol, day, -value * share))
        return Counted(without if self.rule == "exclude" else whole, without, whole, risks, of)
