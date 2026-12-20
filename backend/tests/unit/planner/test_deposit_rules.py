"""Deposits that follow the path (TY4): value averaging in both engines against an independent
day-by-day golden model, buy the dip and a glide path by hand, and their properties."""

from __future__ import annotations

import calendar
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from app.planner.deposit_rules import Averaging, Rates, averaging, dip, glide
from app.planner.deposits import Deposit, Recurring, day_number, expand
from app.planner.fills import FillMode
from app.planner.inflation import CpiPath, assumed_cpi
from app.planner.market import (
    AssetData,
    Fees,
    FillSpec,
    MarketResult,
    PlanError,
    Taxes,
    TaxTiming,
    run_market,
)
from tests.unit.planner.test_market import END, FLAT_CPI, START, asset, business_days

CLOSE = FillSpec(FillMode.CLOSE)
YEARLY_NO_TAX = Taxes(gains=0.0, dividend=0.0, timing=TaxTiming.YEARLY)


def stepped(
    prices: list[tuple[date, float]], symbol: str = "STP", weight: float = 1.0
) -> AssetData:
    """A price that holds each level from its date on, every calendar day a bar."""
    days = np.arange(day_number(prices[0][0]), day_number(END + timedelta(days=5)) + 1)
    close = np.empty(len(days))
    for when, level in prices:
        close[days >= day_number(when)] = level
    ones = np.ones(len(days))
    return AssetData(symbol, weight, days, close, close, close, close, ones, ones)


def _plan() -> list[Deposit]:
    """Two one-off deposits, the second on a monthly saving's day (index 20, after it)."""
    return expand(
        [Deposit(START, 10_000.0), Deposit(date(2021, 7, 31), 5_000.0)],
        [Recurring(date(2020, 1, 31), 1_500.0, count=34)],
    )


def _assets(seed: int) -> list[AssetData]:
    rng = np.random.default_rng(seed)
    n = len(business_days(START - timedelta(days=10), END + timedelta(days=5)))
    fx = 3.5 * np.exp(np.cumsum(rng.normal(0, 0.004, n)))
    return [
        asset("AAA", 60, seed=seed, dividends=True, fx=fx),
        asset("BBB", 30, seed=seed + 10, fx=fx, dividend_yield=0.015),
        asset("CCC", 10, seed=seed + 20, dividends=True),
    ]


def _recurring(deposits: list[Deposit]) -> list[bool]:
    return [d.amount == 1_500.0 for d in deposits]


def _typed(deposits: list[Deposit], result: MarketResult) -> list[Deposit]:
    """The deposits at the amounts a rule decided, the zero ones left out."""
    return [
        Deposit(d.day, row.amount, d.at)
        for d, row in zip(deposits, result.deposits, strict=True)
        if row.amount > 0
    ]


# ---------------------------------------------------------------- value averaging: golden


