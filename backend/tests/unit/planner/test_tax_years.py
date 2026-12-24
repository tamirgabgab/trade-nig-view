"""The market account taxed as it goes (``app.planner.tax_years``): an independent day-by-day
golden model, hand cases and properties."""

from __future__ import annotations

import calendar
from dataclasses import replace
from datetime import date, timedelta
from typing import Any

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.planner.capital_gains import LAW, LENIENT, STRICT, LossRules
from app.planner.deposits import Deposit, Recurring, day_number, expand
from app.planner.fills import FillMode
from app.planner.inflation import CpiPath, assumed_cpi
from app.planner.market import (
    AssetData,
    Fees,
    FillSpec,
    PlanError,
    TaxBase,
    Taxes,
    TaxTiming,
    run_market,
)
from tests.unit.planner.test_market import END, FLAT_CPI, START, asset, business_days

YEARLY = Taxes(timing=TaxTiming.YEARLY)

# ---------------------------------------------------------------- the golden model


#: A year's or a sale's results: [gains, losses] in Israel, then abroad.
type Results = list[list[float]]


def _piece(proceeds: float, cost: float, indexed: float, law: bool) -> float:
    """A sold piece's result, written out again (by the law: circular 10/2025's rule)."""
    if not law:
        return proceeds - indexed
    gain, inflation = proceeds - cost, indexed - cost
    if gain >= 0:
        return gain - min(max(inflation, 0.0), gain)
    return min(gain - min(inflation, 0.0), 0.0)


def _slips(paid: list[tuple[float, float, AssetData]], taxes: Taxes) -> list[dict[str, float]]:
    """What a loss may be set against of the dividends ``paid`` (amount, Israel's rate, asset), the
    one that saves most first. The dividends taxed abroad are one basket (ADR 0250): a loss saves
    the whole rate until the tax withheld there covers Israel's on the rest, and nothing after."""
    rules, whole = taxes.losses, taxes.dividend
    if whole > 0.25:
        return []
    slips = [
        (amount, rate, a.abroad, a.withheld)
        for amount, rate, a in paid
        if rules.funds or not a.fund
    ]
    if not rules.pro_rata_credit:
        basket = [x for x in slips if x[2] and x[3] > 0]
        slips = [x for x in slips if x not in basket]
        gross = sum(x[0] for x in basket)
        covered = sum(x[0] * min(x[3], whole) for x in basket) / whole
        slips += [(gross - covered, whole, True, 0.0), (covered, 0.0, True, 0.0)]
    return [
        {"left": amount, "rate": rate, "abroad": abroad}
        for amount, rate, abroad, _ in sorted(slips, key=lambda x: -x[1])
        if rate > 0 or (abroad and rules.foreign_first)
    ]


def _by_source(
    year: Results, carried: float, paid: list[tuple[float, float, AssetData]], taxes: Taxes
) -> tuple[float, float, float]:
    """(taxable, refund, carried) by where each loss came from (RM0), one loss at a time through
    the pockets it may fill, in order; written apart from ``capital_gains.settle``."""
    rules = taxes.losses
    (up, down), (up_abroad, down_abroad) = year
    if not rules.set_off:
        return up + up_abroad, 0.0, 0.0
    gains = {"home": up, "abroad": up_abroad}
    slips = _slips(paid, taxes)
    back = 0.0

    def fill(loss: float, route: list[str]) -> float:
        nonlocal back
        for pocket in route:
            if pocket in gains:
                take = min(gains[pocket], loss)
                gains[pocket] -= take
                loss -= take
                continue
            for slip in slips:
                if pocket == "slips" or slip["abroad"]:
                    take = min(slip["left"], loss)
                    slip["left"] -= take
                    loss -= take
                    back += take * slip["rate"] * rules.dividends
        return loss

    last = ["slips"] if rules.dividends else []
    rest = fill(-down_abroad, ["abroad", "slips abroad", "home", *last])
    rest += fill(-down, ["home", "abroad", *last])
    taxed = gains["home"] + gains["abroad"]
    used = min(carried, taxed)
    return taxed - used, back, (carried - used + rest) if rules.carry else 0.0


