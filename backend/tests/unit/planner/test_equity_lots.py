"""Hand vectors of the lot engine (ES3, ``app.planner.equity_lots``): the offerings, the limit and
the leftover, the sale bars, the 102 and 3(i) splits, the year's tax over all its lots, the
unsold layer and the index."""

from __future__ import annotations

import numpy as np
import pytest

from app.planner.equity_lots import (
    LIMIT_USD,
    EsppPlan,
    Holding,
    Leftover,
    Lots,
    Salary,
    curve,
    espp_lots,
    index_net,
    sale_bars,
    settle,
    verified,
    years,
)
from app.planner.income_tax import tax_year, year_tax

DAY = 86_400


def _t(day: str) -> int:
    return int(np.datetime64(day, "s").astype(np.int64))


def _days(first: str, last: str) -> np.ndarray:
    return np.arange(_t(first), _t(last) + DAY, DAY, dtype=np.int64)


def _tax(pay: float, y: int, work: float, capital: float) -> float:
    def total(w: float, k: float) -> float:
        return year_tax(pay, tax_year(y), one_time=w, capital=k, by_month=False).total

    return total(work, capital) - total(0.0, 0.0)


NO_SALARY = Salary(monthly=10_000.0, growth=0.0, year=2020)


def _first(lots: Lots) -> Lots:
    """The first lot (a few sparse bars make every later offering buy on the same bar)."""
    return lots.take(np.arange(len(lots)) == 0)


def _flat(time: np.ndarray, price: float = 100.0) -> np.ndarray:
    return np.full(len(time), price)


def test_offering_price_shares_and_carry() -> None:
    time = _days("2020-01-01", "2020-12-31")
    s = _flat(time)
    s[time == _t("2020-07-01")] = 80.0  # the purchase day of the first offering
    plan = EsppPlan(start=_t("2020-01-01"), contribution=0.1, limit=False)
    r = espp_lots(time, s, np.full(len(time), 4.0), plan, NO_SALARY, dollars=True)
    first = r.offerings[0]
    # Six months of 1,000 = 6,000 shekels = 1,500 dollars at 4; E = 0.85 * min(100, 80) = 68.
    assert first.contributed == pytest.approx(6_000.0)
    assert first.price == pytest.approx(68.0)
    assert first.shares == 22.0  # 1,500 / 68 = 22.06
    # The second offering (Jul-Dec) buys on 1 January 2021, after the last bar: not made, so
    # the carry of the first is refunded.
    assert len(r.offerings) == 1
    assert first.refunded == pytest.approx((1_500.0 - 22 * 68.0) * 4.0)
    assert r.lots.reference[0] == 80.0  # answer 9: the purchase day's price


def test_second_offering_and_last_carry_refunded() -> None:
    time = _days("2020-01-01", "2021-01-05")
    plan = EsppPlan(start=_t("2020-01-01"), contribution=0.1, limit=False)
    r = espp_lots(time, _flat(time), np.full(len(time), 4.0), plan, NO_SALARY, dollars=True)
    assert len(r.offerings) == 2
    # 1,500 dollars at 85 = 17 shares, 55 dollars left; the second has 1,555: 18 shares, 25 left.
    assert [o.shares for o in r.offerings] == [17.0, 18.0]
    assert r.offerings[1].carried_in == pytest.approx(55.0 * 4.0)
    assert r.offerings[1].refunded == pytest.approx(25.0 * 4.0)
    assert len(r.paid) == 12
    assert r.paid.sum() == pytest.approx(12_000.0)


@pytest.mark.parametrize(
    ("leftover", "shares", "refunded"),
    [("fraction", 1_500.0 / 85.0, 0.0), ("refund", 17.0, 55.0 * 4.0)],
)
def test_leftover_modes(leftover: Leftover, shares: float, refunded: float) -> None:
    time = _days("2020-01-01", "2020-07-10")
    plan = EsppPlan(start=_t("2020-01-01"), contribution=0.1, limit=False, leftover=leftover)
    r = espp_lots(time, _flat(time), np.full(len(time), 4.0), plan, NO_SALARY, dollars=True)
    assert r.offerings[0].shares == pytest.approx(shares)
    assert r.offerings[0].refunded == pytest.approx(refunded)