def golden_averaging(
    assets: list[AssetData],
    deposits: list[Deposit],
    fees: Fees,
    dividend_tax: float,
    rate: float,
    cpi: CpiPath | None,
    decided: list[bool],
    most_times: float,
) -> tuple[list[float], float]:
    """Value averaging as a calendar-day loop over lots, independent of ``averaging`` and the
    engines: the target as a double sum, each decided amount on its purchase day from the lots'
    value on the bar before and what that day's earlier deposits bought; returns the amounts
    and the account's value on the end day."""

    def index(d: date) -> float:
        return 1.0 if cpi is None else float(cpi.at(day_number(d)))

    target = [
        sum(
            deposits[i].amount
            * (1 + rate) ** ((deposits[j].day - deposits[i].day).days / 365.25)
            * index(deposits[j].day)
            / index(deposits[i].day)
            for i in range(j + 1)
        )
        for j in range(len(deposits))
    ]
    weights = [a.weight / sum(x.weight for x in assets) for a in assets]
    amounts = [d.amount for d in deposits]
    lots: list[dict[str, float]] = []
    pending = list(range(len(deposits)))
    monthly_rate = 1 - (1 - fees.management) ** (1 / 12)
    day = deposits[0].day
    while day <= END:
        d = day_number(day)
        s = int(np.searchsorted(assets[0].days, d, side="right")) - 1
        if assets[0].days[s] == d:  # one calendar for every asset
            today = 0.0  # what today's earlier deposits buy, net of their fees
            for j in [j for j in pending if day_number(deposits[j].day) <= d]:
                if decided[j]:  # before today's dividends: every lot's units on the bar before
                    worth = today + sum(
                        lot["units"] * assets[int(lot["asset"])].close[s - 1]
                        * assets[int(lot["asset"])].fx[s - 1]
                        for lot in lots
                    )  # fmt: skip
                    most = most_times * amounts[j] if most_times > 0 else np.inf
                    amounts[j] = min(max(target[j] - worth, 0.0), most)
                today += amounts[j] * (1 - fees.deposit) / (1 + fees.buy)
            for a, data in enumerate(assets):
                gross = data.factor[s] / data.factor[s - 1]
                gross *= (1 + data.dividend_yield) ** ((data.days[s] - data.days[s - 1]) / 365.25)
                for lot in lots:
                    if lot["asset"] == a:
                        lot["units"] *= 1 + (1 - dividend_tax) * (gross - 1)
            for j in [j for j in pending if day_number(deposits[j].day) <= d]:
                pending.remove(j)
                for a, data in enumerate(assets):
                    money = amounts[j] * (1 - fees.deposit) * weights[a]
                    units = money / (1 + fees.buy) / data.close[s] / data.fx[s]
                    lots.append({"asset": a, "units": units})
        if day.day == calendar.monthrange(day.year, day.month)[1] and day < END:
            s = int(np.searchsorted(assets[0].days, d, side="right")) - 1
            worth = [
                lot["units"] * assets[int(lot["asset"])].close[s] * assets[int(lot["asset"])].fx[s]
                for lot in lots
            ]
            value = sum(worth)
            if value > 0:
                phi = min(value * monthly_rate + fees.monthly, value) / value
                for lot in lots:
                    lot["units"] *= 1 - phi
        day += timedelta(days=1)
    t = int(np.searchsorted(assets[0].days, day_number(END), side="right")) - 1
    value = sum(
        lot["units"] * assets[int(lot["asset"])].close[t] * assets[int(lot["asset"])].fx[t]
        for lot in lots
    )
    return amounts, value


@pytest.mark.parametrize("real", [False, True])
@pytest.mark.parametrize("seed", [1, 2])
def test_value_averaging_equals_the_golden_model(real: bool, seed: int) -> None:
    rng = np.random.default_rng(seed)
    assets = _assets(seed)
    deposits = _plan()
    cpi = assumed_cpi(day_number(START), day_number(END), mu=0.03, sigma=0.02, phi=0.5, rng=rng)
    fees = Fees(deposit=0.005, buy=0.001, sell=0.002, management=0.006, monthly=15.0)
    taxes = Taxes(gains=0.25, dividend=0.25)
    decided = _recurring(deposits)
    rule = averaging(deposits, decided, 0.05, cpi if real else None, 3.0, sell=False)
    result = run_market(
        assets, deposits, END, fees=fees, taxes=taxes, fill=CLOSE, cpi=cpi, averaging=rule
    )
    amounts, value = golden_averaging(
        assets, deposits, fees, 0.25, 0.05, cpi if real else None, decided, 3.0
    )
    got = [row.amount for row in result.deposits]
    assert got == pytest.approx(amounts, rel=1e-9, abs=1e-6)
    assert result.value == pytest.approx(value, rel=1e-9)
    # The rule moved the amounts both ways, within its bounds; one-off deposits as typed.
    assert min(got) == 0.0 or min(a for a, k in zip(got, decided, strict=True) if k) < 1_500.0
    assert max(got[k] for k in range(len(got)) if decided[k]) <= 4_500.0 + 1e-9
    assert [g for g, k in zip(got, decided, strict=True) if not k] == [10_000.0, 5_000.0]


def test_the_decided_amounts_run_as_typed_give_the_same_account() -> None:
    # The amounts are written into the purchases in place: the same account as typing them.
    assets, deposits = _assets(3), _plan()
    fees = Fees(deposit=0.005, buy=0.001, sell=0.002, management=0.006, monthly=15.0)
    rule = averaging(deposits, _recurring(deposits), 0.08, None, 2.0, sell=False)
    for taxes in (Taxes(gains=0.25, dividend=0.25), replace(YEARLY_NO_TAX, gains=0.25)):
        kw = {"fees": fees, "taxes": taxes, "fill": CLOSE, "cpi": FLAT_CPI}
        ruled = run_market(assets, deposits, END, averaging=rule, **kw)  # type: ignore[arg-type]
        typed = run_market(assets, _typed(deposits, ruled), END, **kw)  # type: ignore[arg-type]
        for name in ("value", "tax", "net_value", "deposited", "commissions", "account_fees"):
            assert getattr(ruled, name) == pytest.approx(getattr(typed, name), rel=1e-9), name


