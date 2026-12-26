r"""The employer's shares beside the real portfolio (RM10, ADR 0244): what vested and is still held,
what has not vested, what selling them today would leave, and how much of everything they are.

**An award** is one RSU grant or one ESPP purchase, in units and prices as they count today, after
any split. An RSU vests in the tranches of ``equity_lots.vest_dates``; an ESPP purchase is all the
employee's on its day. What was sold comes off the oldest tranches.

**The tax if sold today** is section 102's, tranche by tranche (``equity_lots.split``): with
:math:`E` the price paid and :math:`R` the reference value (the 30 trading days before the grant,
the purchase day's close), from the 24 months' end the work-income part is
:math:`\min(\max(R - E, 0), \max(S - E, 0))` and the rest is a capital gain; before it, the whole
gain is work income. An award with no :math:`R` (no closes before it) counts the whole gain as work
income. Without a trustee (``3i``, section 102(c)) the discount was taxed at the purchase, and
:math:`S - R` is capital. Settings > Equity links :math:`E` and :math:`R` to the share's currency or
to the CPI (``Link``, ES7).

With :math:`W` and :math:`K` the parts of everything held (:math:`K` no less than 0: a loss is not
counted as a saving, and less the loss that selling the whole portfolio too leaves unused),
:math:`Y` the yearly income and :math:`G` the capital income of that year,

.. math:: T(Y, W, G + K) - T(Y, 0, G)

(``income_tax.year_tax``), so the brackets and the surtax are the joint sale's. With no yearly
income typed it is :math:`47\%\,W + 25\%\,K`, the top rate with no surtax.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal

import numpy as np

from app.indicators.espp_price import add_months, rsu_reference
from app.ledger.allocation import CASH, UNCLASSIFIED, Dimension, Position
from app.ledger.performance import EMPTY, Prices
from app.ledger.risk import shares, top
from app.models import equity as eq
from app.models.bars import date_to_ts, ts_to_date
from app.planner.equity_lots import ESPP, RSU, Lots, RsuPlan, split, vest_dates
from app.planner.equity_rules import CAPITAL_RATE, HOLDING_MONTHS, TOP_RATE
from app.planner.income_tax import DEFAULT_POINTS, tax_year, year_tax

Kind = Literal["rsu", "espp"]
#: The account the employer's shares are in, as a position's.
ACCOUNT = "Employer"


@dataclass(frozen=True, slots=True)
class Award:
    """``price`` is what a unit was bought for (an RSU's is 0), ``sold`` the units sold so far."""

    id: int
    kind: Kind
    symbol: str
    day: date
    units: float
    price: float = 0.0
    vest_years: int = eq.VEST_YEARS
    cliff_months: int = eq.CLIFF_MONTHS
    vest_every: int = eq.VEST_EVERY
    sold: float = 0.0
    #: The day its units and price count as of: a split after it is the user's to correct.
    saved: date = date.max


@dataclass(frozen=True, slots=True)
class Terms:
    """How an ESPP purchase is taxed (Settings > Equity)."""

    track: eq.Track = eq.TRACK
    period_start: eq.PeriodStart = eq.PERIOD_START
    offering_months: int = eq.OFFERING_MONTHS


@dataclass(frozen=True, slots=True)
class Link:
    """For an award whose cost is linked to the CPI: the shekels of a unit of its currency on its
    day, and the CPI's rise since."""

    rate: float
    rise: float


def tranches(a: Award) -> list[tuple[date, float]]:
    """The days ``a`` vests on, in order, and the units of each."""
    if a.kind == "espp":
        return [(a.day, a.units)]
    start = date_to_ts(a.day)
    plan = RsuPlan(
        start,
        vest_years=a.vest_years,
        cliff_months=a.cliff_months,
        vest_every=a.vest_every,
    )
    days, counts = vest_dates(np.array([start], dtype=np.int64), plan)
    each = a.units / int(counts.sum())
    return [(ts_to_date(d), each * n) for d, n in zip(days.tolist(), counts.tolist(), strict=True)]


def splits_since(
    a: Award, splits: Mapping[str, Sequence[tuple[date, float]]], today: date
) -> list[tuple[date, float]]:
    """The splits of ``a``'s symbol its units and price do not count: the closes are rescaled by
    them already."""
    return [(day, ratio) for day, ratio in splits.get(a.symbol, ()) if a.saved < day <= today]


def split_text(a: Award, day: date, ratio: float) -> str:
    """What the user is to do about one."""
    return (
        f"{a.symbol} of {a.day}: Yahoo has a split of {ratio:g} for 1 on {day}, which its units "
        "may not count. Edit it under Employer's shares: correct the units, the price and what "
        "was sold, and tick that they count it"
    )


def vested(a: Award, today: date) -> float:
    """The units that are the employee's by ``today``, sold ones too."""
    return sum(n for day, n in tranches(a) if day <= today)


def held(a: Award, today: date) -> list[tuple[date, float]]:
    """The vested tranches still held: what was sold is the oldest units."""
    left = a.sold
    out: list[tuple[date, float]] = []
    for day, n in tranches(a):
        gone = min(left, n)
        left -= gone
        if day <= today and n - gone > EMPTY:
            out.append((day, n - gone))
    return out


def reference(a: Award, prices: Prices) -> float | None:
    """The 102 reference value of a unit (module docstring); None: the closes do not reach back."""
    day = a.day.toordinal()
    if a.kind == "rsu":
        got = float(rsu_reference(np.array([day]), prices.days, prices.close)[0])
        return None if np.isnan(got) else got
    i = prices.at(day)
    return None if i < 0 else float(prices.close[i])


def capital_from(a: Award, terms: Terms) -> date:
    """The day the 24 months end; without a trustee the purchase."""
    if a.kind == "espp" and terms.track == "3i":
        return a.day
    months = HOLDING_MONTHS
    if a.kind == "espp" and terms.period_start == "offering":
        months -= terms.offering_months
    start = np.array([date_to_ts(a.day)], dtype=np.int64)
    return ts_to_date(int(add_months(start, months)[0]))


def parts(
    a: Award, today: date, prices: Prices, rate: float, terms: Terms, link: Link | None = None
) -> tuple[float, float]:
    """The work income and the capital gain, in shekels, of selling what is held of ``a`` at the
    last close; ``rate`` the shekels of a unit of its currency (``link``: linked to the CPI)."""
    lots = held(a, today)
    if not lots:
        return 0.0, 0.0
    units = np.array([n for _, n in lots])
    each = np.ones(len(lots))
    known = reference(a, prices)
    track_3i = a.kind == "espp" and terms.track == "3i" and known is not None
    close = float(prices.close[-1])
    # No reference: one as high as the price makes all of the gain work income.
    value = close if known is None else known
    since = date_to_ts(capital_from(a, terms))
    # The award's day and today.
    time = np.array([date_to_ts(a.day), date_to_ts(today)], dtype=np.int64)
    zeros = np.zeros(len(lots), dtype=np.int64)
    got = split(
        time,
        np.array([close, close]),
        np.array([rate if link is None else link.rate, rate]),
        Lots(
            kind=zeros + (ESPP if a.kind == "espp" else RSU),
            bar=zeros,
            shares=units,
            paid=each * a.price,
            reference=each * value,
            capital_from=zeros + since,
            track_3i=np.full(len(lots), track_3i),
            spent=each * 0.0,
            start=zeros + date_to_ts(a.day),
            invested=each * 0.0,
        ),
        zeros - 1,
        None if link is None else np.array([1.0, link.rise]),
    )
    return float(got.work.sum()), float(got.capital.sum())


def tax(
    work: float,
    capital: float,
    income: float | None,
    year: int,
    *,
    besides: float = 0.0,
    points: float = DEFAULT_POINTS,
    insurance: bool = True,
) -> float:
    """The tax of ``work`` and ``capital`` in ``year`` (module docstring): on top of the yearly
    ``income`` (None: not typed) and of the capital income ``besides``."""
    gain = max(capital, 0.0)
    if income is None:
        return TOP_RATE * work + CAPITAL_RATE * gain
    table = tax_year(year)
    after, before = (
        year_tax(income, table, one_time=w, capital=k, points=points, by_month=False)
        for w, k in ((work, besides + gain), (0.0, besides))
    )
    owed = after.total - before.total
    return owed if insurance else owed - (after.insurance - before.insurance)


RowKind = Literal["employer", "sector", "currency", "largest", "top5"]


@dataclass(frozen=True, slots=True)
class Cell:
    share: float
    #: Which holding, when it is not the row's.
    name: str | None = None


@dataclass(frozen=True, slots=True)
class Row:
    """One question of the exposure table: the portfolio alone, with what vested, with everything
    (None: nothing there)."""

    kind: RowKind
    name: str | None
    cells: tuple[Cell | None, Cell | None, Cell | None]


def exposure(
    portfolio: Sequence[Position], vested: Sequence[Position], unvested: Sequence[Position]
) -> list[Row]:
    """How much of everything the employer is (``vested`` and ``unvested`` its shares as positions,
    one a symbol each), gross of tax. A fund's own holdings are the fund's."""
    views = [[*portfolio], [*portfolio, *vested], [*portfolio, *vested, *unvested]]
    rows: list[Row] = []

    def add(kind: RowKind, name: str | None, of: Callable[[dict[str, float]], Cell]) -> None:
        a, b, c = (of(s) if s else None for s in by)
        rows.append(Row(kind, name, (a, b, c)))

    questions: tuple[tuple[RowKind, Dimension], ...] = (
        ("employer", "holding"),
        ("sector", "sector"),
        ("currency", "currency"),
    )
    for kind, dimension in questions:
        by = [shares(v, dimension) for v in views]
        for name in dict.fromkeys(p.groups[dimension][0][0] for p in [*vested, *unvested]):
            if name != UNCLASSIFIED:
                add(kind, name, lambda s, n=name: Cell(s.get(n, 0.0)))
    by = [shares(v, "holding", {CASH}) for v in views]
    add("largest", None, lambda s: Cell(s[top(s)[0]], top(s)[0]))
    add("top5", None, lambda s: Cell(sum(s[n] for n in top(s))))
    return rows
