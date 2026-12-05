"""Hand vectors of the lot engine's RSU source (ES4, ``app.planner.equity_lots``): the grant value,
the vesting schedule with its cliff, grants a year apart, the unvested and the skipped grants, the
RSU's 102 split, and lots of two stocks taxed together (``join`` then ``tax_lots``)."""

from __future__ import annotations

import numpy as np
import pytest

from app.planner.equity_lots import (
    EsppPlan,
    Holding,
    RsuPlan,
    Salary,
    curve,
    espp_lots,
    join,
    rsu_lots,
    sale_bars,
    split,
    tax_lots,
)
from app.planner.income_tax import tax_year, year_tax

DAY = 86_400
SALARY = Salary(monthly=30_000.0, growth=0.0, year=2020)


def _t(day: str) -> int:
    return int(np.datetime64(day, "s").astype(np.int64))


def _days(first: str, last: str) -> np.ndarray:
    return np.arange(_t(first), _t(last) + DAY, DAY, dtype=np.int64)


def _tax(pay: float, y: int, work: float, capital: float) -> float:
    def total(w: float, k: float) -> float:
        return year_tax(pay, tax_year(y), one_time=w, capital=k, by_month=False).total

    return total(work, capital) - total(0.0, 0.0)


def _market(first: str = "2019-10-01", last: str = "2026-06-30") -> tuple[np.ndarray, ...]:
    time = _days(first, last)
    s = 50.0 + np.arange(len(time)) * 0.05  # a rising line: each day's close is known
    return time, s, np.full(len(time), 3.5)


def test_the_grant_value_and_a_quarterly_schedule_after_a_year_s_cliff() -> None:
    time, s, _ = _market()
    plan = RsuPlan(start=_t("2020-01-15"), grant=160.0, grant_in="shares", grants=1)
    r = rsu_lots(time, s, plan)
    g = int(np.searchsorted(time, _t("2020-01-15")))
    a = float(s[g - 30 : g].mean())  # the 30 days before the grant's day, that day excluded
    assert r.lots.reference.tolist() == pytest.approx([a] * len(r.lots))
    # 16 quarterly tranches of 10; the first 4 vest together on the cliff, 15 Jan 2021.
    vested = [str(np.datetime64(int(t), "s").astype("datetime64[D]")) for t in time[r.lots.bar]]
    assert vested[:3] == ["2021-01-15", "2021-04-15", "2021-07-15"]
    assert vested[-1] == "2024-01-15"
    assert r.lots.shares.tolist() == [40.0] + [10.0] * 12
    assert r.unvested == 0.0
    assert (r.lots.paid == 0.0).all()
    assert (r.lots.spent == 0.0).all()
    assert (r.lots.start == _t("2020-01-15")).all()
    # The 24 months run from the grant, whatever the vest.
    assert (r.lots.capital_from == _t("2022-01-15")).all()