@pytest.mark.parametrize("dividend", [0.0, 0.25])
def test_both_engines_decide_the_same_amounts_without_a_gains_tax(dividend: float) -> None:
    assets = _assets(4)
    assets[0] = replace(assets[0], withheld=0.3)  # above the dividend tax: the larger is lost
    deposits = _plan()
    fees = Fees(deposit=0.005, buy=0.001, management=0.01, monthly=5.0)
    rule = averaging(deposits, _recurring(deposits), 0.06, None, 3.0, sell=False)
    taxes = Taxes(gains=0.0, dividend=dividend)
    kw = {"fees": fees, "cpi": FLAT_CPI, "averaging": rule}
    end = run_market(assets, deposits, END, taxes=taxes, **kw)  # type: ignore[arg-type]
    yearly = run_market(
        assets,
        deposits,
        END,
        taxes=replace(taxes, timing=TaxTiming.YEARLY),
        **kw,  # type: ignore[arg-type]
    )
    got = [row.amount for row in yearly.deposits]
    assert got == pytest.approx([row.amount for row in end.deposits], rel=1e-9, abs=1e-6)
    assert yearly.value == pytest.approx(end.value, rel=1e-9)


def test_on_the_path_every_amount_is_the_typed_one() -> None:
    # A constant price and r = 0: the account is always on its path.
    deposits = expand([], [Recurring(START, 1_000.0, count=24)])
    rule = averaging(deposits, [True] * 24, 0.0, None, 3.0, sell=False)
    result = run_market([asset(price=10.0)], deposits, END, cpi=FLAT_CPI, averaging=rule)
    assert [row.amount for row in result.deposits] == pytest.approx([1_000.0] * 24)
    assert result.value == pytest.approx(24_000.0)


def test_an_amount_never_reads_a_later_bar() -> None:
    # Changing every bar from a deposit's purchase on leaves its amount and the earlier ones,
    # the one-off bought on its bar (index 19) included.
    assets, deposits = _assets(5), _plan()
    rule = averaging(deposits, _recurring(deposits), 0.05, None, 3.0, sell=False)
    base = run_market(assets, deposits, END, cpi=FLAT_CPI, averaging=rule)
    j = 20
    cut = int(np.searchsorted(assets[0].days, day_number(deposits[j].day), side="left"))
    rng = np.random.default_rng(9)
    moved: list[AssetData] = []
    for a in assets:
        close = a.close.copy()
        close[cut:] *= np.exp(np.cumsum(rng.normal(0, 0.05, len(close) - cut)))
        moved.append(replace(a, close=close, open=close, high=close, low=close))
    after = run_market(moved, deposits, END, cpi=FLAT_CPI, averaging=rule)
    before = [row.amount for row in base.deposits][: j + 1]
    assert [row.amount for row in after.deposits][: j + 1] == pytest.approx(before, rel=1e-12)
    assert [row.amount for row in after.deposits] != [row.amount for row in base.deposits]


def _jump() -> tuple[AssetData, list[Deposit]]:
    """A price of 10 that doubles mid-February 2022, and four monthly savings of 1,000."""
    doubling = stepped([(START, 10.0), (date(2022, 2, 15), 20.0)])
    return doubling, expand([], [Recurring(date(2022, 1, 3), 1_000.0, count=4)])


