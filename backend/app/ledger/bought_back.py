r"""A loss whose security was bought again near its sale (RM2, ADR 0220).

No official text sets a number of days: the assessing officer may refuse a loss when improperly
lowering the tax was one of the sale's main purposes (section 86, circular 10/2025 §5). So the days
are the user's own caution (Settings > Tax, 7 at first), and so is what is done with such a loss
(``Rule``).

**The units bought again.** For a piece of :math:`u` units sold on day :math:`D` at a loss, and the
units :math:`b_d` of its symbol bought on day :math:`d` in any real account,

.. math::
    r = \sum_{|d - D| \le n,\ d \ne d_{\text{buy}}} \max(b_d - s_d - m_d,\ 0), \qquad
    \text{share} = \min(r / u,\ 1)

with :math:`s_d` the units of day :math:`d`'s lots already sold by the end of day :math:`D` (a
lot bought and sold inside the days replaces nothing), and :math:`m_d` the ones an earlier loss was
matched with: a unit bought replaces one unit sold. The piece's own buy day is out: what is left of
the same purchase was not bought *again*. The **loss at risk** is the share of the piece's loss.

A sale tried out today knows the buys until today, not a later one.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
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
    #: Each loss at risk: its sale's day and its shekels, above 0 (none under ``count``).
    risks: list[tuple[date, float]]

    @property
    def at_risk(self) -> float:
        return sum(loss for _, loss in self.risks)


@dataclass(frozen=True)
class BuyBacks:
    """The buys of every real account, and what the user's settings do with a loss near one."""

    txns: Iterable[Txn]
    rule: Rule
    days: int
    _bought: dict[tuple[str, date], float] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        bought: dict[tuple[str, date], float] = defaultdict(float)
        for t in self.txns:
            if t.kind in {"buy", "opening_lot"}:
                bought[t.symbol or "", t.day] += t.units or 0.0
        object.__setattr__(self, "_bought", dict(bought))

    def shares(self, rows: Sequence[Row]) -> list[float]:
        """Of each row's units, the share bought again (module docstring), in the sales' order."""
        # shortcut: units are as traded, so a split inside the days is not adjusted for.
        out = [0.0] * len(rows)
        matched: dict[tuple[str, date], float] = defaultdict(float)
        for i in sorted(range(len(rows)), key=lambda i: rows[i].piece.day):
            p = rows[i].piece
            if rows[i].exempt or (rows[i].taxable or 0.0) > -AGORA:
                continue
            left = p.units
            for k in range(-self.days, self.days + 1):
                key = (p.symbol, p.day + timedelta(days=k))
                if key not in self._bought or key[1] == p.buy_day:
                    continue
                gone = sum(
                    q.piece.units
                    for q in rows
                    if (q.piece.symbol, q.piece.buy_day) == key and q.piece.day <= p.day
                )
                take = min(left, max(self._bought[key] - gone - matched[key], 0.0))
                matched[key] += take
                left -= take
            out[i] = 1.0 - left / p.units
        return out

    def counted(self, rows: Sequence[Row], before: Sequence[Row] = ()) -> Counted:
        """``rows`` for the tax, the sales of ``before`` made as well."""
        symbols = {r.piece.symbol for r in rows}
        earlier = [r for r in before if r.piece.symbol in symbols]
        shares = (
            [0.0] * len(rows)
            if self.rule == "count"
            else self.shares([*earlier, *rows])[len(earlier) :]
        )
        whole: list[Sold] = []
        without: list[Sold] = []
        risks: list[tuple[date, float]] = []
        for r, share in zip(rows, shares, strict=True):
            if r.exempt:
                continue
            day, value = r.piece.day, r.taxable
            whole.append((day, value, r.abroad))
            without.append((day, value if value is None else value * (1.0 - share), r.abroad))
            if value is not None and share > 0.0:
                risks.append((day, -value * share))
        return Counted(without if self.rule == "exclude" else whole, without, risks)
