"""Withdraw by the law (CR4, ADR 0278): the gain of every sold lot is capped by its cost as paid.
By hand, against the independent scalar model, and the properties the caps must keep."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.models.bars import FloatArray
from app.planner.capital_gains import taxable
from app.planner.deposits import Deposit, day_number
from app.planner.inflation import CpiPath
from app.planner.market import Fees, TaxBase, Taxes, TaxTiming, run_market
from app.planner.retire import Terms
from app.planner.withdraw import (
    Grid,
    Home,
    Lots,
    Part,
    Plan,
    Rule,
    Sale,
    assumed_grid,
    handover,
    run,
    run_many,
    run_parts,
    sample,
    sample_days,
)
from app.planner.withdraw_study import reverse, stack, start_worth
from tests.unit.planner.test_market import asset
from tests.unit.planner.test_retire import (
    CPI,
    FEES,
    FIRST,
    SWITCH,
    deposits,
    long_asset,
    path,
    two_assets,
)
from tests.unit.planner.test_retire import plan as rule_of
from tests.unit.planner.test_retire import run as run_phases
from tests.unit.planner.test_withdraw import growing, world
from tests.unit.planner.test_withdraw_home import PLANS, flows
from tests.unit.planner.test_withdraw_lots import golden, some_lots

LAW = Taxes(gains=0.25, dividend=0.25, base=TaxBase.LAW)


def lawful(grid: Grid) -> Grid:
    """The grid by the law: each reinvested dividend's cost as paid."""
    return replace(grid, plain=grid.reinvested * grid.level)


def moving(seed: int, months: int = 48, assets: int = 3) -> Grid:
    """``world`` with an index of each asset's own that rises and falls (a rate's, not a CPI's)."""
    path = world(seed, months, assets)
    steps = np.random.default_rng(seed + 900).normal(0.0, 0.03, (months + 1, assets))
    level = 3.5 * np.exp(np.cumsum(steps, axis=0))
    paid = path.reinvested * path.level
    return Grid(path.unit, paid / level, level, path.cpi, paid)


def known(seed: int, path: Grid, count: int = 5) -> Lots:
    """Lots bought before the first day, each at an index of its own."""
    held = some_lots(seed, path, count)
    then = np.random.default_rng(seed + 70).uniform(0.7, 1.3, held.units.shape) * path.level[0]
    return Lots(held.units, held.basis, held.basis * then)


def one_lot(units: float, paid: float, index: float = 1.0) -> Lots:
    """A lot of one asset bought when the index stood at ``index``."""
    return Lots(np.array([[units]]), np.array([[paid / index]]), np.array([[paid]]))


# ---------------------------------------------------------------- by hand


@pytest.mark.parametrize(
    ("price", "index", "gain"),
    [
        (1.5, 1.2, 300.0),  # a rise below the gain: the rest is real
        (1.5, 1.8, 0.0),  # a rise above it only cancels it
        (1.5, 0.8, 500.0),  # a fall is ignored
        (0.9, 1.2, -100.0),  # a loss is not enlarged by a rise
        (0.9, 0.95, -50.0),  # and is lessened by a fall
        (0.9, 0.5, 0.0),  # which only cancels it
    ],
)
def test_the_six_cases_of_the_law(price: float, index: float, gain: float) -> None:
    # A thousand units bought at 1 when the index was 1, all sold a month later, beside another
    # thousand with a gain of 200 each at a flat index of their own: a loss is set against it.
    ones = np.ones((2, 2))
    level = np.array([[1.0, 1.0], [index, 1.0]])
    grid = Grid(np.array([[1.0, 1.0], [price, 1.0]]), ones * 0, level, np.ones(2), ones * 0)
    cost = np.array([[1_000.0, 800.0]])
    held = Lots(np.full((1, 2), 1_000.0), cost, cost.copy())
    result = run(Plan(0.0, (1, 1), rule=Rule.PERCENT, percent=0.0), grid, lots=held)
    tax = 1_000 * (price + 1.0) - result.liquidation
    assert tax == pytest.approx(0.25 * max(gain + 200.0, 0.0))


# ---------------------------------------------------------------- the independent scalar model


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("plan", PLANS)
@pytest.mark.parametrize("role", [None, Sale.ON_DATE, Sale.WHEN_EMPTY])
@pytest.mark.parametrize("pooled", [False, True])
def test_the_engine_is_the_scalar_model(
    plan: Plan, role: Sale | None, seed: int, pooled: bool
) -> None:
    grid = moving(seed, months=30)
    apartment = None if role is None else Home(*flows(seed, months=30), role, 14)
    if pooled:
        risen = (1.3, 0.8, 1.05)
        plan = replace(plan, risen=risen)
        shares = np.array(plan.weights) / sum(plan.weights)
        paid = plan.cost_share * plan.capital * shares
        held = Lots(
            (plan.capital * shares / grid.unit[0])[None],
            (paid * risen / grid.level[0])[None],
            paid[None],
        )
        result = run(plan, grid, apartment)
    else:
        held = known(seed, grid)
        result = run(plan, grid, apartment, lots=held)
    for key, values in golden(plan, grid, held, apartment, pooled=pooled).items():
        assert getattr(result, key) == pytest.approx(values, rel=1e-9, abs=1e-5), key