def test_selling_above_the_path_by_hand() -> None:
    a, deposits = _jump()
    rule = averaging(deposits, [True] * 4, 0.0, None, 0.0, sell=True)
    result = run_market([a], deposits, END, taxes=YEARLY_NO_TAX, cpi=FLAT_CPI, averaging=rule)
    # 100 units, then 100 more; worth 4,000 against a path of 3,000 in March: a quarter of the
    # account (50 units at 20) is sold on March 31; April's 1,000 tops 150 units up to 4,000.
    assert [row.amount for row in result.deposits] == pytest.approx([1_000.0, 1_000.0, 0, 1_000])
    assert result.sales == [(day_number(date(2022, 3, 31)), pytest.approx(1_000.0))]
    assert result.value == pytest.approx(4_000.0)
    # The sale reached the hand: the return counts it (3,000 in, 1,000 out, 4,000 at the end).
    assert result.xirr_net is not None
    assert result.xirr_net > 0.5
    # Taxed in its year: 50 units bought at 10 sold at 20 (first in, first out), and the
    # units at 10 the year's tax T sells: T = 0.25 (500 + T / 2).
    taxed = run_market(
        [a], deposits, END, taxes=replace(YEARLY_NO_TAX, gains=0.25), cpi=FLAT_CPI, averaging=rule
    )
    assert taxed.years[0].year == 2022
    assert taxed.years[0].tax == pytest.approx(1_000.0 / 7)
    assert taxed.years[0].gains == pytest.approx(500.0 + 500.0 / 7)


def test_selling_above_the_path_needs_the_tax_by_year() -> None:
    a, deposits = _jump()
    rule = averaging(deposits, [True] * 4, 0.0, None, 0.0, sell=True)
    with pytest.raises(PlanError, match="tax by year"):
        run_market([a], deposits, END, cpi=FLAT_CPI, averaging=rule)
    # Without selling, the same month buys nothing.
    plain = averaging(deposits, [True] * 4, 0.0, None, 0.0, sell=False)
    result = run_market([a], deposits, END, cpi=FLAT_CPI, averaging=plain)
    assert [row.amount for row in result.deposits] == pytest.approx([1_000.0, 1_000.0, 0, 0])
    assert result.sales == []


def test_the_target_path_by_hand() -> None:
    deposits = [Deposit(date(2021, 1, 1), 100.0), Deposit(date(2022, 1, 1), 100.0)]
    rule = averaging(deposits, [False, True], 0.1, None, 2.0, sell=False)
    assert rule.target == pytest.approx([100.0, 100.0 * 1.1 ** (365 / 365.25) + 100.0])
    assert rule.most.tolist() == [np.inf, 200.0]
    assert not rule.sells
    assert isinstance(rule, Averaging)
    with pytest.raises(PlanError):
        averaging(deposits, [True, True], -1.0, None, 2.0, sell=False)


# ---------------------------------------------------------------- a glide path


def test_the_glide_weights_by_hand() -> None:
    path = glide([0.0, 3.0], date(2020, 1, 1), date(2024, 1, 1), steps=False)
    first = np.array([1.0, 0.0])
    days = np.array([day_number(d) for d in (date(2019, 6, 1), date(2022, 1, 1), date(2025, 1, 1))])
    assert path.at(first, days)[:, 1] == pytest.approx([0.0, 731 / 1461, 1.0])
    stepped = replace(path, steps=True)
    days = np.array(
        [day_number(d) for d in (date(2020, 12, 31), date(2021, 1, 2), date(2023, 6, 1))]
    )
    assert stepped.at(first, days)[:, 1] == pytest.approx([0.0, 0.25, 0.75])
    with pytest.raises(PlanError):
        glide([0.0, 0.0], date(2020, 1, 1), date(2024, 1, 1), steps=False)
    # Under a year, the steps reach the target on the end day only.
    short = glide([0.0, 1.0], date(2024, 3, 1), date(2024, 12, 31), steps=True)
    days = np.array([day_number(d) for d in (date(2024, 11, 1), date(2024, 12, 31))])
    assert short.at(first, days)[:, 1].tolist() == [0.0, 1.0]


@pytest.mark.parametrize("taxes", [Taxes(), Taxes(timing=TaxTiming.YEARLY, rebalance=True)])
def test_a_glide_path_to_todays_mix_is_todays_mix(taxes: Taxes) -> None:
    assets, deposits = _assets(6), _plan()
    still = glide([60, 30, 10], START, END, steps=False)
    fees = Fees(deposit=0.005, buy=0.001, sell=0.002, management=0.006)
    kw = {"fees": fees, "taxes": taxes, "cpi": FLAT_CPI}
    plain = run_market(assets, deposits, END, **kw)  # type: ignore[arg-type]
    glided = run_market(assets, deposits, END, glide=still, **kw)  # type: ignore[arg-type]
    for name in ("value", "tax", "net_value", "commissions", "xirr_net"):
        assert getattr(glided, name) == getattr(plain, name), name


