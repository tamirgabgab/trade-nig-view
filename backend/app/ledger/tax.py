r"""The real portfolio's capital-gains tax (XY14 and XY15, ADR 0194): each sold piece's taxable
shekels, and the tax years. One path for all: a sale the rebalancing plan or the simulator
proposes goes through the same :func:`app.ledger.book.sell` and :func:`taxable` as a sale the
ledger recorded.

**A piece** (the units of one lot a sell took, ``book.Piece``), in shekels. A shekel security:
proceeds :math:`P` and cost :math:`C` as recorded, the cost indexed by the CPI
:math:`\hat C = C \cdot I_{\text{sale}} / I_{\text{buy}}`, each day's index the last one
published before it (form 1325, note 4; RM3, ADR 0225), never one worked out inside a month as the
Planner's is. Only inflation after 1993 is exempt (``capital_gains.RULES``), so an earlier buy
counts from the index of 1994-01-01. A dollar security: :math:`P` at the
sale day's Bank of Israel rate :math:`X_s`, :math:`C` the lot's shekel cost (its buy day's rate),
and the exchange rate as the index, :math:`\hat C = C_\$ X_s` (circular 10/2025's annex). With the
user's base ``nominal`` (Settings > Tax), :math:`\hat C = C`. The taxable amount is
``capital_gains.taxable`` (a real gain, a nominal loss, the Moses ruling). A piece whose shekel
cost or sale rate is unknown is left out and counted, never taxed as 0.

**A tax year** closes as ``capital_gains.settle`` does, by the loss rules of Settings > Tax: by the
law, a loss from an asset abroad goes first against the year's gains and dividends from abroad;
the rest against its Israeli gains, then its dividends taxed at no more than 25% (not what an
Israeli fund paid out), returning their Israeli tax; the rest carried forward only. Where an asset
is, and whether it is a fund, is its **issuer**'s (:mod:`app.ledger.securities`), not its
currency's: a share of an Israeli company bought in New York is an Israeli asset. A dividend's
Israeli rate: from an Israeli issuer, or in shekels, the tax withheld is Israel's
(``tax / gross``); from abroad in dollars it was withheld there, and Israel's part is what is
missing up to the dividend rate, :math:`\max(0, d - \text{tax}/\text{gross})`. A loss set against it
returns that part whole before it touches what the foreign tax covers, and the foreign tax left with
nothing to credit it against is shown for the five years after (ADR 0250). The year's estimated
tax is the gains rate times the taxable amount. A manual carried loss (from before the ledger)
enters its year.

**In an account with no Israeli tax withheld** (RM11, ADR 0247) Israel's part of a dividend from
abroad is still to pay, less what the losses took of it; an account with tax withheld paid it
there. **Interest on cash** pays there :math:`\max(0, r_c - \text{tax}/\text{gross})` of its
gross, :math:`r_c` the rate of its currency (Settings > Tax: 25% in dollars, whose index is the
dollar, 15% on shekels that are not linked; the 2025 annual-return guide, fields 21 to 23). No
loss is set against it: the guide allows that for the interest of securities only (field 15).

**The surtax** (section 121B, RM1, ADR 0218), only with the user's income besides the portfolio
:math:`W` (Settings > Tax), typed for the year or for the last one before it (TX5, ADR 0313): with
:math:`H` the year's threshold and :math:`K` the year's taxable gains, its interest and the
dividends no loss was set against,

.. math::
    3\%\,\big[(W + K - H)^+ - (W - H)^+\big] + 2\%\,(K - H)^+

(``income_tax.year_tax``; the 2% is on the income from capital alone above the threshold, as the
Tax Authority's 2026 booklet words it; the inflationary amount is in neither).

**The tax of a sale** :math:`s` (RM1) is what it adds to its year, :math:`Y(\text{year} + s) -
Y(\text{year})` with :math:`Y` the gains' tax less the dividend tax returned, and the surtax: the
year's other sales, its dividends and the carried loss are in it. Below 0 it is what a loss saves.

Not modelled (said on screen): the surtax of a year without an income, an earlier year's foreign tax
credited in a later one, a substantial shareholder's rate, the annual return a carried loss needs,
and a bank's own set-off.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Literal

import numpy as np

from app.data.issuers import Issuer
from app.ledger.book import Holding, Piece, Txn, sell
from app.macro.derived import known_on
from app.macro.series import MacroSeries
from app.planner.capital_gains import LAW, LossRules, Paid, YearResults, settle, taxable
from app.planner.deposits import day_number
from app.planner.income_tax import tax_year, year_tax
from app.planner.inflation import HISTORICAL_FROM

TaxBase = Literal["law", "nominal"]
Rate = Callable[[date], float | None]
#: A sold piece: its sale day, its taxable shekels (None: unknown), whether its issuer is abroad.
Sold = tuple[date, float | None, bool]

#: What the estimate of a year leaves out without the user's income.
NO_SURTAX = (
    "The surtax (3% above the yearly threshold, 2% more on capital income above it): type your "
    "income in Settings > Tax to count it"
)
#: What the estimate leaves out, as the screen lists it.
NOT_MODELLED = (
    "The foreign tax an earlier year left, credited in a later one (section 205A)",
    "A substantial shareholder's 30%",
    "The annual return a carried loss needs",
    "Your bank's own set-off during the year",
    "A lot other than the oldest, when you prove to the assessing officer which one was sold "
    "(regulation 5 of 2002)",
)


@dataclass(frozen=True, slots=True)
class Indexes:
    """What a piece is indexed by: the Bank of Israel's dollar rate of a day, the monthly CPI
    (None without the macro data: a shekel piece is then nominal and the caller warns), the
    base."""

    rate: Rate
    cpi: MacroSeries | None
    base: TaxBase = "law"
    #: How far the CPI is taken to rise after today, for a sale put off (TX3).
    ahead: float = 1.0

    def cpi_rise(self, p: Piece) -> float:
        """The CPI's rise from the piece's buy day to its sale day."""
        return self.rise(p.buy_day, p.day) * self.ahead

    def rise(self, since: date, day: date) -> float:
        """The CPI known on ``day`` over the one known on ``since``, each from 1994 on; 1 without
        a CPI. A day before the first print takes the first."""
        # shortcut: a CPI counts from the 16th (`derived.KNOWN_DAY`); one published early, the
        # 15th being a Friday, a Saturday or a holiday, is a sale of the 15th off by a month.
        if self.cpi is None:
            return 1.0
        days = np.array([day_number(day), day_number(since)])
        known = known_on(self.cpi, np.maximum(days, HISTORICAL_FROM))
        last, first = self.cpi.values[np.maximum(known, 0)]
        return float(last / first)


def shekels(p: Piece, ix: Indexes) -> tuple[float | None, float | None, float]:
    """``p``'s proceeds, cost and indexed cost in shekels (module docstring); the proceeds None
    without the sale day's rate, the cost None when it is unknown."""
    if p.currency == "USD":
        x = ix.rate(p.day)
        proceeds, cost = None if x is None else p.proceeds * x, p.cost_ils
        indexed = p.cost * (x or 0.0)
    else:
        proceeds, cost, indexed = p.proceeds, p.cost, p.cost * ix.cpi_rise(p)
    return proceeds, cost, (cost or 0.0) if ix.base == "nominal" else indexed