def test_the_caps_bind_in_the_scalar_worlds() -> None:
    # The comparison above says something only where the caps matter.
    grid = moving(1, months=30)
    held = known(1, grid)
    with_caps = run(PLANS[0], grid, lots=held)
    without = run(PLANS[0], replace(grid, plain=None), lots=replace(held, plain=None))
    assert abs(with_caps.tax.sum() - without.tax.sum()) > 100


# ---------------------------------------------------------------- properties


@settings(max_examples=40, deadline=None)
@given(
    seed=st.integers(0, 10_000),
    rule=st.sampled_from([Rule.FIXED, Rule.PERCENT]),
    share=st.floats(0.0, 1.0),
)
def test_a_flat_index_is_the_nominal_base(seed: int, rule: Rule, share: float) -> None:
    path = world(seed, 24, 2)
    flat = np.ones_like(path.unit)
    paid = path.reinvested * path.level
    nominal, law = (
        Grid(path.unit, paid, flat, path.cpi),
        Grid(path.unit, paid, flat, path.cpi, paid),
    )
    plan = Plan(500_000, (2, 1), share, rule, 6_000, percent=0.06, sell=0.003, buy=0.001)
    held = some_lots(seed, nominal, 4)
    for lots, lawful_lots in ((None, None), (held, replace(held, plain=held.basis))):
        want, got = run(plan, nominal, lots=lots), run(plan, law, lots=lawful_lots)
        for key in ("balance", "tax", "net", "sold", "fee"):
            np.testing.assert_allclose(getattr(got, key), getattr(want, key), rtol=1e-9, atol=1e-5)
        assert got.liquidation == pytest.approx(want.liquidation, rel=1e-9, abs=1e-5)


@settings(max_examples=40, deadline=None)
@given(seed=st.integers(0, 10_000), share=st.floats(0.0, 1.0), rise=st.floats(0.5, 2.0))
def test_one_known_lot_is_the_pooled_capital(seed: int, share: float, rise: float) -> None:
    grid = moving(seed, 24, 2)
    plan = Plan(500_000, (2, 1), share, amount=9_000, sell=0.003, risen=(rise, 1.0))
    paid = share * 500_000 * np.array([2 / 3, 1 / 3])
    lot = Lots(
        (500_000 * np.array([2 / 3, 1 / 3]) / grid.unit[0])[None],
        (paid * (rise, 1.0) / grid.level[0])[None],
        paid[None],
    )
    want, got = run(plan, grid), run(plan, grid, lots=lot)
    for key in ("balance", "tax", "net", "sold"):
        np.testing.assert_allclose(getattr(got, key), getattr(want, key), rtol=1e-9, atol=1e-5)


@settings(max_examples=40, deadline=None)
@given(seed=st.integers(0, 10_000))
def test_the_tax_is_never_above_a_quarter_of_what_a_sale_brings(seed: int) -> None:
    grid = moving(seed, 36)
    result = run(PLANS[0], grid, lots=known(seed, grid))
    assert (result.tax >= 0).all()
    assert (result.tax <= 0.25 * result.sold + 1e-9).all()


def test_a_batch_is_its_realizations_one_by_one() -> None:
    grids = [moving(seed, months=30) for seed in (1, 2, 3)]
    held = [known(seed, grid) for seed, grid in zip((1, 2, 3), grids, strict=True)]
    homes = [Home(*flows(seed, months=30), Sale.WHEN_EMPTY) for seed in (1, 2, 3)]
    many = run_many(
        PLANS[0],
        stack(grids),
        replace(
            homes[0],
            cash=np.stack([h.cash for h in homes]),
            worth=np.stack([h.worth for h in homes]),
        ),
        held[0].each(np.stack, *held[1:]),
    )
    for i, grid in enumerate(grids):
        one = run(PLANS[0], grid, homes[i], lots=held[i])
        for key in ("balance", "tax", "net", "sold", "fee", "invested"):
            np.testing.assert_allclose(getattr(many, key)[i], getattr(one, key), rtol=1e-12)


