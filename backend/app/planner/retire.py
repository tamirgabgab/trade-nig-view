"""Retirement in two phases (M6, ADR 0099): a Market plan's deposits until the switch, then a
withdrawal rule from what they built, both on the same realization (a window of history, or a
simulated world).

**Phase one** is the Market tab's account (``run_market``, filled at the close: a realization has
no intraday bars) and each savings vehicle beside it (``vehicles.vehicle_parts``), on the
realization's deposits until the switch day :math:`E`.

**The switch** hands each alternative's money to the withdrawal engine as parts
(``withdraw.run_parts``), so no gain is taxed twice and none is forgotten:

* the plain account: its lots as the Market tab would tax them on :math:`E`
  (``withdraw.handover``), and the loss it carries;
* a fund: one lot an asset, its cost the vehicle's (the deposits moved by the CPI to :math:`E`, for
  a provident fund and for a study fund's part above its ceiling; the deposits themselves for the
  latter with ``Vehicle.nominal``), so a withdrawal's taxed gain is pro rata to the fund's;
* a provident fund's money above its ceiling waited in a market account: its lots join the plain
  account's.

The cost of a fund's lot is on its own index level :math:`\\ell`: the CPI for a real gain and 1 for
a nominal one, and its dividends are reinvested whole, so
selling everything on :math:`E` pays M5's tax.

**The capital** (the plain account's money on the plan's first day :math:`F`, at a cost share)
is held as one lot, from :math:`F` to the month dates counted back from :math:`E` (the first step
can be shorter than a month and still pays a month's fee), its fees paid by selling it as a
withdrawal plan pays them (``withdraw.run_many`` with nothing withdrawn); its value on :math:`E`
is read on the bar the account is.

**The tax by month** of the withdrawals, counted from :math:`E` on the entered plan (a window of
history moves the plan, its lock and the birth date alike):

* a study fund before its lock (``LOCK_YEARS`` after its first deposit, or ``RETIRED_YEARS`` once
  the member is of retirement age): the early rate on all that its two parts give; after it,
  nothing within the ceiling and :math:`\\tau` of the real gain above it (the nominal one with
  ``Vehicle.nominal``);
* a provident fund: :math:`\\tau` of the real gain, as a lump sum at any age (the default); as an
  annuity, nothing from the month of age 60 (without its actuarial factor).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta

import numpy as np
import numpy.typing as npt

from app.models.bars import FloatArray
from app.models.planner import EARLY_STUDY_TAX_PCT, RETIREMENT_AGE
from app.planner.deposit_rules import Averaging, Glide
from app.planner.deposits import EPOCH, Deposit, add_months, day_number
from app.planner.fills import FillMode
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, FillSpec, Lot, MarketResult, Taxes, run_market
from app.planner.vehicles import (
    LOCK_YEARS,
    Kind,
    Vehicle,
    VehicleParts,
    put_in,
    real_cost,
    study_cost,
    vehicle_parts,
)
from app.planner.withdraw import (
    Grid,
    Lots,
    Many,
    Part,
    Plan,
    Rule,
    forgotten,
    handover,
    run_many,
    run_parts,
    sample,
    sample_days,
    taxed_lots,
)
from app.planner.withdraw_study import stack

#: The age from which a provident fund's annuity is not taxed.
ANNUITY_AGE = 60
#: A study fund is free this many years after its first deposit once its member is of retirement
#: age (the 2025 annual-return guide, section 9(16a)).
RETIRED_YEARS = 3
#: What a fund's growth is sampled with: nothing is taxed inside it.
INSIDE = Taxes(gains=0.0, dividend=0.0)


@dataclass(frozen=True, slots=True)
class Terms:
    """What every realization of a two-phase plan shares."""

    fees: Fees
    taxes: Taxes
    weights: Sequence[float]
    #: Each one alone beside the plain account.
    vehicles: Sequence[Vehicle] = ()
    #: The plain account's money on the plan's first day, and the share of it that is cost.
    capital: float = 0.0
    cost_share: float = 1.0
    #: What each asset's index multiplied by from its purchase to that day (``Plan.risen``).
    risen: Sequence[float] | None = None
    #: None: no birth date, a provident fund is always taxed.
    birth: date | None = None
    #: A study fund's rate on all it gives before its lock.
    early: float = EARLY_STUDY_TAX_PCT / 100
    #: A provident fund taken as an annuity (untaxed from 60); False: a lump sum, always taxed.
    annuity: bool = False
    #: The age from which a study fund is free 3 years after its first deposit.
    retirement_age: int = RETIREMENT_AGE


@dataclass(frozen=True, slots=True)
class Realization:
    """One path of a plan: its assets' bars, its deposits (before the switch) and CPI."""

    assets: Sequence[AssetData]
    deposits: Sequence[Deposit]
    #: The plan's first day (the capital's) and the switch day.
    first: date
    switch: date
    cpi: CpiPath
    #: The CPI reaching ``ceiling_day``, the day the vehicles' ceilings are given on.
    ceiling_cpi: CpiPath
    ceiling_day: date
    #: Years the path is moved from the plan (a window of history): the frozen ceilings move too.
    moved: int = 0
    #: The Market tab's deposit rule and glide path on this path (TY4).
    averaging: Averaging | None = None
    glide: Glide | None = None