def taxable_ils(p: Piece, ix: Indexes) -> float | None:
    """``p``'s taxable shekels (positive a gain, negative a loss); None when its shekel cost or
    its sale day's rate is unknown (module docstring)."""
    proceeds, cost, indexed = shekels(p, ix)
    if proceeds is None or cost is None:
        return None
    return float(taxable(np.array([proceeds]), np.array([cost]), np.array([indexed]))[0])


def sold_pieces(
    held: Holding, units: float, gross: float, fee: float, day: date, ix: Indexes
) -> list[tuple[Piece, float | None]]:
    """The pieces a sale of ``units`` on ``day`` would take, each with its taxable shekels;
    ``held`` stays as it is."""
    copy = replace(held, lots=[replace(lot) for lot in held.lots])
    sale = Txn(0, held.account_id, day, "sell", held.currency, held.symbol, units, gross, fee)
    return [(p, taxable_ils(p, ix)) for p in sell(copy, units, sale)]


@dataclass(frozen=True, slots=True)
class Dividend:
    """A dividend received, in shekels at its day's rate, with Israel's rate on it and the rate
    withheld abroad that Israel credits."""

    day: date
    gross: float
    withheld: float
    israeli_rate: float
    issuer: Issuer
    account_id: int = 0
    symbol: str = ""
    #: Its account withheld no Israeli tax: ``israeli_rate`` of it is still to pay.
    owed: bool = False
    foreign_rate: float = 0.0

    @property
    def paid(self) -> Paid:
        """It as a year's losses see it."""
        at = self.issuer
        return Paid(self.gross, self.israeli_rate, at.abroad, at.israeli_fund, self.foreign_rate)