def test_a_side_that_lost_the_cost_as_paid_is_refused() -> None:
    # A dropped cost would drop the caps in silence.
    grid = moving(1, 12)
    held = known(1, grid)
    for lots, of in ((replace(held, plain=None), grid), (held, replace(grid, plain=None))):
        with pytest.raises(ValueError, match="both be by the law"):
            run(PLANS[1], of, lots=lots)
    batch = held.each(lambda v: v[0][None])
    none = np.zeros(13)
    fund = Part(stack([grid]), batch, none, none, fund=True)
    with pytest.raises(ValueError, match="A fund"):
        run_parts(PLANS[1], [fund])
    with pytest.raises(ValueError, match="cannot be put together"):
        held.each(np.concatenate, replace(held, plain=None))
    with pytest.raises(ValueError, match="all be by the law"):
        stack([grid, replace(grid, plain=None)])


# ---------------------------------------------------------------- its grids


def cpi_of(*points: tuple[date, float]) -> CpiPath:
    return CpiPath(np.array([day_number(d) for d, _ in points]), np.array([v for _, v in points]))


#: Down through the two phases' deposits.
FALLING = CpiPath(CPI.days, CPI.values[::-1].copy())
#: Up to the handover, and down after it.
TURNING = cpi_of((date(2019, 12, 1), 100.0), (date(2022, 1, 1), 130.0), (date(2023, 6, 1), 104.0))


def test_a_grid_carries_the_dividends_as_paid() -> None:
    held = asset(dividends=True, seed=3)
    days = np.array([day_number(date(2022, m, 3)) for m in range(1, 13)])
    law, nominal, real = (
        sample_days([held], days, replace(LAW, base=base), TURNING)
        for base in (TaxBase.LAW, TaxBase.NOMINAL, TaxBase.REAL)
    )
    assert law.plain is not None
    assert nominal.plain is None
    assert real.plain is None
    assert law.plain[1:].sum() > 0
    np.testing.assert_allclose(law.plain, nominal.reinvested)
    np.testing.assert_allclose(law.reinvested, real.reinvested)
    np.testing.assert_allclose(law.level, real.level)
    backwards = reverse(law).plain
    assert backwards is not None
    np.testing.assert_allclose(backwards, reverse(nominal).reinvested)


def test_an_assumed_return_below_inflation_pays_no_tax() -> None:
    # 2 % a year against 5 % of inflation: nothing real was gained, and no loss is allowed either.
    cpi = 100.0 * 1.05 ** (np.arange(25) / 12.0)
    plan = Plan(1_000_000, cost_share=1.0, amount=5_000)
    law = run(plan, assumed_grid(24, 0.02, cpi, law=True))
    real = run(plan, assumed_grid(24, 0.02, cpi, real=True))
    assert law.tax.sum() == real.tax.sum() == 0.0
    # On the real base the loss would shelter a later gain; by the law there is none to carry.
    many = run_many(plan, stack([assumed_grid(24, 0.02, cpi, law=True)]))
    assert many.carried[0] == 0.0
    assert run_many(plan, stack([assumed_grid(24, 0.02, cpi, real=True)])).carried[0] > 0.0


# ---------------------------------------------------------------- the handover from the Market tab


@pytest.mark.parametrize(
    "cpi", [TURNING, cpi_of((date(2019, 12, 1), 100.0), (date(2023, 6, 1), 160.0))]
)
@pytest.mark.parametrize("fees", [Fees(buy=0.002, sell=0.005), Fees(sell=0.005, management=0.01)])
def test_the_handover_is_the_market_tabs_account(cpi: CpiPath, fees: Fees) -> None:
    # Handed over on 2022-01-03 and held a year with nothing withdrawn: selling everything then
    # leaves what the Market tab's account leaves. With account fees the two part from the
    # handover on (Withdraw takes them from sales of its own), so then only the day itself.
    held = asset(dividends=True, seed=3)
    rows = [
        Deposit(date(2020, 1, 1), 100_000),
        Deposit(date(2020, 7, 1), 50_000),
        Deposit(date(2021, 1, 4), 80_000),
    ]
    day = date(2022, 1, 3)
    ran = run_market([held], rows, day, fees=fees, taxes=LAW, cpi=cpi)
    grid = sample([held], day, 12, LAW, cpi)
    bought = handover(ran.lots, grid, fees.sell)
    assert bought.plain is not None
    gains = taxable(
        bought.units * grid.unit[0] * (1 - fees.sell), bought.plain, bought.basis * grid.level[0]
    )
    assert gains[:, 0] == pytest.approx([lot.gain for lot in ran.lots])
    if fees.management == 0:
        whole = run_market([held], rows, date(2023, 1, 3), fees=fees, taxes=LAW, cpi=cpi)
        nothing = Plan(0.0, rule=Rule.PERCENT, percent=0.0, sell=fees.sell, buy=fees.buy)
        result = run(nothing, grid, lots=bought)
        assert result.balance[-1] == pytest.approx(whole.value)
        assert result.liquidation == pytest.approx(whole.net_value)


