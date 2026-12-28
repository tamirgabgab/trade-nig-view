"""The market account: deposits buy a mix of assets, fees and dividend tax along the way, one
sale at the end. Pure arithmetic on arrays; ``app.planner.data`` loads the inputs.

**Notation.** Asset :math:`a` has daily bars :math:`s = 0, 1, \\dots` with close :math:`C_s`,
dividend factor :math:`f_s` (adjusted close over close), and :math:`x_s`, the shekels per unit of
its currency (1 with FX off or for a shekel asset). Deposit :math:`j` of :math:`A_j` shekels on
day :math:`d_j` buys asset :math:`a` at its first bar :math:`i` on or after :math:`d_j`.

**A purchase.** With deposit fee :math:`\\delta`, weight :math:`w_a` and buy commission
:math:`\\beta`: the money :math:`m = A_j (1 - \\delta) w_a` pays a trade of :math:`m/(1 + \\beta)`
plus its commission. At fill price :math:`p` (``app.planner.fills``) the lot holds
:math:`q_0 = m / ((1 + \\beta)\\,p\\,x_i)` units, at a cost basis of :math:`m`.

**Dividends.** On bar :math:`s` the gross growth of units from reinvested dividends is
:math:`r_s = (f_s / f_{s-1})\\,(1 + y)^{\\Delta_s/365.25}` (:math:`y` is an assumed yearly yield
for price-only series, :math:`\\Delta_s` the days since the previous bar). After the dividend tax
:math:`\\tau_d`, units grow by :math:`g_s = 1 + (1 - \\tau_d)(r_s - 1)`;
:math:`G_s = \\prod_{k \\le s} g_k`. The net dividend reinvested is a new purchase, so it joins the
cost basis: :math:`q_{s-1} (g_s - 1) C_s x_s` shekels.

**Account fees.** At each month end :math:`m` the account is worth :math:`V_m` and pays
:math:`\\min(V_m, V_m (1 - (1 - \\mu)^{1/12}) + F)` (yearly management fee :math:`\\mu`, monthly
fee :math:`F`) by selling the fraction :math:`\\varphi_m` of every lot. These sales are proceeds
like any other; the fee itself is not deductible.

**At the end** (bar :math:`T`): lot value :math:`q_T C_T x_T`; proceeds after the sell commission
:math:`\\sigma`: :math:`(1 - \\sigma)` of it. The taxable gain of a lot is everything it sold minus
everything it bought, the costs optionally indexed:

.. math::
    \\text{gain}_j = (1 - \\sigma)\\,q_T C_T x_T + \\text{fees paid}_j
        - \\Big(m\\,\\frac{I_T}{I_i} + \\sum_s \\text{reinvested}_s \\frac{I_T}{I_s}\\Big)

with :math:`I \\equiv 1` (nominal), the CPI (real) or :math:`x` (linked to the currency). The tax
is :math:`\\tau \\max(\\sum_j \\text{gain}_j, 0)`: a loss in one lot offsets a gain in another. All
of it is charged at the end (a simplification: the gains of the fee sales are taxed then too).

**By the law** (M4, ADR 0096): the index is the CPI for a shekel asset and :math:`x` for a foreign
one (section 88's "index"), and a lot's result follows ``app.planner.capital_gains.taxable``: a
nominal gain is taxed on its real part only, a loss is the nominal one. **A tax shield** (the
user's simplification): the tax is :math:`\\tau \\sum_j \\text{gain}_j` even when negative, so a
loss is worth its tax. **Tax withheld abroad** :math:`w_a` on a foreign asset's dividends is
credited against Israel's (section 204 caps the credit at Israel's tax), so the dividend loses
:math:`\\max(\\tau_d, w_a)`. **Taxed as it goes**, each year, is ``app.planner.tax_years``.
"""

from __future__ import annotations

import calendar
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING

import numpy as np