def test_the_limit_cuts_and_refunds() -> None:
    time = _days("2020-01-01", "2020-12-31")
    # 60,000 a month at 15 %: 54,000 shekels = 18,000 dollars at 3 an offering.
    salary = Salary(monthly=60_000.0, growth=0.0, year=2020)
    s = _flat(time)
    s[time >= _t("2020-03-01")] = 50.0  # E = 0.85 * 50 = 42.5; the limit values at 100
    plan = EsppPlan(start=_t("2020-01-01"))
    r = espp_lots(time, s, np.full(len(time), 3.0), plan, salary, dollars=True)
    o = r.offerings[0]
    # Without it, 18,000 / 42.5 = 423 shares worth 42,300 at the offering start's 100.
    assert o.limited
    assert o.shares == 250.0  # 25,000 / 100
    assert o.shares * 100.0 <= LIMIT_USD
    assert o.refunded == pytest.approx((18_000.0 - 250 * 42.5) * 3.0)
    off = espp_lots(time, s, np.full(len(time), 3.0), plan, salary, dollars=False)
    assert off.offerings[0].shares == 423.0  # a shekel stock: no section 423 limit


def test_an_offering_before_the_first_bar_is_skipped() -> None:
    time = _days("2020-03-01", "2020-12-31")
    plan = EsppPlan(start=_t("2020-01-01"), lookback_months=3)
    r = espp_lots(time, _flat(time), np.ones(len(time)), plan, NO_SALARY, dollars=False)
    assert r.skipped == 1
    assert time[r.offerings[0].start_bar] == _t("2020-04-01")


def test_sale_bars_next_trading_day() -> None:
    time = np.array([_t("2020-01-02"), _t("2022-01-03"), _t("2022-01-05")], dtype=np.int64)
    s = np.array([100.0, 100.0, 100.0])
    r = espp_lots(time, s, np.ones(3), EsppPlan(start=_t("2019-07-02")), NO_SALARY, dollars=False)
    lots = _first(r.lots)
    assert lots.bar.tolist() == [0]  # bought on 2 January 2020
    # The 24 months end on 2 January 2022, a day with no bar: the first bar after it.
    assert sale_bars(time, lots, "capital", 3).tolist() == [1]
    assert sale_bars(time, lots, "quick", 3).tolist() == [0]
    assert sale_bars(time, lots, "hold", 3).tolist() == [-1]
    assert sale_bars(time, lots, "keep", 3).tolist() == [-1]


def _one_lot(track: str = "102") -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    time = np.array(
        [_t("2020-01-01"), _t("2020-07-01"), _t("2021-07-01"), _t("2022-07-01")], dtype=np.int64
    )
    return time, np.array([100.0, 120.0, 150.0, 90.0]), np.array([3.0, 3.5, 3.4, 3.2])


def test_split_before_and_after_the_24_months() -> None:
    time, s, rate = _one_lot()
    plan = EsppPlan(start=_t("2020-01-01"), contribution=0.1, limit=False, leftover="fraction")
    lots = _first(espp_lots(time, s, rate, plan, NO_SALARY, dollars=True).lots)
    n = lots.shares[0]
    assert lots.paid[0] == pytest.approx(85.0)  # 0.85 * min(100, 120)
    early = settle(time, s, rate, lots, np.array([2]), NO_SALARY)
    # Before the 24 months: the whole gain 150 - 85 is work income at the sale day's rate.
    assert early.work[0] == pytest.approx(65.0 * n * 3.4)
    assert early.capital[0] == 0.0
    assert early.tax[0] == pytest.approx(_tax(120_000.0, 2021, 65.0 * n * 3.4, 0.0))
    late = settle(time, s, rate, lots, np.array([3]), NO_SALARY)
    # After them, at 90: w = min(120 - 85, 90 - 85) = 5, the capital part 0.
    assert late.work[0] == pytest.approx(5.0 * n * 3.2)
    assert late.capital[0] == pytest.approx(0.0)
    assert late.net[0] == pytest.approx(90.0 * n * 3.2 - _tax(120_000.0, 2022, 5.0 * n * 3.2, 0))