def test_a_cliff_between_tranches_and_a_vest_on_a_weekend() -> None:
    time, s, _ = _market()
    time, s = time[(time // DAY + 3) % 7 < 5], s[(time // DAY + 3) % 7 < 5]  # weekdays only
    plan = RsuPlan(
        start=_t("2020-01-15"), grant=12.0, grant_in="shares", grants=1, vest_years=1,
        cliff_months=7, vest_every=3,
    )  # fmt: skip
    r = rsu_lots(time, s, plan)
    # Tranches at 3, 6, 9 and 12 months; the first two vest on the 7-month cliff, 15 Aug 2020,
    # a Saturday: the first bar on or after it, Monday 17 Aug.
    assert time[r.lots.bar].tolist() == [_t("2020-08-17"), _t("2020-10-15"), _t("2021-01-15")]
    assert r.lots.shares.tolist() == [6.0, 3.0, 3.0]


def test_a_value_grant_turned_into_shares_and_the_tranches_sum_to_it() -> None:
    time, s, _ = _market()
    plan = RsuPlan(start=_t("2020-01-15"), grant=10_000.0, grant_in="value", grants=1)
    r = rsu_lots(time, s, plan)
    a = r.lots.reference[0]
    assert r.lots.shares.sum() == pytest.approx(10_000.0 / a, rel=1e-12)


def test_grants_a_year_apart_the_unvested_and_the_skipped() -> None:
    time, s, _ = _market(last="2022-03-31")
    # The first grant has 14 earlier days: no grant value, left out. Then 2020, 2021 and 2022;
    # the 2023 grant comes after the last bar and is not made.
    plan = RsuPlan(start=_t("2019-10-15"), grant=16.0, grant_in="shares", grants=6)
    r = rsu_lots(time, s, plan)
    assert r.skipped == 1
    # The 2020 grant vested its cliff (Oct 2021) and one quarter (Jan 2022): 5 of 16; the 2021
    # grant's cliff (Oct 2022) is after the last bar. Every granted share is a lot or unvested.
    assert set(r.lots.start.tolist()) == {_t("2020-10-15")}
    assert r.lots.shares.sum() == pytest.approx(5.0)
    assert r.lots.shares.sum() + r.unvested == pytest.approx(16.0 * 2)


def test_the_rsu_split_before_and_after_the_24_months() -> None:
    time, s, rate = _market()
    plan = RsuPlan(start=_t("2020-01-15"), grant=160.0, grant_in="shares", grants=1)
    lots = rsu_lots(time, s, plan).lots
    first = lots.take(np.arange(len(lots)) == 0)
    a = float(first.reference[0])
    # Sold at the vest (before the 24 months): all of it is work income.
    early = split(time, s, rate, first, first.bar)
    assert early.work[0] == pytest.approx(s[first.bar[0]] * 40.0 * 3.5)
    assert early.capital[0] == 0.0
    # Sold after the 24 months: the grant value is work income, the rest capital.
    j = int(np.searchsorted(time, _t("2022-06-01")))
    late = split(time, s, rate, first, np.array([j]))
    assert late.work[0] == pytest.approx(a * 40.0 * 3.5)
    assert late.capital[0] == pytest.approx((s[j] - a) * 40.0 * 3.5)
    # The capital rule sells it on the grant's 24 months' end, not 24 months after the vest.
    assert time[sale_bars(time, first, "capital", 3)[0]] == _t("2022-01-15")


def test_two_stocks_taxed_together_push_the_bracket() -> None:
    time, s, rate = _market()
    other = time[::2]  # a second stock with its own bars and prices
    s2, rate2 = np.linspace(20.0, 90.0, len(other)), np.full(len(other), 3.6)
    espp = espp_lots(time, s, rate, EsppPlan(start=_t("2020-01-01")), SALARY, dollars=True)
    rsu = rsu_lots(other, s2, RsuPlan(start=_t("2020-01-15"), grant=500.0, grant_in="shares"))
    a = split(time, s, rate, espp.lots, np.full(len(espp.lots), len(time) - 1))
    b = split(other, s2, rate2, rsu.lots, np.full(len(rsu.lots), len(other) - 1))
    both = tax_lots(join(a, b), SALARY)
    (row,) = both.years  # every lot sold in 2026
    assert row.total == pytest.approx(_tax(360_000.0, 2026, row.work, row.capital))
    assert both.tax.sum() == pytest.approx(row.total)
    apart = tax_lots(a, SALARY).tax.sum() + tax_lots(b, SALARY).tax.sum()
    assert both.tax.sum() > apart
    # Joined in the other order, each lot's tax is the same.
    flipped = tax_lots(join(b, a), SALARY)
    n = len(rsu.lots)
    assert flipped.tax[n:].tolist() == pytest.approx(both.tax[: len(espp.lots)].tolist())


def test_unsold_lots_of_two_stocks_are_a_layer_on_the_latest_year() -> None:
    time, s, rate = _market()
    shorter = time[time <= _t("2025-12-31")]
    rsu = rsu_lots(shorter, s[: len(shorter)], RsuPlan(start=_t("2020-01-15"), grant=50.0,
                                                        grant_in="shares", grants=1))  # fmt: skip
    espp = espp_lots(time, s, rate, EsppPlan(start=_t("2020-01-01")), SALARY, dollars=True)
    a = split(time, s, rate, espp.lots, np.full(len(espp.lots), -1))
    b = split(
        shorter, s[: len(shorter)], rate[: len(shorter)], rsu.lots, np.full(len(rsu.lots), -1)
    )
    out = tax_lots(join(a, b), SALARY)
    w = float(out.work.sum())
    k = float(np.maximum(out.capital, 0.0).sum())
    assert out.unsold_tax.total == pytest.approx(_tax(360_000.0, 2026, w, k))


def test_the_curve_of_two_holdings_ends_with_both_valued() -> None:
    time, s, rate = _market(last="2023-06-30")
    plan = RsuPlan(start=_t("2020-01-15"), grant=100.0, grant_in="shares", grants=2)
    r = rsu_lots(time, s, plan)
    keep = sale_bars(time, r.lots, "keep", 3)
    e = espp_lots(time, s, rate, EsppPlan(start=_t("2020-01-01")), SALARY, dollars=True)
    ekeep = sale_bars(time, e.lots, "keep", 3)
    holdings = [
        Holding(time, s, rate, e.lots, ekeep, s, rate),
        Holding(time, s, rate, r.lots, keep, s, rate),
    ]
    c = curve(holdings, SALARY, e.paid_time, e.paid)
    both = tax_lots(join(split(time, s, rate, e.lots, ekeep), split(time, s, rate, r.lots, keep)),
                    SALARY)  # fmt: skip
    cash = float(e.paid.sum() - e.lots.spent.sum())
    assert c.plan[-1] == pytest.approx(cash + both.net.sum())
    assert c.time[-1] == time[-1]