from app.models.bars import FloatArray, IntArray
from app.models.planner import DIVIDEND_TAX_PCT, GAINS_TAX_PCT
from app.planner.capital_gains import LAW, LossRules
from app.planner.capital_gains import taxable as law_taxable
from app.planner.deposits import Deposit, day_number
from app.planner.fills import FillMode, Granularity, fill_prices
from app.planner.inflation import CpiPath
from app.planner.xirr import xirr

if TYPE_CHECKING:
    from app.planner.deposit_rules import Averaging, Glide

DAYS_PER_YEAR = 365.25
MAX_FEE_FRACTION = 1.0 - 1e-9  # keeps the logarithm of the fee factor finite
#: An end date this many days past an asset's last bar still sells on that bar (a weekend, a
#: holiday); later than that the asset has stopped trading and the plan is refused.
MAX_STALE_DAYS = 7


class TaxBase(StrEnum):
    NOMINAL = "nominal"
    REAL = "real"
    CURRENCY = "currency"
    #: The CPI for a shekel asset, the exchange rate for a foreign one, with the law's caps.
    LAW = "law"


class TaxTiming(StrEnum):
    #: Everything at the end (the simplification the account always made).
    END = "end"
    #: As it goes: each year's realized gains and losses (``app.planner.tax_years``).
    YEARLY = "yearly"


@dataclass(frozen=True, slots=True)
class AssetData:
    """One asset of the mix: its daily bars and the shekel rate of its currency on each bar."""

    symbol: str
    weight: float
    days: IntArray
    open: FloatArray
    high: FloatArray
    low: FloatArray
    close: FloatArray
    #: Adjusted close over close (1 everywhere for a series without dividends).
    factor: FloatArray
    fx: FloatArray
    dividend_yield: float = 0.0
    #: The tax withheld abroad on its dividends (a fraction), credited against Israel's.
    withheld: float = 0.0
    #: Priced in a foreign currency: by the law its index is the exchange rate (``fx``).
    foreign: bool = False
    #: Its issuer is outside Israel, or it is an Israeli mutual fund (RM0: a year's losses).
    abroad: bool = False
    fund: bool = False


@dataclass(frozen=True, slots=True)
class Fees:
    deposit: float = 0.0
    buy: float = 0.0
    sell: float = 0.0
    management: float = 0.0
    monthly: float = 0.0


@dataclass(frozen=True, slots=True)
class Taxes:
    gains: float = GAINS_TAX_PCT / 100
    dividend: float = DIVIDEND_TAX_PCT / 100
    base: TaxBase = TaxBase.NOMINAL
    timing: TaxTiming = TaxTiming.END
    #: Back to the weights at every year's end (taxed as it goes only).
    rebalance: bool = False
    #: A loss is worth its tax: the tax may be negative (the user's simplification).
    shield: bool = False
    #: What a tax year does with its losses (Settings > Tax; taxed as it goes only).
    losses: LossRules = LAW


@dataclass(frozen=True, slots=True)
class FillSpec:
    mode: FillMode = FillMode.CLOSE
    granularity: Granularity = Granularity.MEDIUM
    rng: np.random.Generator | None = None


@dataclass(frozen=True, slots=True)
class Lot:
    deposit: int
    symbol: str
    day: int
    price: float
    fx: float
    units: float
    cost: float
    value: float
    fees_paid: float
    reinvested: float
    gain: float
    #: What it cost by the end, its reinvested dividends in and the account fees its units paid
    #: out: as paid, and linked to the index of the tax base. Sold that day, the gain is its value
    #: after the commission less one of them (``capital_gains.taxable`` of both by the law).
    plain: float
    indexed: float


@dataclass(frozen=True, slots=True)
class DepositRow:
    day: date
    amount: float
    value: float
    proceeds: float
    gross_gain: float
    tax: float
    net_gain: float


