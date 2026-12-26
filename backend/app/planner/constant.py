"""The apartment against the market when every rate is constant (CR1, ADR 0277).

Compare runs on paths: history's, a world's, or an assumed one, day by day. Here every rate is one
number, so the whole comparison is a sum of flows, each grown at one rate, and a change of any
input answers at once. The numbers are not a second opinion on the engines: on assets priced once a
month at these rates ``app.planner.scenario`` gives the same end values to rounding
(``tests/unit/planner/test_constant.py``), and on daily ones it differs by the calendar alone.

**Months** :math:`k = 0..T` run from the purchase to the sale (the first deposit can come before:
:math:`k < 0`). A yearly rate :math:`x` is the monthly factor :math:`(1 + x)^{1/12}`: :math:`M` the
market with its dividends, :math:`G` the apartment's value, :math:`I` the CPI.

**The apartment** is ``app.planner.home`` on these constants: value :math:`P G^k`, the CPI
:math:`I^k`, a rent index of its own. It spends
:math:`h_0 = E + C` (equity and purchase costs) and
:math:`h_k = \\text{payment}_k + \\text{owner costs}_k - \\text{rent}_k`.

**The same money** (``app.planner.scenario``). With own deposits :math:`a_k` beside the apartment
and :math:`b_k` in the market option, both spend :math:`\\max(h_k + a_k,\\ b_k,\\ 0)` in every month
before the last (and what either puts in on another day of the month, :math:`o_k`, whole). So the
market option's account gets all of it and the apartment's gets
:math:`h_k` less: **the two accounts differ by the apartment's flows alone**, and with no fees and
no taxes

.. math::
    A - B = \\text{net worth}_T - \\sum_{k=0}^{T} h_k\\,M^{T-k}

(month :math:`T`'s bill is paid in cash: :math:`M^0`). For one unlinked fixed-rate loan each part of
the sum is a geometric series, :math:`\\sum_{k=1}^{T} a^k b^{T-k} = a\\,(a^T - b^T)/(a - b)`, and
:math:`T a^T` when :math:`a = b`.

**An account** buys a lot of :math:`c_j = A_j (1 - \\delta)` shekels each month it gets money, worth
:math:`c_j / (1 + \\beta)` after the buy commission. A month :math:`k` takes the fee share
:math:`\\varphi_k = \\min(V_k \\mu' + F,\\ V_k) / V_k` of the account's value :math:`V_k` (after the
deposit; :math:`1 - \\mu' = (1 - \\mu)^{1/12}`), then grows: with a dividend yield :math:`y` inside
the market's return, :math:`D = (1 + y)^{1/12}`, the price grows by :math:`p = M / D` and the units
by :math:`g = 1 + (1 - \\tau_d)(D - 1)`, the dividend after its tax bought back. Per shekel a lot is
worth in month :math:`k`, going back from :math:`T`:

.. math::
    \\text{end}_k &= (1 - \\varphi_k)\\,p g\\ \\text{end}_{k+1} \\\\
    \\text{fees}_k &= \\varphi_k + (1 - \\varphi_k)\\,p g\\ \\text{fees}_{k+1} \\\\
    \\text{back}_k &= (1 - \\varphi_k)\\big(p (g - 1)\\,J^{T-k-1} + p g\\ \\text{back}_{k+1}\\big)

from :math:`\\text{end}_T = 1` and zeros: what is left of it, what it paid in fees, and what its
dividends bought back, each purchase linked by the index :math:`J` (the CPI, or 1). A lot's taxable
result and the tax on their sum are ``app.planner.market``'s, the caps of the law included, so the
model is a sum over lots and not one power series.

**The parts of the answer** (:func:`parts`) are the terms of the sum above, each grown to the end at
the market's rate, plus what the fees and the taxes took from B's account less what they took from
A's. They add up to :math:`A - B` exactly: an account without fees and taxes ends with
:math:`\\sum_j A_j M^{T-j}`, and each layer is the difference it makes, in the order fees, dividend
tax, gains tax, surtax.

**Refinancing** (not in the engines): after the payment of month :math:`R` every track still running
is borrowed again for the months it has left, its rate moved by a constant, at a cost of a share of
the balance, paid like that month's bill. It is a variable track whose one reset is at :math:`R`.

**The surtax** (not in the engines): ``app.planner.income_tax``'s, in the year of the sale, on what
the sale adds to another income: the account's taxable gain, and the apartment's when its sale is
not exempt and its price is above :data:`HOME_SURTAX_FROM`. Dividends of the way are left out.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

import numpy as np

from app.models.bars import FloatArray, IntArray
from app.planner.capital_gains import taxable as law_taxable
from app.planner.deposits import add_months, day_number
from app.planner.home import HomePlan, HomeResult, HomeSeries, basis, betterment_gain, run_home
from app.planner.income_tax import added_tax, assumed, tax_year
from app.planner.market import MAX_FEE_FRACTION, Fees, TaxBase, Taxes
from app.planner.mortgage import RateKind
from app.planner.scenario import yearly_return

#: An apartment's gain joins the surtax's income only when it sells above this, and only the part
#: that is not exempt. Second-hand (accountants' and lawyers' pages; one says 5,385,285, and one
#: that a 2026 proposal drops the condition), not read in the law: the screen says so.
HOME_SURTAX_FROM = 5_382_285.0


@dataclass(frozen=True, slots=True)
class Terms:
    """What an option's account pays: its fees, and its taxes charged at the end."""

    fees: Fees = field(default_factory=Fees)
    taxes: Taxes = field(default_factory=Taxes)