#: One part of one realization: its grid, its lots and the loss it carries.
type Piece = tuple[Grid, Lots, float]


@dataclass(frozen=True, slots=True)
class Switched:
    """One realization at the switch, as arrays (its bars are not kept): each alternative's
    parts before the capital joins the plain account's (the first of each), and the capital's
    grid until the switch (None: no capital, or none held before it)."""

    pieces: list[list[Piece]]
    held: Grid | None


@dataclass(frozen=True, slots=True)
class Retired:
    """Every alternative (the plain account, then each vehicle) over the realizations."""

    names: list[str]
    parts: list[list[Part]]
    runs: list[Many]
    #: On the switch day: each alternative's value, and what selling all of it would leave.
    value: FloatArray
    net: FloatArray


def picked(ran: MarketResult) -> tuple[list[Lot], float]:
    """The lots an account hands on (after the year's tax when taxed as it goes), and its loss."""
    given = ran.handover
    return (ran.lots, 0.0) if given is None else (given.lots, given.carried)


def phase_one(terms: Terms, path: Realization, months: int) -> Switched:
    """Run the deposits until the switch, and hand each alternative's money over."""
    vehicles: list[VehicleParts | None] = [None] * len(terms.vehicles)
    market = None
    if path.deposits:
        market = run_market(
            path.assets,
            path.deposits,
            path.switch,
            fees=terms.fees,
            taxes=terms.taxes,
            fill=FillSpec(FillMode.CLOSE),
            cpi=path.cpi,
            averaging=path.averaging,
            glide=path.glide,
        )
        # The vehicles get the amounts value averaging decided (zero ones are left out).
        rows = [
            replace(d, amount=row.amount)
            for d, row in zip(path.deposits, market.deposits, strict=True)
        ]
        vehicles = list(
            vehicle_parts(
                path.assets,
                rows,
                path.switch,
                market,
                vehicles=terms.vehicles,
                fees=terms.fees,
                taxes=terms.taxes,
                cpi=path.cpi,
                ceiling_cpi=path.ceiling_cpi,
                ceiling_day=path.ceiling_day,
                moved=path.moved,
                glide=path.glide,
            )
        )
    account = sample(path.assets, path.switch, months, terms.taxes, path.cpi, handed=True)
    fund = sample(path.assets, path.switch, months, INSIDE, path.cpi, handed=True)
    none = np.zeros_like(fund.unit)
    nominal = Grid(fund.unit, none, np.ones_like(fund.unit), fund.cpi)
    real = Grid(fund.unit, none, np.broadcast_to(fund.cpi[:, None], fund.unit.shape), fund.cpi)
    sell = terms.fees.sell
    pieces: list[list[Piece]] = [[(account, *_account(market, account, sell))]]
    for vehicle, got in zip(terms.vehicles, vehicles, strict=True):
        within = None if got is None else got.within
        above = None if got is None else got.above
        within_rows = [] if got is None else got.within_rows
        above_rows = [] if got is None else got.above_rows
        if vehicle.kind is Kind.STUDY_FUND:
            taxed = nominal if vehicle.nominal else real
            cost = study_cost(vehicle, above_rows, path.cpi, day_number(path.switch))
            pieces.append(
                [
                    (account, _empty(account), 0.0),
                    (nominal, _fund(within, nominal, put_in(within_rows)), 0.0),
                    (taxed, _fund(above, taxed, cost), 0.0),
                ]
            )
        else:
            cost = real_cost(within_rows, path.cpi, day_number(path.switch))
            # Its money above the ceiling waited in a market account: the plain account's lots.
            pieces.append(
                [(account, *_account(above, account, sell)), (real, _fund(within, real, cost), 0.0)]
            )
    days = capital_days(path.first, path.switch)
    held = (
        sample_days(path.assets, np.array(days, dtype=np.int64), terms.taxes, path.cpi, until=True)
        if terms.capital > 0 and len(days) > 1
        else None
    )
    return Switched(pieces, held)