@dataclass(frozen=True, slots=True)
class TaxYear:
    """One tax year of an account taxed as it goes (``app.planner.tax_years``)."""

    year: int
    #: The sold pieces with a taxable gain, and those with an allowed loss (negative).
    gains: float
    losses: float
    #: Gross dividends paid, Israel's tax on them after the credit, and the tax withheld abroad.
    dividends: float
    dividend_tax: float
    foreign_tax: float
    #: The loss carried from earlier years that this year's gain used.
    set_off: float
    #: The year's loss set against its dividends (section 92(a)(4)), and the tax it returned.
    against_dividends: float
    refund: float
    taxable: float
    tax: float
    #: The loss carried to the next year.
    carried: float
    #: Tax the account could not pay (it was sold out).
    unpaid: float = 0.0


@dataclass(frozen=True, slots=True)
class Handover:
    """An account taxed as it goes, its year closed on the end day without selling it: its lots
    (``Lot``'s contract: ``(1 - sell) * value - gain`` is a lot's cost on the end day's index),
    its value, and the loss it carries (one of the year in hand too when the rules carry none on:
    the withdrawals drop it at the year's end)."""

    lots: list[Lot]
    value: float
    carried: float


@dataclass(frozen=True, slots=True)
class MarketResult:
    deposits: list[DepositRow]
    lots: list[Lot]
    deposited: float
    value: float
    proceeds: float
    taxable_gain: float
    tax: float
    net_value: float
    deposit_fees: float
    commissions: float
    account_fees: float
    dividend_tax: float
    xirr_gross: float | None
    xirr_net: float | None
    #: In shekels of the first deposit's day (deflated by the planner's CPI).
    net_value_real: float
    xirr_net_real: float | None
    path_days: list[int] = field(default_factory=list[int])
    path_value: list[float] = field(default_factory=list[float])
    path_deposited: list[float] = field(default_factory=list[float])
    #: The part of ``dividend_tax`` withheld abroad.
    foreign_tax: float = 0.0
    #: Taxed as it goes: one row a tax year (empty at the end).
    years: list[TaxYear] = field(default_factory=list["TaxYear"])
    #: Taxed as it goes: the account handed on unsold (to Withdraw) on the end day.
    handover: Handover | None = None
    #: Value averaging's sales above its path (TY4): the day number and what reached the hand.
    sales: list[tuple[int, float]] = field(default_factory=list[tuple[int, float]])


class PlanError(ValueError):
    """The plan cannot run on this data (a 422 for the API).

    ``field`` names the input the error is about (``deposits``, ``sell``, ``withdraw_start``,
    ``withdraw_years``, an apartment's ``home_start``, ``home_end``, ``home_equity`` or
    ``home_tracks``, a comparison's ``contents``; ``b.home_equity`` is option B's) and ``fix`` the
    one date that input can take to clear it, when there is one. Only the endpoints whose form has
    that input send them on (ADR 0081, ADR 0108)."""

    def __init__(self, message: str, field: str | None = None, fix: date | None = None) -> None:
        super().__init__(message)
        self.field = field
        self.fix = fix


class NoBarError(PlanError):
    """A deposit that no bar before the end buys."""


def month_ends(first: int, last: int) -> IntArray:
    """Day numbers of the month ends in ``[first, last)``."""
    out: list[int] = []
    day = date(1970, 1, 1) + timedelta(days=int(first))
    end = date(1970, 1, 1) + timedelta(days=int(last))
    while True:
        month_end = day.replace(day=calendar.monthrange(day.year, day.month)[1])
        if month_end >= end:
            return np.array(out, dtype=np.int64)
        out.append(day_number(month_end))
        day = month_end + timedelta(days=1)


def dividend_rate(asset: AssetData, dividend_tax: float) -> float:
    """What a dividend of the asset loses: Israel's rate, or the tax withheld abroad when it is
    more (the credit is capped at Israel's tax)."""
    return max(dividend_tax, asset.withheld)