@dataclass(frozen=True, slots=True)
class Interest:
    """Interest on cash, in shekels at its day's rate, with the rate still to pay in Israel (0 in
    an account that withholds it)."""

    day: date
    gross: float
    withheld: float
    israeli_rate: float
    account_id: int = 0
    currency: str = "ILS"


def dividend_rates(
    currency: str, gross: float, tax: float, dividend_rate: float, issuer: Issuer
) -> tuple[float, float]:
    """The rate of a dividend that Israel kept, and the one withheld abroad that it credits, at
    most ``dividend_rate`` (module docstring)."""
    withheld = tax / gross if gross > 0 else 0.0
    if currency == "ILS" or not issuer.abroad:
        return withheld, 0.0
    credited = min(withheld, dividend_rate)
    return dividend_rate - credited, credited


@dataclass(frozen=True, slots=True)
class TaxYear:
    """One tax year, all in shekels (estimated)."""

    year: int
    gains: float
    losses: float
    net: float
    carried_in: float
    dividends: float
    withheld: float
    against_dividends: float
    refund: float
    taxable: float
    tax: float
    carried_out: float
    #: The tax transactions the ledger records in the year (paid to or refunded by the bank).
    tax_paid: float
    #: Pieces left out (no shekel cost or no rate).
    unknown: int
    #: What the portfolio adds to the surtax (None: not counted for this year).
    surtax: float | None = None
    #: The loss nothing used by the year's end, its own and the carried one, carried on or not.
    left: float = 0.0
    #: What the surtax counts: the taxable gains, the interest and the dividends no loss was set
    #: against.
    capital: float = 0.0
    #: Interest on cash, before tax.
    interest: float = 0.0
    #: Israel's tax on the dividends and the interest whose account withheld none, after the losses.
    owed: float = 0.0
    #: The loss set against each of the year's dividends, in the order they were given.
    spared: tuple[float, ...] = ()
    #: Tax withheld abroad on the dividends that this year credits against nothing.
    foreign_left: float = 0.0

    @property
    def due(self) -> float:
        """The year's tax with what its dividends and interest still owe, the dividend tax it
        returns and the surtax."""
        return self.tax + self.owed - self.refund + (self.surtax or 0.0)


@dataclass(frozen=True, slots=True)
class Income:
    """The user's taxable income besides the portfolio, and the year it was typed for."""

    amount: float
    since: int


def income_of(incomes: Sequence[Income], year: int) -> Income | None:
    """The income ``year`` is counted with: the last one typed up to it; None before the first."""
    return max((i for i in incomes if i.since <= year), key=lambda i: i.since, default=None)


def surtax(income: float, capital: float, year: int) -> float:
    """What ``capital`` income adds to the surtax of ``year`` (module docstring)."""
    table = tax_year(year)
    whole, alone = (year_tax(income, table, capital=k).surtax for k in (capital, 0.0))
    return whole - alone