def test_the_yearly_account_hands_on_capped_gains() -> None:
    held = asset(dividends=True, seed=3)
    taxes = replace(LAW, timing=TaxTiming.YEARLY)
    rows = [Deposit(date(2020, 1, 1), 100_000), Deposit(date(2021, 1, 4), 80_000)]
    ran = run_market(
        [held], rows, date(2022, 1, 3), fees=Fees(sell=0.005), taxes=taxes, cpi=TURNING
    )
    given_on = ran.handover
    assert given_on is not None
    for lot in (*given_on.lots, *ran.lots):
        kept = 0.995 * lot.value
        assert lot.gain == pytest.approx(
            float(taxable(*(np.array(x) for x in (kept, lot.plain, lot.indexed))))
        )


@pytest.mark.parametrize("cpi", [CPI, FALLING])
@pytest.mark.parametrize(
    ("timing", "rebalance"),
    [(TaxTiming.END, False), (TaxTiming.YEARLY, False), (TaxTiming.YEARLY, True)],
)
def test_two_phases_hand_on_the_market_tabs_net(
    timing: TaxTiming, rebalance: bool, cpi: CpiPath
) -> None:
    # The switch day's net of the plain account is the Market tab's own, with the law's caps.
    taxes = replace(LAW, timing=timing, rebalance=rebalance)
    assets, rows = two_assets(), deposits()
    got = run_phases(
        Terms(FEES, taxes, (0.6, 0.4)), [replace(path(assets, rows), cpi=cpi)], months=24
    )
    ran = run_market(assets, rows, SWITCH, fees=FEES, taxes=taxes, cpi=cpi)
    assert got.net[0, 0] == pytest.approx(ran.net_value, rel=1e-12)


def test_a_capital_before_the_deposits_keeps_its_index() -> None:
    # The plain account's capital and its index's rise since it was bought, on both ways of
    # reaching the switch: at once, and held through years of deposits.
    risen = (1.4, 0.7)
    terms = Terms(FEES, LAW, (0.6, 0.4), capital=400_000.0, cost_share=0.7, risen=risen)
    assets = [long_asset("AAA", 0.6, seed=3), long_asset("BBB", 0.4, seed=4)]
    alone = Plan(
        400_000.0, (0.6, 0.4), 0.7, Rule.FIXED, 2_500.0, sell=FEES.sell, risen=risen,
        management=FEES.management, monthly_fee=FEES.monthly,
    )  # fmt: skip
    got = run_phases(terms, [path(assets, [], SWITCH, SWITCH)], 60, rule_of(2_500.0)).runs[0]
    want = run_many(alone, stack([sample(assets, SWITCH, 60, LAW, CPI)]))
    for key in ("balance", "tax", "net", "liquidation"):
        assert getattr(got, key) == pytest.approx(getattr(want, key), rel=1e-10), key
    # Held from 2010 with a deposit a month beside it, it still runs (the capital's own book).
    long = run_phases(terms, [path(assets, deposits(FIRST), FIRST, SWITCH)], 24)
    assert np.isfinite(long.runs[0].balance).all()


# ---------------------------------------------------------------- the purchase date's index


def test_the_index_since_the_purchase_lowers_or_raises_the_first_tax() -> None:
    # Everything at 1, half of it cost, sold in a month: without a date 25 % of 500,000. The
    # index 40 % up since the purchase: 25 % of 300,000. A fall by the law changes nothing, and
    # on the real base it raises the tax.
    flat = growing(1, 0.0)
    ones = np.ones((2, 1))
    real = Grid(flat.unit, flat.reinvested, ones, flat.cpi)
    law = replace(real, plain=ones * 0)

    def tax(grid: Grid, risen: float | None) -> float:
        plan = Plan(1_000_000, cost_share=0.5, rule=Rule.PERCENT, percent=0.0)
        plan = plan if risen is None else replace(plan, risen=(risen,))
        nothing: FloatArray = np.zeros(2)
        paid = 1_000_000 - run(plan, grid).liquidation
        assert start_worth(plan, Home(nothing, nothing), 1, law=grid.plain is not None) == (
            pytest.approx([1_000_000 - paid])
        )
        return paid

    assert tax(real, None) == tax(law, None) == pytest.approx(125_000)
    assert tax(real, 1.4) == tax(law, 1.4) == pytest.approx(75_000)
    assert tax(law, 0.8) == pytest.approx(125_000)
    assert tax(real, 0.8) == pytest.approx(150_000)
    assert tax(law, 3.0) == 0.0