def capital_days(first: date, switch: date) -> list[int]:
    """The capital's dates: the plan's first day, then the month dates counted back from the
    switch after it."""
    back: list[int] = []
    k = 0
    while (day := add_months(switch, -k)) > first:
        back.append(day_number(day))
        k += 1
    return [day_number(first), *back[::-1]]


def capital(
    terms: Terms, switched: Sequence[Switched], entered: tuple[date, date]
) -> tuple[Lots, FloatArray]:
    """The capital's lot on each realization's switch, ``(N, 1, assets)``, and the loss its
    fees' sales carry on (its tax years are the entered plan's)."""
    weights = np.asarray(terms.weights, dtype=np.float64)
    weights = weights / weights.sum()
    n, assets = len(switched), len(weights)
    units, basis, carried = np.zeros((n, 1, assets)), np.zeros((n, 1, assets)), np.zeros(n)
    law = switched[0].pieces[0][0][0].plain is not None
    plain = np.zeros((n, 1, assets)) if law else None
    if terms.capital <= 0:
        return Lots(units, basis, plain), carried
    plan = Plan(
        terms.capital,
        terms.weights,
        terms.cost_share,
        risen=terms.risen,
        rule=Rule.PERCENT,
        percent=0.0,
        sell=terms.fees.sell,
        management=terms.fees.management,
        gains_tax=terms.taxes.gains,
        forget=forgotten(
            [EPOCH + timedelta(days=d) for d in capital_days(*entered)], terms.taxes.losses
        ),
    )
    # Realizations whose capital is held for as many steps run together.
    groups: dict[int, list[int]] = {}
    for i, got in enumerate(switched):
        groups.setdefault(0 if got.held is None else len(got.held.cpi), []).append(i)
    for size, rows in groups.items():
        start = np.stack([switched[i].pieces[0][0][0].unit[0] for i in rows])
        level = np.stack([switched[i].pieces[0][0][0].level[0] for i in rows])
        if size == 0:
            # Held for no step: it is the capital on the switch.
            units[rows, 0] = terms.capital * weights / start
            paid = terms.cost_share * terms.capital * weights
            basis[rows, 0] = (paid if terms.risen is None else paid * terms.risen) / level
            if plain is not None:
                plain[rows, 0] = paid
            continue
        held = [switched[i].held for i in rows]
        many = run_many(plan, stack([g for g in held if g is not None]))
        last = np.stack([g.unit[-1] for g in held if g is not None])
        # The same bar on both grids: units of one are units of the other by their unit values.
        units[rows] = many.held.units * (last / start)[:, None]
        basis[rows] = many.held.basis
        if plain is not None and many.held.plain is not None:
            plain[rows] = many.held.plain
        carried[rows] = many.carried
    return Lots(units, basis, plain), carried


def schedules(
    terms: Terms, first: date, switch: date, months: int
) -> tuple[npt.NDArray[np.bool_], npt.NDArray[np.bool_]]:
    """On each month date from the switch: a study fund is still locked; a provident fund is
    still taxed (the entered plan's dates, see the module docstring)."""
    dates = [add_months(switch, k) for k in range(months + 1)]
    lock = add_months(first, 12 * LOCK_YEARS)
    if terms.birth is not None:
        retired = add_months(terms.birth, 12 * terms.retirement_age)
        lock = min(lock, max(add_months(first, 12 * RETIRED_YEARS), retired))
    sixty = (
        add_months(terms.birth, 12 * ANNUITY_AGE)
        if terms.annuity and terms.birth is not None
        else None
    )
    locked = np.array([d < lock for d in dates])
    taxed = np.array([sixty is None or d < sixty for d in dates])
    return locked, taxed


def _empty(grid: Grid) -> Lots:
    none = np.zeros((0, grid.unit.shape[1]))
    return Lots(none, none, None if grid.plain is None else none)


def _fund(ran: MarketResult | None, grid: Grid, cost: float) -> Lots:
    """A fund's part as one lot an asset at its vehicle's cost, ``(1, assets)``."""
    assets = grid.unit.shape[1]
    if ran is None:
        return Lots(np.zeros((1, assets)), np.zeros((1, assets)))
    lots, _ = picked(ran)
    value = np.array([lot.value for lot in lots]).reshape(assets, -1).sum(axis=1)
    total = value.sum()
    share = value / total if total > 0 else np.full(assets, 1.0 / assets)
    return Lots((value / grid.unit[0])[None], (cost * share / grid.level[0])[None])