def test_each_deposit_buys_its_days_weights_and_a_rebalance_its_years() -> None:
    a = stepped([(START, 10.0)], "AAA")
    b = stepped([(START, 20.0)], "BBB", 0.0)
    path = glide([0.0, 1.0], START, END, steps=False)
    middle = START + (END - START) / 2
    deposits = [Deposit(START, 1_000.0), Deposit(middle, 1_000.0)]
    result = run_market([a, b], deposits, END, cpi=FLAT_CPI, glide=path)
    lots = {(lot.deposit, lot.symbol): lot.cost for lot in result.lots}
    assert lots[(0, "AAA")] == pytest.approx(1_000.0)
    assert lots[(1, "AAA")] == pytest.approx(1_000.0 * (1 - (middle - START).days / 1097))
    # A yearly rebalance returns to the weights of its year's end: the last one (December 31,
    # 2022) holds its share in BBB when BBB doubles the next day.
    doubles = stepped([(START, 20.0), (date(2023, 1, 1), 40.0)], "BBB", 0.0)
    taxes = Taxes(timing=TaxTiming.YEARLY, rebalance=True)
    yearly = run_market([a, doubles], deposits, END, taxes=taxes, cpi=FLAT_CPI, glide=path)
    done = (date(2022, 12, 31) - START).days / 1097
    assert yearly.value == pytest.approx(2_000.0 * (1 + done), rel=1e-9)


# ---------------------------------------------------------------- buy the dip


def _rates(value: float) -> Rates:
    return Rates(np.array([0], dtype=np.int64), np.array([value]))


def _savings(first: date, count: int) -> list[Deposit]:
    return expand([], [Recurring(first, 1_000.0, count=count)])


def test_a_fall_of_0_buying_everything_is_the_typed_schedule() -> None:
    assets = _assets(7)
    saving, one_off = _savings(date(2020, 3, 2), 20), [Deposit(START, 5_000.0)]
    got = dip(assets, saving, one_off, END, rates=_rates(0.04), spread=0.005, tax=0.15,
              fall=0.0, share=1.0)  # fmt: skip
    assert got.deposits == sorted([*one_off, *saving], key=lambda d: d.day)
    assert (got.cash, got.interest, got.interest_tax) == (0.0, 0.0, 0.0)
    assert all(got.bought)


def test_the_cash_earns_the_rate_less_the_spread_taxed_each_year_by_hand() -> None:
    flat = stepped([(START, 10.0)])
    saving = [Deposit(date(2021, 12, 1), 1_000.0), Deposit(date(2022, 1, 3), 1_000.0)]
    got = dip([flat], saving, [], date(2022, 2, 1), rates=_rates(0.04), spread=0.005, tax=0.15,
              fall=0.1, share=1.0)  # fmt: skip
    first = 1_000.0 * (1.035 ** (33 / 365.25) - 1)
    cash = 2_000.0 + 0.85 * first
    second = cash * (1.035 ** (29 / 365.25) - 1)
    assert got.deposits == []
    assert got.interest == pytest.approx(first + second, rel=1e-12)
    assert got.interest_tax == pytest.approx(0.15 * (first + second), rel=1e-12)
    assert got.cash == pytest.approx(cash + 0.85 * second, rel=1e-12)
    # A rate below the spread earns nothing; the last saving day can take the cash in.
    none = dip([flat], saving, [], date(2022, 2, 1), rates=_rates(0.004), spread=0.005,
               tax=0.15, fall=0.1, share=1.0, last_in=True)  # fmt: skip
    assert none.interest == 0.0
    assert none.cash == 0.0
    assert none.deposits == [Deposit(date(2022, 1, 3), 2_000.0)]


def test_the_cash_keeps_the_tax_due_on_its_interest() -> None:
    # 4 % a year on the cash, then a fall that buys everything: the year's tax due stays, and
    # is paid from it; the last day pays it before all the rest goes in.
    falling = stepped([(START, 10.0), (date(2021, 6, 15), 8.0)])
    saving = _savings(date(2021, 2, 1), 6)
    kw = {"rates": _rates(0.04), "spread": 0.0, "tax": 0.25, "fall": 0.1, "share": 1.0}
    got = dip([falling], saving, [], END, **kw)  # type: ignore[arg-type]
    assert got.bought == [False] * 5 + [True]
    assert got.cash >= 0.0
    assert got.interest_tax == pytest.approx(0.25 * got.interest, rel=1e-12)
    handed = dip([falling], saving[:5], [], END, last_in=True, **kw)  # type: ignore[arg-type]
    assert handed.cash == 0.0
    assert sum(d.amount for d in handed.deposits) == pytest.approx(
        5_000.0 + 0.75 * handed.interest, rel=1e-12
    )