def growth(asset: AssetData, dividend_tax: float) -> tuple[FloatArray, FloatArray]:
    """:math:`(G_s, r_s)`: units per unit bought at bar 0 from net dividends reinvested, and the
    gross growth of each bar."""
    gross = np.ones(len(asset.days))
    gross[1:] = asset.factor[1:] / asset.factor[:-1]
    if asset.dividend_yield:
        gross[1:] *= (1.0 + asset.dividend_yield) ** (np.diff(asset.days) / DAYS_PER_YEAR)
    rate = dividend_rate(asset, dividend_tax)
    return np.cumprod(1.0 + (1.0 - rate) * (gross - 1.0)), gross


def index_level(asset: AssetData, base: TaxBase, cpi: CpiPath) -> FloatArray:
    """The index a lot's cost is linked to, on each of the asset's bars."""
    if base is TaxBase.REAL or (base is TaxBase.LAW and not asset.foreign):
        return cpi.at(asset.days)
    if base in (TaxBase.CURRENCY, TaxBase.LAW):
        return asset.fx
    return np.ones(len(asset.days))


@dataclass(frozen=True, slots=True)
class Prepared:
    """The account's purchases and the bars it is valued on: ``run_market``'s first pass, shared
    by the tax at the end and the tax across the years (``app.planner.tax_years``). Lists hold
    one entry an asset; ``per_g`` is a lot's size in "bar 0 units" (units over :math:`G_i`)."""

    used: list[AssetData]
    dep_days: IntArray
    amounts: FloatArray
    end_day: int
    fee_days: IntArray
    monthly_rate: float
    buy_index: list[IntArray]
    first_event: list[IntArray]
    per_g: list[FloatArray]
    units0: list[FloatArray]
    cost: list[FloatArray]
    prices: list[FloatArray]
    g_all: list[FloatArray]
    gross_all: list[FloatArray]
    shekel: list[FloatArray]
    event_index: list[IntArray]
    last_index: list[int]
    invested_day: IntArray