@dataclass(frozen=True, slots=True)
class Refinance:
    #: After this month's payment.
    month: int
    #: Added to every running track's yearly rate.
    shift: float
    #: A share of the balance.
    cost: float = 0.0


@dataclass(frozen=True, slots=True)
class Case:
    """The two options at constant yearly rates. The home's tracks are fixed-rate ones."""

    home: HomePlan
    appreciation: float
    inflation: float
    rent_growth: float
    #: The market's whole return, and the dividend yield that is part of it.
    market: float
    dividend: float = 0.0
    #: The account beside the apartment, and the market option's.
    beside: Terms = field(default_factory=Terms)
    against: Terms = field(default_factory=Terms)
    #: Each option's own deposits by month from the purchase (before it: negative).
    beside_deposits: Mapping[int, float] = field(default_factory=dict[int, float])
    against_deposits: Mapping[int, float] = field(default_factory=dict[int, float])
    #: What both spend on days that are not the apartment's month dates: flows of different days
    #: do not offset each other, so each of those days adds its larger deposit.
    other_days: Mapping[int, float] = field(default_factory=dict[int, float])
    refinance: Refinance | None = None
    #: Other taxable income of the sale's year: with it the surtax is charged.
    income: float | None = None


@dataclass(frozen=True, slots=True)
class Grown:
    """An account at the end."""

    #: After the sell commission.
    proceeds: float
    #: The taxable result of all its lots, and the tax on it.
    gain: float
    tax: float


def monthly(rate: float) -> float:
    return (1.0 + rate) ** (1.0 / 12.0)


def powers(rate: float, k: IntArray) -> FloatArray:
    """The yearly ``rate``'s growth over ``k`` months."""
    return np.power(monthly(rate), k, dtype=np.float64)


def series(case: Case) -> HomeSeries:
    """The apartment's monthly series at the case's rates."""
    plan, move = case.home, case.refinance
    k = np.arange(max([plan.months, *(t.months for t in plan.tracks)]) + 1)
    anchor = np.zeros(len(k)) if move is None else np.where(k >= move.month, move.shift, 0.0)
    return HomeSeries(
        value=powers(case.appreciation, k),
        cpi=powers(case.inflation, k),
        anchor=anchor,
        rent=powers(case.rent_growth, k),
    )