def test_a_loss_is_offset_alone_at_the_capital_rate() -> None:
    time, s, rate = _one_lot()
    s = s.copy()
    s[3] = 60.0
    plan = EsppPlan(start=_t("2020-01-01"), contribution=0.1, limit=False, leftover="fraction")
    lots = _first(espp_lots(time, s, rate, plan, NO_SALARY, dollars=True).lots)
    out = settle(time, s, rate, lots, np.array([3]), NO_SALARY)
    loss = -25.0 * lots.shares[0] * 3.2
    assert out.work[0] == 0.0
    assert out.capital[0] == pytest.approx(loss)
    assert out.tax[0] == pytest.approx(0.25 * loss)  # a refund
    assert out.years[0].losses == pytest.approx(loss)


def test_3i_discount_is_salary_in_the_purchase_year() -> None:
    time, s, rate = _one_lot()
    plan = EsppPlan(
        start=_t("2020-01-01"), contribution=0.1, limit=False, leftover="fraction", track="3i"
    )
    lots = _first(espp_lots(time, s, rate, plan, NO_SALARY, dollars=True).lots)
    n = lots.shares[0]
    out = settle(time, s, rate, lots, np.array([2]), NO_SALARY)
    discount = 35.0 * n * 3.5  # (120 - 85) at the purchase day's rate
    gain = 30.0 * n * 3.4  # 150 - 120 at the sale day's rate, all capital
    assert out.work[0] == pytest.approx(discount)
    assert out.capital[0] == pytest.approx(gain)
    assert [y.year for y in out.years] == [2020, 2021]
    assert out.tax[0] == pytest.approx(
        _tax(120_000.0, 2020, discount, 0.0) + _tax(120_000.0, 2021, 0.0, gain)
    )
    # 3(i) has no 24 months: "at the 24 months" sells at the purchase.
    assert sale_bars(time, lots, "capital", 3).tolist() == [1]


def test_a_year_taxes_its_lots_together_and_shares_it_pro_rata() -> None:
    time = _days("2020-01-01", "2023-12-31")
    rng = np.random.default_rng(3)
    s = 100.0 * np.exp(np.cumsum(rng.normal(0.001, 0.01, len(time))))
    rate = np.full(len(time), 3.5)
    salary = Salary(monthly=30_000.0, growth=0.0, year=2020)
    lots = espp_lots(time, s, rate, EsppPlan(start=_t("2020-01-01")), salary, dollars=True).lots
    sale = np.full(len(lots), len(time) - 1)  # every lot sold on the last bar, in 2023
    out = settle(time, s, rate, lots, sale, salary)
    (row,) = out.years
    assert row.total == pytest.approx(_tax(360_000.0, 2023, row.work, row.capital))
    assert out.tax.sum() == pytest.approx(row.total)
    # Together the lots pay more than each alone (the bracket rises).
    alone = sum(
        settle(time, s, rate, lots.take(np.arange(len(lots)) == i), sale[:1], salary).tax[0]
        for i in range(len(lots))
    )
    assert out.tax.sum() > alone