def test_the_dip_buys_the_cash_when_the_mix_is_down_from_its_peak() -> None:
    falling = stepped([(START, 10.0), (date(2021, 3, 15), 8.5), (date(2021, 4, 15), 10.0)])
    saving = _savings(date(2021, 2, 1), 6)
    one_off = [Deposit(date(2021, 2, 1), 500.0)]
    kw = {"rates": _rates(0.0), "spread": 0.0, "tax": 0.15, "fall": 0.1}
    got = dip([falling], saving, one_off, END, share=1.0, **kw)  # type: ignore[arg-type]
    assert got.falls == pytest.approx([0.0, 0.0, 0.15, 0.0, 0.0, 0.0])
    assert got.bought == [False, False, True, False, False, False]
    assert got.deposits == [*one_off, Deposit(date(2021, 4, 1), 3_000.0)]
    assert got.cash == pytest.approx(3_000.0)
    half = dip([falling], saving, one_off, END, share=0.5, **kw)  # type: ignore[arg-type]
    assert half.deposits[-1] == Deposit(date(2021, 4, 1), 1_500.0)
    assert half.cash == pytest.approx(4_500.0)


def test_the_peak_comes_from_all_the_history_and_the_mix() -> None:
    # 12 through 2020, then 10: the first saving day is already 1/6 down.
    high = stepped([(START, 12.0), (date(2021, 1, 1), 10.0)])
    saving = _savings(date(2021, 2, 1), 3)
    kw = {"rates": _rates(0.0), "spread": 0.0, "tax": 0.0, "share": 1.0}
    got = dip([high], saving, [], END, fall=0.1, **kw)  # type: ignore[arg-type]
    assert got.falls == pytest.approx([1 / 6] * 3)
    assert got.deposits == saving
    # Half the mix in a flat asset: the mix is 1/12 down, short of 10 %.
    flat = stepped([(START, 50.0)], "FLT")
    mixed = dip([high, flat], saving, [], END, fall=0.1, **kw)  # type: ignore[arg-type]
    assert mixed.falls == pytest.approx([1 / 12] * 3)
    assert mixed.deposits == []


def test_a_fall_never_reads_a_later_bar() -> None:
    assets = _assets(8)
    saving = _savings(date(2020, 6, 1), 24)
    kw = {"rates": _rates(0.02), "spread": 0.0, "tax": 0.15, "fall": 0.05, "share": 0.5}
    base = dip(assets, saving, [], END, **kw)  # type: ignore[arg-type]
    j = 10
    cut = int(np.searchsorted(assets[0].days, day_number(saving[j].day), side="left"))
    moved: list[AssetData] = []
    for a in assets:
        close = a.close.copy()
        close[cut:] *= 0.5
        moved.append(replace(a, close=close))
    after = dip(moved, saving, [], END, **kw)  # type: ignore[arg-type]
    assert after.falls[: j + 1] == base.falls[: j + 1]
    assert after.falls != base.falls
    with pytest.raises(PlanError):
        dip(assets, saving, [], END, fall=1.0, rates=_rates(0.0), spread=0.0, tax=0.0, share=1.0)


def test_the_dip_starts_where_every_asset_has_a_shekel_price() -> None:
    # A plan on the mix's first bar has no close before it: no fall there (the index starts at
    # 1), and none while a dollar asset has no rate yet.
    kw = {"rates": _rates(0.0), "spread": 0.0, "tax": 0.0, "fall": 0.05, "share": 1.0}
    falling = stepped([(START, 10.0), (date(2020, 3, 10), 9.0)])
    saving = _savings(START, 4)
    got = dip([falling], saving, [], END, **kw)  # type: ignore[arg-type]
    assert got.falls == pytest.approx([0.0, 0.0, 0.0, 0.1])
    late = falling.fx.copy()
    late[falling.days < day_number(date(2020, 3, 20))] = np.nan
    dollar = replace(stepped([(START, 20.0)], "USD"), fx=late)
    mixed = dip([falling, dollar], saving, [], END, **kw)  # type: ignore[arg-type]
    assert mixed.falls == pytest.approx([0.0, 0.0, 0.0, 0.0])