def apartment(case: Case) -> tuple[HomeResult, FloatArray]:
    """The apartment, and what it spends in each month :math:`h_0 .. h_T`."""
    plan, move = case.home, case.refinance
    if move is not None:
        moved = [replace(t, kind=RateKind.VARIABLE, reset_months=move.month) for t in plan.tracks]
        plan = replace(plan, tracks=moved)
    home = run_home(plan, series(case))
    spent = home.payment + home.costs - home.rent
    spent[0] = plan.equity + home.purchase_costs
    if move is not None and move.month < plan.months:
        spent[move.month] += move.cost * home.balance[move.month]
    return home, spent


def grow(money: FloatArray, case: Case, terms: Terms) -> Grown:
    """An account that gets ``money[k]`` in month :math:`k` and is sold after the last."""
    fees, taxes, n = terms.fees, terms.taxes, len(money)
    paid = monthly(case.dividend)
    price = monthly(case.market) / paid
    more = (1.0 - taxes.dividend) * (paid - 1.0)  # the units a month's dividend buys back
    up = price * (1.0 + more)
    linked = taxes.base in (TaxBase.REAL, TaxBase.LAW)
    index = monthly(case.inflation) if linked else 1.0
    cost = money * (1.0 - fees.deposit)
    lots = cost / (1.0 + fees.buy)
    management = 1.0 - (1.0 - fees.management) ** (1.0 / 12.0)

    share = [0.0] * n
    value = 0.0
    for k, bought in enumerate(lots.tolist()):
        value += bought
        if value > 0.0:
            share[k] = min(management + fees.monthly / value, MAX_FEE_FRACTION)
        value *= (1.0 - share[k]) * up

    per = np.empty((4, n))  # per shekel of a lot in month k, back from the end
    end, taken, back, back_linked = 1.0, 0.0, 0.0, 0.0
    for k in range(n - 1, -1, -1):
        keep = 1.0 - share[k]
        end = keep * up * end
        taken = share[k] + keep * up * taken
        back = keep * (price * more + up * back)
        back_linked = keep * (price * more * index ** (n - k - 1) + up * back_linked)
        per[:, k] = (end, taken, back, back_linked)

    kept = (1.0 - fees.sell) * lots * per[0]
    sold = kept + lots * per[1]
    indexed = cost * index ** np.arange(n, 0, -1) + lots * per[3]
    if taxes.base is TaxBase.LAW:
        gain = float(law_taxable(sold, cost + lots * per[2], indexed).sum())
    else:
        gain = float((sold - indexed).sum())
    return Grown(
        proceeds=float(kept.sum()),
        gain=gain,
        tax=taxes.gains * gain if gain > 0.0 or taxes.shield else 0.0,
    )


def _surtax(case: Case, capital: float) -> float:
    if case.income is None or capital <= 0.0:
        return 0.0
    sold = add_months(case.home.start, case.home.months)
    year = tax_year(sold.year, assumed(case.inflation * 100.0))
    return added_tax(case.income, year, capital=capital).surtax


def _home_gain(case: Case, home: HomeResult) -> float:
    """The apartment's gain that joins the surtax's income."""
    value, plan = float(home.value[-1]), case.home
    if case.income is None or value <= HOME_SURTAX_FROM:
        return 0.0
    cost, bought = basis(plan, home.purchase_costs)
    return betterment_gain(
        plan.betterment,
        value=value,
        net_sale=value * (1.0 - plan.selling),
        indexed_cost=cost * (1.0 + case.inflation) ** (plan.months / 12.0),
        bought=bought,
        sold=home.dates[-1],
    )