def _account(ran: MarketResult | None, grid: Grid, sell: float) -> tuple[Lots, float]:
    """A market account's lots as the Market tab would tax them, and the loss it carries."""
    if ran is None:
        return _empty(grid), 0.0
    lots, carried = picked(ran)
    return handover(lots, grid, sell), carried


def _terms(
    terms: Terms,
    vehicle: Vehicle | None,
    role: int,
    locked: npt.NDArray[np.bool_],
    taxed: npt.NDArray[np.bool_],
) -> tuple[FloatArray, FloatArray, float, float, float, bool]:
    """A part's tax by month, its fees and whether it is a fund: role 0 is the plain account;
    a study fund's 1 is within its ceiling and 2 above it; a provident fund's 1 is the fund."""
    none = np.zeros(len(locked))
    if role == 0:
        f = terms.fees
        return none + terms.taxes.gains, none, f.management, f.monthly, f.sell, False
    assert vehicle is not None  # noqa: S101 - a fund's part has its vehicle
    early = np.where(locked, terms.early, 0.0)
    rate = vehicle.gains_tax
    if vehicle.kind is Kind.STUDY_FUND:
        gains = none if role == 1 else np.where(locked, 0.0, rate)
        return gains, early, vehicle.management, 0.0, 0.0, True
    return np.where(taxed, rate, 0.0), none, vehicle.management, 0.0, 0.0, True


def _padded(lots: Sequence[Lots]) -> Lots:
    """The realizations' lots as one batch, the shorter padded with empty lots at the newest
    end (one at least, so a part with none still has a book)."""
    most = max(1, *(lot.units.shape[0] for lot in lots))

    def pad(values: FloatArray) -> FloatArray:
        return np.pad(values, ((0, most - values.shape[0]), (0, 0)))

    return lots[0].each(lambda rows: np.stack([pad(row) for row in rows]), *lots[1:])


def at_switch(parts: Sequence[Part]) -> tuple[FloatArray, FloatArray]:
    """What the parts are worth on the switch day, and what selling all of them would leave."""
    value: FloatArray = np.zeros(parts[0].grid.unit.shape[0])
    net: FloatArray = np.zeros_like(value)
    for part in parts:
        worth = (part.lots.units * part.grid.unit[:, None, 0]).sum(axis=(1, 2))
        proceeds = worth * (1.0 - part.sell)
        if part.lots.plain is None:
            gain = proceeds - (part.lots.basis * part.grid.level[:, None, 0]).sum(axis=(1, 2))
        else:
            price = part.grid.unit[:, 0] * (1.0 - part.sell)
            gain = taxed_lots(part.lots, price, part.grid.level[:, 0]).sum(axis=(1, 2))
        loss = 0.0 if part.carried is None or part.fund else part.carried
        tax = part.gains_tax[0] * np.maximum(gain - loss, 0.0)
        value += worth
        net += proceeds - tax - part.whole_tax[0] * proceeds
    return value, net


def handed(
    terms: Terms,
    plan: Plan,
    months: int,
    switched: Sequence[Switched],
    *,
    entered: tuple[date, date],
) -> Retired:
    """The withdrawals from what phase one handed over on every realization (``entered``: the
    plan's first day and switch, which the tax by month counts from)."""
    held, carried = capital(terms, switched, entered)
    locked, taxed = schedules(terms, *entered, months)
    names = ["account", *(v.kind.value for v in terms.vehicles)]
    every: list[list[Part]] = []
    for a in range(len(names)):
        vehicle = None if a == 0 else terms.vehicles[a - 1]
        parts: list[Part] = []
        for role in range(len(switched[0].pieces[a])):
            got = [one.pieces[a][role] for one in switched]
            lots = [piece[1] for piece in got]
            loss = np.array([piece[2] for piece in got])
            if role == 0:
                # The capital is the plain account's oldest lot.
                lots = [
                    held.each(lambda v, i=i: v[0][i]).each(np.concatenate, one)
                    for i, one in enumerate(lots)
                ]
                loss = loss + carried
            gains, whole, management, monthly, sell, fund = _terms(
                terms, vehicle, role, locked, taxed
            )
            parts.append(
                Part(
                    stack([piece[0] for piece in got]),
                    _padded(lots),
                    gains,
                    whole,
                    management,
                    monthly,
                    sell,
                    loss,
                    fund,
                )
            )
        every.append(parts)
    runs = [run_parts(plan, parts) for parts in every]
    worth = [at_switch(parts) for parts in every]
    return Retired(
        names,
        every,
        runs,
        np.stack([v for v, _ in worth]),
        np.stack([n for _, n in worth]),
    )