def golden(  # noqa: PLR0915 - a deliberately plain day-by-day loop
    assets: list[AssetData],
    deposits: list[Deposit],
    end: date,
    fees: Fees,
    taxes: Taxes,
    cpi: CpiPath,
) -> dict[str, Any]:
    """The account as a calendar-day loop over lists of lots, first in first out by hand,
    independent of ``prepare`` and ``run_yearly``; a purchase fills at its bar's close."""
    weights = [a.weight / sum(x.weight for x in assets) for a in assets]
    lots: list[list[dict[str, float]]] = [[] for _ in assets]
    pending = [(j, a) for j in range(len(deposits)) for a in range(len(assets))]
    keep = 1 - fees.sell
    monthly_rate = 1 - (1 - fees.management) ** (1 / 12)
    law = taxes.base is TaxBase.LAW
    #: The year's results by where the issuer is: [up, down] in Israel, [up, down] abroad (RM0).
    results = [[0.0, 0.0], [0.0, 0.0]]
    state: dict[str, float] = {"carried": 0.0, "fees": 0.0}
    dividends = [0.0] * len(assets)
    years: list[dict[str, float]] = []

    def lost(a: int) -> float:
        return max(taxes.dividend, assets[a].withheld)

    def level(a: int, s: int) -> float:
        base = taxes.base
        if base is TaxBase.REAL or (base is TaxBase.LAW and not assets[a].foreign):
            return float(cpi.at(int(assets[a].days[s])))
        if base in (TaxBase.CURRENCY, TaxBase.LAW):
            return float(assets[a].fx[s])
        return 1.0

    def bar(a: int, d: int) -> int:
        return int(np.searchsorted(assets[a].days, d, side="right")) - 1

    def price(a: int, d: int) -> float:
        s = bar(a, d)
        return float(assets[a].close[s] * assets[a].fx[s])

    def units_of(a: int) -> float:
        return sum(lot["units"] for lot in lots[a])

    def sale(d: int, fraction: float, factor: float, apply: bool) -> tuple[float, Results]:
        """Sell ``fraction`` of every asset, oldest lots first: (proceeds, its results)."""
        proceeds = 0.0
        result = [[0.0, 0.0], [0.0, 0.0]]
        for a in range(len(assets)):
            want = fraction * units_of(a)
            for lot in lots[a]:
                if want <= 0:
                    break
                sold = lot["units"] if fraction >= 1 else min(lot["units"], want)
                want -= sold
                part = sold / lot["units"] if lot["units"] > 0 else 0.0
                p = factor * sold * price(a, d)
                proceeds += p
                got = _piece(
                    p, part * lot["cost"], part * lot["indexed"] * level(a, bar(a, d)), law
                )
                result[int(assets[a].abroad)][int(got <= 0)] += got
                if apply:
                    lot["units"] -= sold
                    lot["cost"] *= 1 - part
                    lot["indexed"] *= 1 - part
        return proceeds, result

    def buy(a: int, d: int, money: float) -> None:
        s = bar(a, d)
        units = money / (1 + fees.buy) / (assets[a].close[s] * assets[a].fx[s])
        lots[a].append({"units": units, "cost": money, "indexed": money / level(a, s)})

    def add(extra: Results) -> Results:
        return [
            [x + y for x, y in zip(*rows, strict=True)] for rows in zip(results, extra, strict=True)
        ]

    def settled(year: Results) -> tuple[float, float, float]:
        """(taxable, refund, carried) of the year: one pool (the lenient rules, all there was
        before RM0), or by where each loss came from."""
        paid = [
            (dividends[a], max(lost(a) - assets[a].withheld, 0.0), assets[a])
            for a in range(len(assets))
        ]
        if taxes.losses.foreign_first:
            return _by_source(year, state["carried"], paid, taxes)
        net, carried = sum(map(sum, year)), state["carried"]
        if net >= 0:
            used = min(carried, net)
            return net - used, 0.0, carried - used
        loss, offset, refund = -net, 0.0, 0.0
        for slip in _slips(paid, taxes):
            take = min(slip["left"], loss - offset)
            offset += take
            refund += take * slip["rate"]
        return 0.0, refund, carried + loss - offset

    def close(d: int, year: int, sold_out: bool) -> None:
        value = sum(units_of(a) * price(a, d) for a in range(len(assets)))

        def due(fraction: float) -> float:
            sold = sale(d, fraction, keep, apply=False)[1] if fraction > 0 else [[0.0] * 2] * 2
            taxed, refund, _ = settled(add(sold))
            return taxes.gains * taxed - refund

        if not sold_out and due(0.0) > 0 and value > 0:
            low, high = 0.0, 1.0
            if due(1.0) >= keep * value:
                low = high
            for _ in range(60):
                if low >= high:
                    break
                mid = (low + high) / 2
                low, high = (mid, high) if mid * keep * value < due(mid) else (low, mid)
            results[:] = add(sale(d, high, keep, apply=True)[1])
        taxed, refund, carried = settled(results)
        # A year may owe tax and get dividend tax back (RM0: a loss from abroad spent on dividends
        # from abroad beside an Israeli gain): the refund pays the tax first.
        back = refund - taxes.gains * taxed
        if back > 0 and not sold_out:
            for a in range(len(assets)):
                buy(a, d, back * weights[a])
        years.append({"year": year, "taxable": taxed, "tax": taxes.gains * taxed,
                      "refund": refund, "carried": carried})  # fmt: skip
        state.update(carried=carried)
        results[:] = [[0.0, 0.0], [0.0, 0.0]]
        dividends[:] = [0.0] * len(assets)

    def rebalance(d: int) -> None:
        value = [units_of(a) * price(a, d) for a in range(len(assets))]
        after = sum(value)
        sellers = [v > w * after for v, w in zip(value, weights, strict=True)]
        for _ in range(len(assets) + 1):
            num = sum(
                v * (keep if s else 1 + fees.buy) for v, s in zip(value, sellers, strict=True)
            )
            den = sum(
                w * (keep if s else 1 + fees.buy) for w, s in zip(weights, sellers, strict=True)
            )
            after = num / den
            moved = [v > w * after for v, w in zip(value, weights, strict=True)]
            if moved == sellers:
                break
            sellers = moved
        for a in range(len(assets)):
            if sellers[a]:
                want = (value[a] - weights[a] * after) / price(a, d)
                for lot in lots[a]:
                    if want <= 0:
                        break
                    sold = min(lot["units"], want)
                    want -= sold
                    part = sold / lot["units"] if lot["units"] > 0 else 0.0
                    p = keep * sold * price(a, d)
                    got = _piece(
                        p, part * lot["cost"], part * lot["indexed"] * level(a, bar(a, d)), law
                    )
                    results[int(assets[a].abroad)][int(got <= 0)] += got
                    lot["units"] -= sold
                    lot["cost"] *= 1 - part
                    lot["indexed"] *= 1 - part
        for a in range(len(assets)):
            if not sellers[a]:
                buy(a, d, (1 + fees.buy) * (weights[a] * after - value[a]))

    day = min(x.day for x in deposits)
    while day <= end:
        d = day_number(day)
        for a, data in enumerate(assets):
            s = bar(a, d)
            if s < 0 or data.days[s] != d:
                continue
            if s > 0:
                gross = data.factor[s] / data.factor[s - 1]
                gross *= (1 + data.dividend_yield) ** ((data.days[s] - data.days[s - 1]) / 365.25)
                for lot in lots[a]:
                    paid = lot["units"] * (gross - 1) * data.close[s] * data.fx[s]
                    dividends[a] += paid
                    added = (1 - lost(a)) * paid
                    lot["cost"] += added
                    lot["indexed"] += added / level(a, s)
                    lot["units"] += lot["units"] * (1 - lost(a)) * (gross - 1)
            for j, b in list(pending):
                if b == a and day_number(deposits[j].day) <= d:
                    pending.remove((j, b))
                    buy(a, d, deposits[j].amount * (1 - fees.deposit) * weights[a])
        if day.day == calendar.monthrange(day.year, day.month)[1] and day < end:
            value = sum(units_of(a) * price(a, d) for a in range(len(assets)))
            if value > 0:
                fee = min(value, value * monthly_rate + fees.monthly)
                phi = min(fee / value, 1 - 1e-9)
                proceeds, result = sale(d, phi, 1.0, apply=True)
                state["fees"] += proceeds
                results[:] = add(result)
            if day.month == 12:
                if taxes.rebalance:
                    rebalance(d)
                close(d, day.year, sold_out=False)
        day += timedelta(days=1)
    d = day_number(end)
    value = sum(units_of(a) * price(a, d) for a in range(len(assets)))
    results[:] = add(sale(d, 1.0, keep, apply=True)[1])
    close(d, end.year, sold_out=True)
    final = years[-1]
    return {
        "value": value,
        "tax": sum(y["tax"] for y in years),
        "net_value": keep * value - final["tax"] + final["refund"],
        "account_fees": state["fees"],
        "years": years,
    }