def prepare(  # noqa: PLR0912, PLR0915 - the checks and the purchases of every asset
    assets: Sequence[AssetData],
    deposits: Sequence[Deposit],
    end: date,
    *,
    fees: Fees,
    taxes: Taxes,
    fill: FillSpec,
    session_t: FloatArray | None,
    fill_override: FloatArray | None,
    buy_days: IntArray | None,
    glide: Glide | None = None,
) -> Prepared:
    """Check the plan and buy its lots (see ``run_market``); a ``glide`` path (TY4) sets each
    deposit's weights by its day."""
    if not assets or not deposits:
        raise PlanError("A plan needs at least one asset and one deposit")
    total_weight = sum(a.weight for a in assets)
    if total_weight <= 0 or any(a.weight < 0 for a in assets):
        raise PlanError("Asset weights must be positive")
    dep_days = np.array([day_number(d.day) for d in deposits], dtype=np.int64)
    amounts = np.array([d.amount for d in deposits])
    if np.any(amounts <= 0):
        raise PlanError("Every deposit must be positive")
    end_day = day_number(end)
    shares = (
        None
        if glide is None
        else glide.at(np.array([a.weight for a in assets]) / total_weight, dep_days)
    )
    if end_day <= dep_days.max():
        raise PlanError("The end date must be after the last deposit", "sell")
    # A timed deposit may reach its exchange on the day before its own (Tokyo's morning).
    start = int(dep_days.min() if buy_days is None else min(dep_days.min(), buy_days.min()))
    fee_days = month_ends(int(dep_days.min()), end_day)
    monthly_rate = 1.0 - (1.0 - fees.management) ** (1.0 / 12.0)

    # Per asset: purchases, and the bar index and shekel price at every fee event and at the end.
    buy_index: list[IntArray] = []
    first_event: list[IntArray] = []
    per_g: list[FloatArray] = []  # units0 / G[purchase]: the lot's size in "bar 0 units"
    units0: list[FloatArray] = []
    cost: list[FloatArray] = []
    prices: list[FloatArray] = []
    g_all: list[FloatArray] = []
    gross_all: list[FloatArray] = []
    invested_day = dep_days.copy()  # the day a deposit is fully invested (its last purchase)
    shekel: list[FloatArray] = []
    event_index: list[IntArray] = []
    last_index: list[int] = []
    used: list[AssetData] = []
    # The fixes: the first deposit on the day every asset has data, kept late enough for the
    # earliest purchase of any timed deposit moved there, and the sale on the last bar every
    # asset has before the end, offered only when it still falls after the last deposit.
    lead = np.zeros(len(assets), dtype=np.int64)
    if buy_days is not None:
        lead = np.maximum(lead, (dep_days[:, None] - buy_days).max(axis=0))
    can_start = max(int(a.days[0]) + int(lead[k]) for k, a in enumerate(assets))
    can_end = min(int(a.days[np.searchsorted(a.days, end_day, side="right") - 1]) for a in assets)
    sell_fix = date(1970, 1, 1) + timedelta(days=can_end) if can_end > dep_days.max() else None
    for a, whole in enumerate(assets):
        first = date(1970, 1, 1) + timedelta(days=int(whole.days[0]))
        if start < whole.days[0]:
            raise PlanError(
                f"{whole.symbol} has no data before {first}: start the plan later",
                "deposits",
                date(1970, 1, 1) + timedelta(days=can_start),
            )
        # Only the bars from the first purchase on: earlier ones (and a rate missing there)
        # must not reach the running sums.
        cut = slice(int(np.searchsorted(whole.days, start, side="left")), None)
        asset = replace(
            whole,
            days=whole.days[cut],
            open=whole.open[cut],
            high=whole.high[cut],
            low=whole.low[cut],
            close=whole.close[cut],
            factor=whole.factor[cut],
            fx=whole.fx[cut],
        )
        used.append(asset)
        reaches = dep_days if buy_days is None else buy_days[:, a]
        i = np.searchsorted(asset.days, reaches, side="left")
        t_last = int(np.searchsorted(asset.days, end_day, side="right")) - 1
        if np.any(i > t_last):
            raise NoBarError(f"{asset.symbol} has no bar between a deposit and the end date")
        if end_day - asset.days[t_last] > MAX_STALE_DAYS:
            last = date(1970, 1, 1) + timedelta(days=int(asset.days[t_last]))
            raise PlanError(
                f"{asset.symbol} has no data after {last}: end the plan by then",
                "sell",
                sell_fix,
            )
        invested_day = np.maximum(invested_day, asset.days[i])
        o, h, lo, c = (x[i] for x in (asset.open, asset.high, asset.low, asset.close))
        if not np.all(np.isfinite(asset.fx[i])):
            raise PlanError(f"No exchange rate for {asset.symbol} on a deposit day")
        known = None if session_t is None or np.all(np.isnan(session_t[:, a])) else session_t[:, a]
        price = fill_prices(o, h, lo, c, fill.mode, granularity=fill.granularity, rng=fill.rng)
        if known is not None:
            timed = fill_prices(
                o, h, lo, c, fill.mode, t=np.nan_to_num(known), granularity=fill.granularity
            )
            price = np.where(np.isnan(known), price, timed)
        if fill_override is not None:
            price = np.where(np.isnan(fill_override[:, a]), price, fill_override[:, a])
        if shares is None:
            money = amounts * (1.0 - fees.deposit) * (asset.weight / total_weight)
        else:
            money = amounts * (1.0 - fees.deposit) * shares[:, a]
        g, gross = growth(asset, taxes.dividend)
        gross_all.append(gross)
        q0 = money / ((1.0 + fees.buy) * price * asset.fx[i])
        buy_index.append(i)
        units0.append(q0)
        per_g.append(q0 / g[i])
        cost.append(money)
        prices.append(price)
        g_all.append(g)
        shekel.append(asset.close * asset.fx)
        e = np.searchsorted(asset.days, fee_days, side="right") - 1
        event_index.append(e)
        last_index.append(t_last)
        # A lot pays the fee of every month end on or after its purchase bar.
        first_event.append(np.searchsorted(fee_days, asset.days[i], side="left"))

    return Prepared(
        used=used,
        dep_days=dep_days,
        amounts=amounts,
        end_day=end_day,
        fee_days=fee_days,
        monthly_rate=monthly_rate,
        buy_index=buy_index,
        first_event=first_event,
        per_g=per_g,
        units0=units0,
        cost=cost,
        prices=prices,
        g_all=g_all,
        gross_all=gross_all,
        shekel=shekel,
        event_index=event_index,
        last_index=last_index,
        invested_day=invested_day,
    )