def test_unsold_lots_are_a_layer_on_the_last_year() -> None:
    time = _days("2020-01-01", "2021-12-31")
    s = np.linspace(100.0, 200.0, len(time))
    rate = np.full(len(time), 3.0)
    lots = espp_lots(time, s, rate, EsppPlan(start=_t("2020-01-01")), NO_SALARY, dollars=True)
    lots = lots.lots
    sale = np.array([len(time) - 30] + [-1] * (len(lots) - 1))
    out = settle(time, s, rate, lots, sale, NO_SALARY)
    assert out.sold.tolist() == [True] + [False] * (len(lots) - 1)
    assert [y.year for y in out.years] == [2021]
    w_sold = out.work[0]
    w_unsold = float(out.work[1:].sum())
    layer = _tax(120_000.0, 2021, w_sold + w_unsold, 0.0) - _tax(120_000.0, 2021, w_sold, 0.0)
    assert out.unsold_tax.total == pytest.approx(layer)
    assert out.tax[1:].sum() == pytest.approx(layer)


def test_insurance_off() -> None:
    time, s, rate = _one_lot()
    plan = EsppPlan(start=_t("2020-01-01"), contribution=0.1, limit=False, leftover="fraction")
    lots = _first(espp_lots(time, s, rate, plan, NO_SALARY, dollars=True).lots)
    on = settle(time, s, rate, lots, np.array([2]), NO_SALARY)
    off = settle(time, s, rate, lots, np.array([2]), NO_SALARY, insurance=False)
    assert on.insurance[0] > 0.0
    assert off.insurance[0] == 0.0
    assert off.income[0] == pytest.approx(on.income[0])


def test_index_net() -> None:
    time, s, rate = _one_lot()
    plan = EsppPlan(start=_t("2020-01-01"), contribution=0.1, limit=False, leftover="fraction")
    lots = _first(espp_lots(time, s, rate, plan, NO_SALARY, dollars=True).lots)
    index = np.array([10.0, 20.0, 30.0, 25.0])
    proceeds, net = index_net(time, index, rate, lots, np.array([2]))
    units = lots.spent[0] / (20.0 * 3.5)
    assert proceeds[0] == pytest.approx(units * 30.0 * 3.4)
    assert net[0] == pytest.approx(proceeds[0] - 0.25 * units * 10.0 * 3.4)


def test_curve_ends_with_everything_valued_on_the_last_bar() -> None:
    time = _days("2020-01-01", "2022-06-30")
    s = np.linspace(100.0, 150.0, len(time))
    rate = np.full(len(time), 3.5)
    r = espp_lots(time, s, rate, EsppPlan(start=_t("2020-01-01")), NO_SALARY, dollars=True)
    keep = sale_bars(time, r.lots, "keep", 3)
    c = curve([Holding(time, s, rate, r.lots, keep, s, rate)], NO_SALARY, r.paid_time, r.paid)
    final = settle(time, s, rate, r.lots, keep, NO_SALARY)
    put = float(r.paid[r.paid_time <= time[-1]].sum())
    assert c.contributed[-1] == pytest.approx(put)
    assert c.plan[-1] == pytest.approx(put - r.lots.spent.sum() + final.net.sum())
    assert c.time[-1] == time[-1]


def test_years_and_unverified() -> None:
    assert years(np.array([_t("2019-12-31"), _t("2020-01-01")])).tolist() == [2019, 2020]
    assert verified() is False


def test_the_offering_s_24_months_count_from_its_own_start() -> None:
    # Weekday bars only: the purchase date, Saturday 1 July 2023, buys on Friday 30 June.
    time = _days("2022-12-26", "2023-12-29")
    time = time[(time // DAY + 3) % 7 < 5]
    plan = EsppPlan(start=_t("2023-01-01"), contribution=0.1, limit=False, period_start="offering")
    r = espp_lots(time, _flat(time), np.ones(len(time)), plan, NO_SALARY, dollars=True)
    assert r.lots.bar[0] == int(np.searchsorted(time, _t("2023-06-30")))
    assert r.offerings[0].start == _t("2023-01-01")
    assert r.lots.capital_from[0] == _t("2025-01-01")