def _assets(seed: int) -> list[AssetData]:
    rng = np.random.default_rng(seed)
    n = len(business_days(START - timedelta(days=10), END + timedelta(days=5)))
    fx = 3.5 * np.exp(np.cumsum(rng.normal(0, 0.004, n)))
    # A fall through the first year and a half, then a rise: losses carried, then used.
    drift = np.concatenate((np.full(n // 2, -0.003), np.full(n - n // 2, 0.004)))
    falling = asset("FFF", 60, seed=seed + 30, dividends=True)
    close = falling.close * np.exp(np.cumsum(drift))
    return [
        replace(asset("AAA", 25, seed=seed, dividends=True, fx=fx), withheld=0.3, foreign=True),
        asset("BBB", 15, seed=seed + 10, fx=fx, dividend_yield=0.015),
        replace(falling, close=close, open=close, high=close, low=close),
    ]


@pytest.mark.parametrize("base", list(TaxBase))
@pytest.mark.parametrize("rebalance", [False, True])
@pytest.mark.parametrize("seed", [1, 2])
@pytest.mark.parametrize(
    "losses",
    [LENIENT, LAW, STRICT, LossRules(set_off=False), LossRules(pro_rata_credit=True)],
    ids=["lenient", "law", "strict", "none", "part"],
)
def test_the_engine_equals_the_golden_model(
    base: TaxBase, rebalance: bool, seed: int, losses: LossRules
) -> None:
    """``AAA`` is an American share whose dividends were all taxed there, ``BBB`` an Israeli fund,
    ``FFF`` a share that falls and pays dividends: Israeli, or from abroad when rebalanced, with
    15 % withheld there."""
    rng = np.random.default_rng(seed)
    assets = _assets(seed)
    assets[0] = replace(assets[0], abroad=True)
    assets[1] = replace(assets[1], fund=True)
    assets[2] = replace(assets[2], abroad=rebalance, withheld=0.15 * rebalance)
    cpi = assumed_cpi(day_number(START), day_number(END), mu=0.03, sigma=0.02, phi=0.5, rng=rng)
    deposits = expand(
        [Deposit(START, 10_000.0), Deposit(date(2021, 7, 31), 5_000.0)],
        [Recurring(date(2020, 1, 31), 1_500.0, count=34)],
    )
    fees = Fees(deposit=0.005, buy=0.001, sell=0.002, management=0.03, monthly=15.0)
    # Seed 1 sets the losses against the dividends; seed 2's dividends are taxed above 25 %,
    # so its losses are carried to the next years.
    dividend = 0.25 if seed == 1 else 0.3
    taxes = Taxes(gains=0.25, dividend=dividend, base=base, timing=TaxTiming.YEARLY,
                  rebalance=rebalance, losses=losses)  # fmt: skip
    result = run_market(
        assets, deposits, END, fees=fees, taxes=taxes, fill=FillSpec(FillMode.CLOSE), cpi=cpi
    )
    want = golden(assets, deposits, END, fees, taxes, cpi)
    for name in ("value", "tax", "net_value", "account_fees"):
        assert getattr(result, name) == pytest.approx(want[name], rel=1e-9, abs=1e-6), name
    assert len(result.years) == len(want["years"])
    for got, row in zip(result.years, want["years"], strict=True):
        assert got.year == row["year"]
        for name in ("taxable", "tax", "refund", "carried"):
            assert getattr(got, name) == pytest.approx(row[name], rel=1e-9, abs=1e-6), name
    if losses in (STRICT, LossRules(set_off=False)):
        assert not any(y.refund or y.carried for y in result.years)
    elif seed == 1:
        assert any(y.refund > 0 for y in result.years)
    else:
        assert any(y.carried > 0 for y in result.years)
        assert any(y.set_off > 0 for y in result.years)


# ---------------------------------------------------------------- hand cases


def _steps(prices: list[tuple[date, float]], *, dividends: list[date] | None = None) -> AssetData:
    """A price that holds each level from its date on (every calendar day a bar), with a 2 %
    dividend on the dates given."""
    first, last = prices[0][0], END + timedelta(days=5)
    days = np.arange(day_number(first), day_number(last) + 1, dtype=np.int64)
    close = np.empty(len(days))
    for when, level in prices:
        close[days >= day_number(when)] = level
    factor = np.ones(len(days))
    for when in dividends or []:
        factor[days >= day_number(when)] *= 1.02
    factor /= factor[-1]
    return AssetData("STP", 1.0, days, close, close, close, close, factor, np.ones(len(days)))


def test_a_loss_carried_forward_is_set_against_the_next_years_gain() -> None:
    # 10,000 at 100; down to 60 and sold by the fee... no fees: nothing is sold before the end,
    # so a loss needs a sale. A rebalance between two assets sells the winner and buys the loser.
    up = _steps([(START, 100.0), (date(2020, 6, 1), 150.0)])
    down = replace(_steps([(START, 100.0), (date(2020, 6, 1), 50.0)]), symbol="DWN")
    deposits = [Deposit(START, 20_000.0)]
    taxes = replace(YEARLY, rebalance=True)
    result = run_market([up, down], deposits, END, taxes=taxes, cpi=FLAT_CPI)
    first = result.years[0]
    # 2020's rebalance sells half of the winner's gain: 10,000 bought, 15,000 worth, 20,000
    # in all: 2,500 of it sold, its cost 2,500 / 1.5: a gain of 833.33; the tax sale adds more.
    assert first.year == 2020
    assert first.gains > 833.3
    assert first.tax == pytest.approx(0.25 * first.taxable)
    assert first.carried == 0.0


def test_a_years_loss_returns_that_years_dividend_tax_and_carries_the_rest() -> None:
    # Bought at 100 on 2020-01-01, a 2 % dividend on 2020-03-02, the price down to 50 on
    # 2020-06-01: the fee sells a part at a loss every month end after; the year's loss returns
    # the dividend's tax (2 % of the units times 25 %) and carries the rest.
    data = _steps(
        [(START, 100.0), (date(2020, 6, 1), 50.0), (date(2021, 6, 1), 120.0)],
        dividends=[date(2020, 3, 2)],
    )
    fees = Fees(management=0.5)  # about 5.6 % a month: a loss larger than the dividend
    result = run_market(
        [data], [Deposit(START, 10_000.0)], END, fees=fees, taxes=YEARLY, cpi=FLAT_CPI
    )
    first, second, third = result.years[:3]
    assert first.losses < 0
    # 2 % of 100 units, less what January's and February's fees sold.
    assert 170.0 < first.dividends < 200.0
    assert first.against_dividends == pytest.approx(first.dividends)
    assert first.refund == pytest.approx(0.25 * first.dividends)
    assert first.carried == pytest.approx(-(first.gains + first.losses) - first.dividends)
    assert first.tax == 0.0
    # 2021 still sells at a loss before the price recovers: the loss grows, nothing to refund.
    assert second.carried == pytest.approx(first.carried - second.gains - second.losses)
    # 2022's gain is all set against the carried loss: no tax, the loss shrinks by it.
    assert third.set_off == pytest.approx(third.gains + third.losses)
    assert third.tax == 0.0
    assert third.carried == pytest.approx(second.carried - third.set_off)
    # Above 25 % on dividends the year's loss is only carried.
    heavy = run_market(
        [data],
        [Deposit(START, 10_000.0)],
        END,
        fees=fees,
        taxes=replace(YEARLY, dividend=0.3),
        cpi=FLAT_CPI,
    )
    assert heavy.years[0].refund == 0.0


def test_a_loss_not_carried_on_is_still_handed_over_for_the_rest_of_its_year() -> None:
    """RM0: the plan ends in September; the withdrawals of the same year may still use the loss."""
    data = _steps([(START, 100.0), (date(2020, 6, 1), 50.0)])
    end = date(2020, 9, 30)

    def left(rules: LossRules) -> tuple[float, float]:
        result = run_market(
            [data], [Deposit(START, 10_000.0)], end, fees=Fees(management=0.5),
            taxes=replace(YEARLY, losses=rules), cpi=FLAT_CPI,
        )  # fmt: skip
        assert result.handover is not None
        return result.handover.carried, result.years[-1].carried

    law, _ = left(LAW)
    assert law > 0
    assert left(replace(LAW, carry=False)) == (pytest.approx(law), 0.0)
    assert left(replace(LAW, set_off=False)) == (0.0, 0.0)


def test_the_tax_withheld_abroad_is_credited_up_to_israels() -> None:
    data = _steps([(START, 100.0)], dividends=[date(2020, 3, 2), date(2021, 3, 1)])
    for withheld, israeli in ((0.1, 0.15), (0.3, 0.0)):
        foreign = replace(data, withheld=withheld)
        result = run_market([foreign], [Deposit(START, 10_000.0)], END, taxes=YEARLY, cpi=FLAT_CPI)
        year = result.years[0]
        assert year.foreign_tax == pytest.approx(withheld * year.dividends)
        assert year.dividend_tax == pytest.approx(israeli * year.dividends)
        # At the end, the same: the dividends lose the larger of the two rates.
        at_end = run_market([foreign], [Deposit(START, 10_000.0)], END, cpi=FLAT_CPI)
        assert at_end.foreign_tax == pytest.approx(sum(y.foreign_tax for y in result.years))
        assert at_end.dividend_tax == pytest.approx(result.dividend_tax)


def test_a_loss_returns_the_whole_rate_until_the_foreign_tax_covers_the_rest() -> None:
    """A dividend of about 200 with 10 % withheld abroad, then a fall of 1 %: each shekel of the
    loss, about 100, returns 25 % of it, not the 15 % Israel took (ADR 0250). By its part, 15 %."""
    data = _steps([(START, 100.0), (date(2020, 6, 1), 99.0)], dividends=[date(2020, 3, 2)])
    foreign = replace(data, withheld=0.1, abroad=True)
    for losses, rate in ((LAW, 0.25), (LossRules(pro_rata_credit=True), 0.15)):
        taxes = replace(YEARLY, losses=losses)
        money = [Deposit(START, 10_000.0)]
        result = run_market([foreign], money, date(2020, 12, 30), taxes=taxes, cpi=FLAT_CPI)
        year = result.years[-1]
        assert 90 < year.against_dividends < 0.6 * year.dividends
        assert year.refund == pytest.approx(rate * year.against_dividends)
        assert year.dividend_tax == pytest.approx(0.15 * year.dividends)


def test_by_the_law_at_the_end_a_gain_below_inflation_is_not_taxed_nor_a_loss() -> None:
    # 10,000 at 100, sold at 110 while the CPI rose 20 %: a nominal gain of 1,000, an
    # inflationary amount of 2,000 capped at it: nothing taxed (form 1399, note 18). The real
    # base would count a loss of 1,000 instead.
    data = _steps([(START, 100.0), (date(2021, 1, 4), 110.0)])
    cpi = CpiPath(np.array([day_number(START), day_number(END)]), np.array([100.0, 120.0]))
    deposits = [Deposit(START, 10_000.0)]
    law = run_market([data], deposits, END, taxes=Taxes(base=TaxBase.LAW), cpi=cpi)
    real = run_market([data], deposits, END, taxes=Taxes(base=TaxBase.REAL), cpi=cpi)
    assert law.taxable_gain == pytest.approx(0.0, abs=1e-9)
    assert real.taxable_gain == pytest.approx(11_000.0 - 12_000.0)
    # A foreign asset's index is the exchange rate: the dollar fell 10 %, the price rose 20 %
    # (circular 10/2025, example 3): the whole nominal gain is real, the CPI plays no part.
    rose = _steps([(START, 100.0), (date(2021, 1, 4), 120.0)])
    fx = np.where(rose.days >= day_number(date(2021, 1, 4)), 3.15, 3.5)
    dollar = replace(rose, fx=fx, foreign=True)
    law = run_market([dollar], deposits, END, taxes=Taxes(base=TaxBase.LAW), cpi=cpi)
    units = 10_000.0 / (100.0 * 3.5)
    assert law.taxable_gain == pytest.approx(units * 120.0 * 3.15 - 10_000.0)


def test_rebalancing_needs_the_tax_by_year() -> None:
    with pytest.raises(PlanError, match="tax by year"):
        run_market([asset()], [Deposit(START, 1.0)], END, taxes=Taxes(rebalance=True), cpi=FLAT_CPI)


def test_a_loss_counted_as_a_shield_returns_its_tax() -> None:
    data = _steps([(START, 100.0), (date(2021, 6, 1), 80.0)])
    deposits = [Deposit(START, 10_000.0)]
    plain = run_market([data], deposits, END, cpi=FLAT_CPI)
    shield = run_market([data], deposits, END, taxes=Taxes(shield=True), cpi=FLAT_CPI)
    yearly = run_market([data], deposits, END, taxes=replace(YEARLY, shield=True), cpi=FLAT_CPI)
    assert plain.tax == 0.0
    assert plain.net_value == pytest.approx(8_000.0)
    # (8,000 - 10,000) * 25 % = -500: the loss's tax counted as money.
    assert shield.tax == pytest.approx(-500.0)
    assert shield.net_value == pytest.approx(8_500.0)
    # Taxed every year the same: its tax and its net value agree.
    assert yearly.tax == pytest.approx(-500.0)
    assert yearly.net_value == pytest.approx(8_500.0)


def test_a_rebalanced_account_is_its_deposits_shares() -> None:
    # A rebalance and a tax sale move money between the lots: the deposit rows still add up
    # to the account, each its share of it from the day it joined.
    up = _steps([(START, 100.0), (date(2020, 6, 1), 150.0)])
    down = replace(_steps([(START, 100.0), (date(2020, 6, 1), 50.0)]), symbol="DWN")
    deposits = [Deposit(START, 20_000.0), Deposit(date(2021, 2, 1), 10_000.0)]
    taxes = replace(YEARLY, rebalance=True)
    result = run_market([up, down], deposits, END, taxes=taxes, cpi=FLAT_CPI)
    rows = result.deposits
    assert sum(r.value for r in rows) == pytest.approx(result.value, rel=1e-12)
    # The second deposit joined an account worth 19,6xx at its own value, and the price held.
    assert rows[1].value == pytest.approx(10_000.0, rel=1e-9)


def test_the_gross_return_counts_the_years_tax_as_money_taken_out() -> None:
    # A price that grows at a constant rate: before tax, any deposits earn that rate, however
    # the tax is paid. The fee sells every month, so every year pays a tax.
    a = asset("STP", price=10.0)
    years = (a.days - a.days[0]) / 365.25
    close = 10.0 * 1.08**years
    growing = replace(a, open=close, high=close, low=close, close=close)
    deposits = expand([Deposit(START, 10_000.0)], [Recurring(date(2020, 3, 1), 500.0, count=20)])
    fees = Fees(management=0.01)
    at_end = run_market([growing], deposits, END, fees=fees, cpi=FLAT_CPI)
    yearly = run_market([growing], deposits, END, fees=fees, taxes=YEARLY, cpi=FLAT_CPI)
    assert sum(y.tax for y in yearly.years[:-1]) > 0
    assert yearly.xirr_gross == pytest.approx(at_end.xirr_gross, abs=2e-4)
    assert yearly.xirr_net is not None
    assert yearly.xirr_gross is not None
    assert yearly.xirr_net < yearly.xirr_gross


# ---------------------------------------------------------------- properties


@settings(max_examples=25, deadline=None)
@given(
    seed=st.integers(0, 10_000),
    base=st.sampled_from(list(TaxBase)),
    dividends=st.booleans(),
    monthly=st.sampled_from([0.0, 20.0]),
)
def test_as_it_goes_never_pays_less_than_nothing_and_without_sales_equals_the_end(
    seed: int, base: TaxBase, dividends: bool, monthly: float
) -> None:
    rng = np.random.default_rng(seed)
    assets = [asset("AAA", 2, seed=seed, dividends=dividends), asset("BBB", 1, seed=seed + 1)]
    cpi = assumed_cpi(day_number(START), day_number(END), mu=0.02, sigma=0.02, rng=rng)
    deposits = expand([Deposit(START, 5_000.0)], [Recurring(date(2020, 3, 1), 500.0, count=20)])
    fees = Fees(sell=0.002, monthly=monthly)
    at_end = run_market(assets, deposits, END, fees=fees, taxes=Taxes(base=base), cpi=cpi)
    yearly = run_market(
        assets, deposits, END, fees=fees, taxes=Taxes(base=base, timing=TaxTiming.YEARLY), cpi=cpi
    )
    paid = sum(y.tax + y.dividend_tax + y.foreign_tax - y.refund for y in yearly.years)
    assert paid >= 0
    assert all(y.tax >= 0 and y.taxable >= 0 and y.carried >= 0 for y in yearly.years)
    sold_before = monthly > 0
    lost = any(y.losses < 0 for y in yearly.years)
    if not sold_before and not lost and at_end.taxable_gain >= 0:
        assert yearly.tax == pytest.approx(at_end.tax, rel=1e-9, abs=1e-6)
        assert yearly.net_value == pytest.approx(at_end.net_value, rel=1e-9, abs=1e-6)
    # The market itself does not change with the tax: same purchases, same value path until a
    # year's tax is first paid.
    assert yearly.path_value[0] == pytest.approx(at_end.path_value[0], rel=1e-12)