def decide(
    p: Prepared, rule: Averaging, joins: IntArray, m: int, active: Sequence[float]
) -> tuple[list[tuple[int, float]], float]:
    """Value averaging on the rule's deposits that join the account at event ``m`` (see
    ``app.planner.deposit_rules``), with ``active[a]`` asset ``a``'s units (bar 0 units) after
    the events before it: each amount is written into ``p``'s purchases in place. Returns the
    deposits decided with the factor each typed amount was scaled by, and the share of the
    account to sell at the event (selling above the path).
    """
    kept = 1.0
    decided: list[tuple[int, float]] = []
    for j in np.flatnonzero((joins == m) & rule.decided).tolist():
        worth = 0.0
        for a, asset in enumerate(p.used):
            # The earlier deposits not in the account yet are bought by now too: those of an
            # earlier bar at the last close before the purchase, those of its bar at their fill.
            i = p.buy_index[a]
            waiting = np.flatnonzero(p.first_event[a][:j] >= m)
            same = waiting[i[waiting] >= i[j]]
            bar = max(int(i[j]) - 1, 0)
            held = active[a] + float(p.per_g[a][waiting[i[waiting] < i[j]]].sum())
            worth += held * float(p.g_all[a][bar] * p.shekel[a][bar])
            worth += float((p.units0[a][same] * p.prices[a][same] * asset.fx[i[same]]).sum())
        worth *= kept  # after the sales already decided at this event
        amount = min(max(float(rule.target[j]) - worth, float(rule.least[j])), float(rule.most[j]))
        if amount < 0.0:
            kept *= 1.0 - min(-amount / worth, 1.0)
            amount = 0.0
        ratio = amount / float(p.amounts[j])
        for a in range(len(p.used)):
            p.per_g[a][j] *= ratio
            p.units0[a][j] *= ratio
            p.cost[a][j] *= ratio
        p.amounts[j] = amount
        decided.append((j, ratio))
    return decided, 1.0 - kept