@dataclass(frozen=True, slots=True)
class Outcome:
    """Both options at the end, and the money each account got by month."""

    home: HomeResult
    spent: FloatArray
    #: The months before the purchase (own deposits only).
    lead: int
    beside_money: FloatArray
    against_money: FloatArray
    beside: Grown
    against: Grown
    beside_surtax: float
    against_surtax: float

    @property
    def apartment(self) -> float:
        """The apartment option's end value."""
        cash = float(self.home.net_worth[-1]) - float(self.spent[-1])
        return cash + self.beside.proceeds - self.beside.tax - self.beside_surtax

    @property
    def market(self) -> float:
        """The market option's end value (what both put in is ``against_money``)."""
        return self.against.proceeds - self.against.tax - self.against_surtax

    @property
    def difference(self) -> float:
        return self.apartment - self.market


def run(case: Case) -> Outcome:
    """Both options on the same money (see the module docstring)."""
    home, spent = apartment(case)
    months = case.home.months
    owned = case.beside_deposits, case.against_deposits, case.other_days
    lead = max([0, *(-k for deposits in owned for k in deposits)])

    def by_month(deposits: Mapping[int, float]) -> FloatArray:
        out = np.zeros(lead + months)
        for k, amount in deposits.items():
            if k < months:  # sold by then
                out[lead + k] += amount
        return out

    flows = np.concatenate((np.zeros(lead), spent[:-1]))
    own, other, apart = (by_month(deposits) for deposits in owned)
    against = np.maximum(np.maximum(flows + own, other), 0.0) + apart
    beside = against - flows
    grown = grow(beside, case, case.beside), grow(against, case, case.against)
    return Outcome(
        home=home,
        spent=spent,
        lead=lead,
        beside_money=beside,
        against_money=against,
        beside=grown[0],
        against=grown[1],
        beside_surtax=_surtax(case, max(grown[0].gain, 0.0) + _home_gain(case, home)),
        against_surtax=_surtax(case, grown[1].gain),
    )


def returns(case: Case, out: Outcome) -> tuple[float | None, float | None]:
    """The yearly return of each option on the money both put in (their XIRR on month dates)."""
    n = len(out.against_money)
    days = np.array([day_number(add_months(case.home.start, k - out.lead)) for k in range(n + 1)])
    return (
        yearly_return(days, np.append(-out.against_money, out.apartment)),
        yearly_return(days, np.append(-out.against_money, out.market)),
    )


def parts(case: Case, out: Outcome) -> dict[str, float]:
    """The terms of the apartment's end value less the market's, which add up to it (see the
    module docstring); one that is zero is left out."""
    home, plan, months = out.home, case.home, case.home.months
    grown = powers(case.market, np.arange(months, -1, -1))
    value, balance = float(home.value[-1]), float(home.balance[-1])
    refinanced = out.spent - (home.payment + home.costs - home.rent)
    refinanced[0] = 0.0

    def layers(money: FloatArray, terms: Terms, end: Grown, surtax: float) -> FloatArray:
        """What the fees, the dividend tax, the gains tax and the surtax took of an account."""
        whole = float(money @ powers(case.market, np.arange(len(money), 0, -1)))
        untaxed = replace(terms, taxes=replace(terms.taxes, dividend=0.0))
        after_fees = grow(money, case, untaxed).proceeds
        return np.array([whole - after_fees, after_fees - end.proceeds, end.tax, surtax])

    took = layers(out.against_money, case.against, out.against, out.against_surtax)
    took -= layers(out.beside_money, case.beside, out.beside, out.beside_surtax)
    found = {
        "sale": value * (1.0 - plan.selling),
        "loan": -balance * (1.0 + plan.early_repayment),
        "betterment_tax": -float(home.betterment[-1]),
        "purchase": -float(out.spent[0] * grown[0]),
        "payments": -float(home.payment @ grown),
        "refinance": -float(refinanced @ grown),
        "owner_costs": -float(home.costs @ grown),
        "rent": float(home.rent @ grown),
        **dict(zip(("fees", "dividend_tax", "gains_tax", "surtax"), took.tolist(), strict=True)),
    }
    return {name: v for name, v in found.items() if v != 0.0}