def years(
    pieces: Iterable[Sold],
    dividends: Sequence[Dividend],
    paid: Iterable[tuple[date, float]],
    carried: tuple[float, int] | None,
    gains_rate: float,
    dividend_rate: float,
    last_year: int,
    rules: LossRules = LAW,
    incomes: Sequence[Income] = (),
    interest: Sequence[Interest] = (),
) -> list[TaxYear]:
    """Every tax year from the first with an event (or the carried loss's) to ``last_year``:
    ``paid`` the ledger's tax rows (day, shekels), ``carried`` a loss from before the ledger and
    the year it enters."""
    taxed: dict[int, YearResults] = {}
    unknown: dict[int, int] = {}
    for day, value, abroad in pieces:
        if value is None:
            unknown[day.year] = unknown.get(day.year, 0) + 1
            continue
        taxed.setdefault(day.year, YearResults()).add(value, abroad)
    paid_by: dict[int, float] = {}
    for day, amount in paid:
        paid_by[day.year] = paid_by.get(day.year, 0.0) + amount
    seen = {*taxed, *unknown, *paid_by, *(d.day.year for d in (*dividends, *interest))}
    if carried is not None and carried[0] > 0:
        seen.add(carried[1])
    if not seen:
        return []
    out: list[TaxYear] = []
    loss = 0.0
    for year in range(min(seen), max(*seen, last_year) + 1):
        if carried is not None and carried[1] == year and rules.set_off and rules.carry:
            loss += max(carried[0], 0.0)
        got = taxed.get(year, YearResults())
        gains, losses = got.gains + got.gains_abroad, got.losses + got.losses_abroad
        mine = [d for d in dividends if d.day.year == year]
        closed = settle(
            got,
            loss,
            [d.paid for d in mine],
            dividend_rate,
            rules,
        )
        cash = [i for i in interest if i.day.year == year]
        received, earned = sum(d.gross for d in mine), sum(i.gross for i in cash)
        # A rule that returns no dividend tax leaves the dividends taxed whole.
        spared = returned = (0.0,) * len(mine)
        if rules.dividends and rules.set_off:
            spared, returned = closed.spared, closed.returned
        back = list(zip(mine, returned, strict=True))
        # A loss that used every dividend leaves 0, or a rounding error below it.
        capital = max(closed.taxable + received - sum(spared), 0.0) + earned
        income = income_of(incomes, year)
        out.append(
            TaxYear(
                year=year,
                gains=gains,
                losses=losses,
                net=gains + losses,
                carried_in=loss,
                dividends=received,
                withheld=sum(d.withheld for d in mine),
                against_dividends=closed.against_dividends,
                refund=sum(r for d, r in back if not d.owed),
                taxable=closed.taxable,
                tax=closed.taxable * gains_rate,
                carried_out=closed.carried,
                tax_paid=paid_by.get(year, 0.0),
                unknown=unknown.get(year, 0),
                surtax=None if income is None else surtax(income.amount, capital, year),
                left=closed.left if rules.set_off else -losses,
                capital=capital,
                interest=earned,
                owed=sum(max(d.gross * d.israeli_rate - r, 0.0) for d, r in back if d.owed)
                + sum(i.gross * i.israeli_rate for i in cash),
                spared=spared,
                foreign_left=closed.foreign_left,
            )
        )
        loss = closed.carried
    return out


@dataclass(frozen=True, slots=True)
class Added:
    """What a sale adds to a tax year; every number below 0 is a saving."""

    year: int
    tax: float
    #: Its parts: the gains' tax, the dividend tax a used loss no longer takes off, the surtax.
    gains: float
    dividends: float
    surtax: float | None
    #: The loss the year hands on, with the sale.
    carried_out: float
    #: What the sale adds to the loss nothing uses in the year, carried on or not.
    left: float


@dataclass(frozen=True, slots=True)
class Taxed:
    """What the taxed accounts realized over the years, and how a year of it is taxed."""

    pieces: Sequence[Sold]
    dividends: Sequence[Dividend]
    paid: Sequence[tuple[date, float]]
    carried: tuple[float, int] | None
    gains_rate: float
    dividend_rate: float
    rules: LossRules = LAW
    incomes: Sequence[Income] = ()
    interest: Sequence[Interest] = ()

    def years(self, last_year: int, sold: Sequence[Sold] = ()) -> list[TaxYear]:
        """The tax years (:func:`years`), with ``sold`` sold as well."""
        return years(
            [*self.pieces, *sold],
            self.dividends,
            self.paid,
            self.carried,
            self.gains_rate,
            self.dividend_rate,
            last_year,
            self.rules,
            self.incomes,
            self.interest,
        )

    def year(self, year: int, sold: Sequence[Sold] = ()) -> TaxYear:
        """The tax year ``year``, with ``sold`` sold as well."""
        # A piece worth 0 keeps the year in the answer when nothing else happened in it.
        nothing: Sold = (date(year, 1, 1), 0.0, False)
        return next(y for y in self.years(year, [nothing, *sold]) if y.year == year)

    def added(self, year: int, sold: Sequence[Sold]) -> Added:
        """The tax of ``sold``, all of ``year``: the year with them less the year without
        (module docstring)."""
        before, after = self.year(year), self.year(year, sold)
        return Added(
            year,
            after.due - before.due,
            after.tax - before.tax,
            (before.refund - before.owed) - (after.refund - after.owed),
            None if after.surtax is None or before.surtax is None else after.surtax - before.surtax,
            after.carried_out,
            after.left - before.left,
        )