def run_market(  # noqa: PLR0915 - one account, one pass; the docstring is the map
    assets: Sequence[AssetData],
    deposits: Sequence[Deposit],
    end: date,
    *,
    fees: Fees = Fees(),
    taxes: Taxes = Taxes(),
    fill: FillSpec = FillSpec(),
    cpi: CpiPath,
    session_t: FloatArray | None = None,
    fill_override: FloatArray | None = None,
    buy_days: IntArray | None = None,
    averaging: Averaging | None = None,
    glide: Glide | None = None,
) -> MarketResult:
    """Run the account (see the module docstring).

    ``averaging`` decides the amounts of its deposits on the path, and ``glide`` moves the
    weights with time (TY4, ``app.planner.deposit_rules``).

    ``session_t[j, a]`` is the known time of deposit ``j`` inside asset ``a``'s daily bar (NaN:
    unknown); ``fill_override[j, a]`` a fill price already taken from a finer bar (NaN: none);
    ``buy_days[j, a]`` the exchange's date of a timed deposit (default: the deposit's day).
    """
    p = prepare(
        assets,
        deposits,
        end,
        fees=fees,
        taxes=taxes,
        fill=fill,
        session_t=session_t,
        fill_override=fill_override,
        buy_days=buy_days,
        glide=glide,
    )
    if averaging is not None and averaging.sells and taxes.timing is not TaxTiming.YEARLY:
        raise PlanError("Selling above the path needs the tax by year", "deposits")
    used, dep_days, amounts, end_day = p.used, p.dep_days, p.amounts, p.end_day
    fee_days, monthly_rate, invested_day = p.fee_days, p.monthly_rate, p.invested_day
    buy_index, first_event, per_g, units0 = p.buy_index, p.first_event, p.per_g, p.units0
    cost, prices, g_all, gross_all = p.cost, p.prices, p.g_all, p.gross_all
    shekel, event_index, last_index = p.shekel, p.event_index, p.last_index
    n, events = len(deposits), len(fee_days)
    if taxes.timing is TaxTiming.YEARLY:
        # Imported here: the yearly engine builds on this module's types.
        from app.planner.tax_years import run_yearly  # noqa: PLC0415

        return run_yearly(
            p, deposits, fees=fees, taxes=taxes, cpi=cpi, averaging=averaging, glide=glide
        )
    if taxes.rebalance:
        raise PlanError("Rebalancing every year needs the tax by year")

    # The fee fraction of each month end, in time order (it depends on the whole account).
    phi = np.zeros(events)
    paid = np.zeros(events)
    path_value = np.zeros(events)
    held = [0.0] * len(assets)  # per asset: the active lots, summed in "bar 0 units"
    joins = np.min(np.stack(first_event), axis=0)
    for m in range(events):
        if averaging is not None:
            decide(p, averaging, joins, m, held)
        value = 0.0
        for a in range(len(assets)):
            held[a] += float(per_g[a][first_event[a] == m].sum())
            e = int(event_index[a][m])
            value += held[a] * float(g_all[a][e] * shekel[a][e]) if e >= 0 else 0.0
        fee = min(value, value * monthly_rate + fees.monthly) if value > 0 else 0.0
        phi[m] = min(fee / value, MAX_FEE_FRACTION) if value > 0 else 0.0
        paid[m] = phi[m] * value
        path_value[m] = value - paid[m]
        held = [x * (1.0 - phi[m]) for x in held]
    if averaging is not None:
        decide(p, averaging, joins, events, held)
    # log of the units factor before event m (index events = after all of them).
    log_factor = np.concatenate(([0.0], np.cumsum(np.log1p(-phi))))

    lots: list[Lot] = []
    value_by_deposit = np.zeros(n)
    gain_by_deposit = np.zeros(n)
    dividend_tax = foreign_tax = 0.0
    for a, asset in enumerate(used):
        g, e, t_last, i, k = g_all[a], event_index[a], last_index[a], buy_index[a], first_event[a]
        level = index_level(asset, taxes.base, cpi)
        # Net dividends reinvested up to each bar, per "bar 0 unit" (plain and cost-indexed).
        step = np.zeros(len(g))
        step[1:] = g[:-1] * (g[1:] / g[:-1] - 1.0) * shekel[a][1:]
        reinvest = np.cumsum(step)
        reinvest_indexed = np.cumsum(step / level)
        taxed = np.zeros(len(g))  # the dividend tax taken on each bar, per "bar 0 unit"
        lost = dividend_rate(asset, taxes.dividend)
        taxed[1:] = lost * g[:-1] * (gross_all[a][1:] - 1.0) * shekel[a][1:]
        taxed = np.cumsum(taxed)
        # rel[j, m]: the lot's units factor before fee event m (0 before the lot exists).
        active = np.arange(events)[None, :] >= k[:, None]
        since = log_factor[:-1][None, :] - log_factor[k][:, None]
        rel = np.exp(np.where(active, since, -np.inf))  # not of the rest: it can overflow
        e_safe = np.maximum(e, 0)
        fees_paid = per_g[a] * (rel * (phi * g[e_safe] * shekel[a][e_safe])[None, :]).sum(axis=1)
        # Dividends: before the first fee event at factor 1, then per segment between events.
        seg_start = np.concatenate((e_safe, [t_last]))  # bar of event m; the end after the last
        first_stop = seg_start[k]
        after = rel * (1.0 - phi)[None, :]  # the factor after event m
        plain, indexed, withheld = (
            per_g[a]
            * (
                cum[first_stop]
                - cum[i]
                + (after * (cum[seg_start[1:]] - cum[seg_start[:-1]])[None, :]).sum(axis=1)
            )
            for cum in (reinvest, reinvest_indexed, taxed)
        )
        final_factor = np.exp(log_factor[-1] - log_factor[k])
        final_units = per_g[a] * g[t_last] * final_factor
        value = final_units * shekel[a][t_last]
        indexed_cost = (cost[a] / level[i] + indexed) * level[t_last]
        sold = (1.0 - fees.sell) * value + fees_paid
        if taxes.base is TaxBase.LAW:
            gain = law_taxable(sold, cost[a] + plain, indexed_cost)
        else:
            gain = sold - indexed_cost
        dividend_tax += float(withheld.sum())
        if lost > 0:
            foreign_tax += float(withheld.sum()) * asset.withheld / lost
        value_by_deposit += value
        gain_by_deposit += gain
        lots.extend(
            Lot(
                deposit=j,
                symbol=asset.symbol,
                day=int(asset.days[i[j]]),
                price=float(prices[a][j]),
                fx=float(asset.fx[i[j]]),
                units=float(units0[a][j]),
                cost=float(cost[a][j]),
                value=float(value[j]),
                fees_paid=float(fees_paid[j]),
                reinvested=float(plain[j]),
                gain=float(gain[j]),
                plain=float(cost[a][j] + plain[j] - fees_paid[j]),
                indexed=float(indexed_cost[j] - fees_paid[j]),
            )
            for j in range(n)
        )

    deposited = float(amounts.sum())
    value_total = float(value_by_deposit.sum())
    proceeds_by_deposit = (1.0 - fees.sell) * value_by_deposit
    proceeds = float(proceeds_by_deposit.sum())
    taxable = float(gain_by_deposit.sum())
    rate = taxes.gains if taxable > 0 or taxes.shield else 0.0
    tax_by_deposit = rate * gain_by_deposit
    tax = float(tax_by_deposit.sum())
    rows = [
        DepositRow(
            day=deposits[j].day,
            amount=float(amounts[j]),
            value=float(value_by_deposit[j]),
            proceeds=float(proceeds_by_deposit[j]),
            gross_gain=float(proceeds_by_deposit[j] - amounts[j]),
            tax=float(tax_by_deposit[j]),
            net_gain=float(proceeds_by_deposit[j] - tax_by_deposit[j] - amounts[j]),
        )
        for j in range(n)
    ]
    flow_days = np.concatenate((dep_days, [end_day]))
    deflate = float(cpi.at(int(dep_days.min()))) / cpi.at(flow_days)
    net_value = proceeds - tax
    net_flows = np.concatenate((-amounts, [net_value]))
    trade_value = deposited * (1.0 - fees.deposit) / (1.0 + fees.buy)
    path_days = [*fee_days.tolist(), end_day]
    return MarketResult(
        deposits=rows,
        lots=lots,
        deposited=deposited,
        value=value_total,
        proceeds=proceeds,
        taxable_gain=taxable,
        tax=tax,
        net_value=net_value,
        deposit_fees=deposited * fees.deposit,
        commissions=trade_value * fees.buy + value_total * fees.sell,
        account_fees=float(paid.sum()),
        dividend_tax=dividend_tax,
        xirr_gross=xirr(flow_days, np.concatenate((-amounts, [proceeds]))),
        xirr_net=xirr(flow_days, net_flows),
        net_value_real=net_value * float(deflate[-1]),
        xirr_net_real=xirr(flow_days, net_flows * deflate),
        path_days=path_days,
        path_value=[*path_value.tolist(), value_total],
        path_deposited=[float(amounts[invested_day <= d].sum()) for d in path_days],
        foreign_tax=foreign_tax,
    )
