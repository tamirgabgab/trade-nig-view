"""ES5's worlds (``app.planner.equity_worlds``): hand vectors of the pieces (the alignment, the
anniversaries, the index leg, the savings), every start's bounds, the panel's and the model's
means, the drawn months' determinism by ``(seed, i)``, a drawn world's history and CPI, and the
refusals."""

from __future__ import annotations

import numpy as np
import pytest

from app.indicators.espp_price import add_months
from app.models.bars import SECONDS_PER_DAY
from app.planner.equity_lots import EsppPlan, Lots, RsuPlan, Salary, espp_lots, sale_bars, settle
from app.planner.equity_worlds import (
    BLOCKS,
    CPI,
    DIVERSIFY,
    HOLD,
    INDEX,
    LEAD_DAYS,
    Bars,
    History,
    Model,
    PlanTerms,
    Realization,
    Terms,
    _Held,  # pyright: ignore[reportPrivateUsage]
    _in_index,  # pyright: ignore[reportPrivateUsage]
    aligned,
    evaluate,
    every_start,
    growths,
    model,
    panel,
    points,
    proceeds,
    shifts,
    simulated,
    splice_day,
    stock_key,
    with_cpi,
    world,
)
from app.planner.inflation import CpiPath, month_starts
from app.planner.market import PlanError
from app.planner.paths import MAX_MONTHS, block_index

DAY = SECONDS_PER_DAY
FIRST = int(np.datetime64("2012-01-02", "D").astype(np.int64))  # a Monday


def _days(first: int, n: int) -> np.ndarray:
    days = np.arange(first, first + int(n * 7 / 5) + 7, dtype=np.int64)
    return days[np.is_busday(days.astype("datetime64[D]"))][:n]


def _cpi(first: int, last: int) -> CpiPath:
    months = month_starts(first, last + 40)
    return CpiPath(months, 100.0 * 1.002 ** np.arange(len(months), dtype=np.float64))


def history(n: int = 2600, seed: int = 0, flat_index: bool = False) -> History:
    """About 10 years of weekdays: a random walk of the stock (dollars), the index and the rate
    (the index flat in shekels with ``flat_index``)."""
    rng = np.random.default_rng(seed)
    days = _days(FIRST, n)
    time = days * DAY
    stock = 40.0 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, n)))
    index = np.full(n, 300.0) if flat_index else 300.0 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    rate = 3.6 * np.exp(np.cumsum(rng.normal(0.0, 0.003, n)))
    return History(
        {"X": Bars(time, stock, rate, True)},
        Bars(time, index, np.ones(n), False) if flat_index else Bars(time, index, rate, True),
        (days, rate),
        _cpi(int(days[0]), int(days[-1])),
    )  # fmt: skip


def terms(years: int = 3, savings: float = 0.0, espp: str = "capital", rsu: str = "quick") -> Terms:
    start = (FIRST + 400) * DAY
    return Terms(
        (
            PlanTerms("X", EsppPlan(start, 0.15, 0.15, 6), espp, 2),  # type: ignore[arg-type]
            PlanTerms("X", RsuPlan(start + 31 * DAY, 20_000.0), rsu, 1),  # type: ignore[arg-type]
        ),
        Salary(40_000.0, 0.03, 2013, 2.25), years, savings,
    )  # fmt: skip


def real(h: History, anchor: int = 0, shift: int = 0) -> Realization:
    return Realization(h.stocks, h.index, h.cpi, shift, anchor)


# --- the pieces -------------------------------------------------------------------------------


def test_aligned_takes_the_last_bar_on_or_before_each_day_and_0_before_the_first() -> None:
    other = Bars(np.array([2, 4, 7]) * DAY, np.array([10.0, 20.0, 30.0]), np.array([1.0, 2.0, 3.0]))
    close, rate = aligned(np.array([1, 2, 3, 4, 6, 9]) * DAY + 3600, other)
    np.testing.assert_array_equal(close, [0, 10, 10, 20, 20, 30])
    np.testing.assert_array_equal(rate, [0, 1, 1, 2, 2, 3])


def test_points_are_the_anniversaries() -> None:
    start = int(np.datetime64("2020-02-29", "s").astype(np.int64))
    got = points(start, 3).astype("datetime64[s]").astype("datetime64[D]").astype(str)
    assert got.tolist() == ["2021-02-28", "2022-02-28", "2023-02-28"]


def test_the_index_leg_by_hand() -> None:
    """1,000 put in at 100 (rate 2) on bar 0, read on bar 2 at 120 (rate 2.5): 5 units worth
    1,500; the gain in dollars at bar 2's rate, 5 * 20 * 2.5 = 250, pays 25%: 1,437.5. Bar 1
    had no price: the money stays cash."""
    none = np.zeros(0, np.int64)
    h = _Held(
        Bars(np.arange(3) * DAY, np.ones(3), np.ones(3)), Lots.__new__(Lots), none,
        np.array([100.0, 0.0, 120.0]), np.array([2.0, 2.0, 2.5]), none, np.zeros(0),
        None,
    )  # fmt: skip
    gross, net = _in_index(h, np.array([0, 1]), np.array([1000.0, 500.0]), 2)
    np.testing.assert_allclose(gross, [1500.0, 500.0], rtol=1e-12)
    np.testing.assert_allclose(net, [1437.5, 500.0], rtol=1e-12)


def test_keeping_every_lot_makes_diversify_hold() -> None:
    h = history()
    t = terms(espp="keep", rsu="keep")
    out = evaluate(real(h), t)
    np.testing.assert_array_equal(out.wealth[HOLD], out.wealth[DIVERSIFY])
    np.testing.assert_array_equal(out.concentration[HOLD], out.concentration[DIVERSIFY])
    assert out.wealth.shape == out.concentration.shape == (2, 3)


def test_savings_on_a_flat_index_add_themselves_and_dilute_the_stock() -> None:
    h = history(flat_index=True)
    a = evaluate(real(h), terms())
    b = evaluate(real(h), terms(savings=250_000.0))
    np.testing.assert_allclose(b.wealth - a.wealth, 250_000.0, rtol=1e-12)
    assert (b.concentration <= a.concentration).all()
    assert ((a.concentration[HOLD] > 0) & (a.concentration[HOLD] < 1)).all()


def test_savings_follow_the_index_from_their_anchor() -> None:
    h = history()
    t0, t1 = terms(), terms(savings=100_000.0)
    anchor = int(h.index.time[1000])
    a, b = evaluate(real(h, anchor), t0), evaluate(real(h, anchor), t1)
    level = h.index.close * h.index.rate
    at = points(t0.start, 3)
    j = np.searchsorted(h.index.time, at, side="right") - 1
    np.testing.assert_allclose(b.wealth - a.wealth, [100_000.0 * level[j] / level[1000]] * 2)


def test_the_deflator_is_the_cpi_over_the_anchor_s() -> None:
    # Real values in the anchor's shekels: today's.
    h = history()
    t = terms()
    anchor = int(h.index.time[1000])
    out = evaluate(real(h, anchor), t)
    days = points(t.start, 3) // DAY
    np.testing.assert_allclose(out.deflator, h.cpi.at(days) / h.cpi.at(anchor // DAY))


# --- every start ------------------------------------------------------------------------------


def test_every_start_fits_the_shared_history() -> None:
    h = history()
    t = terms(years=4)
    moved = shifts(h, t)
    assert moved == list(range(moved[0], moved[-1] + 1))
    assert [r.shift for r in every_start(h, t)] == moved
    first, last = int(h.index.days[0]), int(h.index.days[-1])
    s = np.array([t.start])
    # The first start is the first month start LEAD_DAYS into the history; the last, the last
    # whose years and the offering running at their end (6 months) end by its last day (a
    # purchase at midnight needs that day's bar).
    assert int(add_months(s, moved[0])[0]) >= (first + LEAD_DAYS) * DAY
    assert int(add_months(s, moved[0] - 1)[0]) < (first + LEAD_DAYS) * DAY
    assert int(add_months(s, moved[-1] + 12 * t.years + 6)[0]) <= last * DAY
    assert int(add_months(s, moved[-1] + 1 + 12 * t.years + 6)[0]) > last * DAY


def test_every_start_s_anchor_sits_in_the_plan() -> None:
    h = history()
    t = terms(years=2)
    for r in every_start(h, t):
        s = int(add_months(np.array([t.start]), r.shift)[0])
        assert s <= r.anchor <= int(points(s, t.years)[-1])


def test_no_start_when_the_years_do_not_fit() -> None:
    assert shifts(history(), terms(years=12)) == []


# --- simulated worlds -------------------------------------------------------------------------


def test_the_panel_gives_the_stock_the_index_s_expected_growth() -> None:
    p = panel(history())
    logs = np.log(p.ratios)

    def expected(i: int) -> float:
        return float(logs[i].mean() + logs[i].var(ddof=1) / 2)

    assert expected(p.keys.index(stock_key("X"))) == pytest.approx(expected(p.keys.index(INDEX)))
    assert p.ratios.shape == (len(p.keys), len(p.months) - 1)


def test_a_typed_mean_and_volatility_are_the_model_s_yearly_ones() -> None:
    p = panel(history())
    m = model(p, 6.0, 35.0)
    i = m.keys.index(stock_key("X"))
    assert m.yearly_mean[i] == pytest.approx(0.06, rel=1e-12)
    assert m.yearly_sd[i] == pytest.approx(0.35, rel=1e-12)
    assert np.allclose(np.diag(m.correlation), 1.0)
    # Unchanged: the other series' estimates.
    plain = model(p)
    j = m.keys.index(CPI)
    assert m.yearly_mean[j] == plain.yearly_mean[j]


def test_a_typed_volatility_alone_keeps_the_stock_s_expected_growth() -> None:
    p = panel(history())
    i = p.keys.index(stock_key("X"))
    plain, wider = model(p), model(p, None, 60.0)
    assert wider.yearly_sd[i] == pytest.approx(0.60, rel=1e-12)
    assert wider.yearly_mean[i] == pytest.approx(plain.yearly_mean[i], rel=1e-12)


def test_the_model_s_root_rebuilds_the_covariance() -> None:
    p = panel(history())
    m = model(p)
    np.testing.assert_allclose(m.root @ m.root.T, np.cov(np.log(p.ratios)), atol=1e-14)


def test_world_i_is_drawn_from_seed_and_i_alone() -> None:
    p = panel(history())
    for m in (None, model(p)):
        a = growths(p, m, 5, 3, 12, 40)
        np.testing.assert_array_equal(a, growths(p, m, 5, 3, 12, 40))
        # A longer horizon leaves the first months as they were.
        np.testing.assert_array_equal(a, growths(p, m, 5, 3, 12, 90)[:, :40])
        assert not np.array_equal(a, growths(p, m, 5, 4, 12, 40))
        assert not np.array_equal(a, growths(p, m, 6, 3, 12, 40))
    came = block_index(np.random.default_rng([5, 3, BLOCKS]), p.ratios.shape[1], 12)
    np.testing.assert_array_equal(growths(p, None, 5, 3, 12, 40), p.ratios[:, came[:40]])
    assert len(came) >= MAX_MONTHS


def test_a_model_with_no_spread_draws_one_world() -> None:
    p = panel(history())
    k = len(p.keys)
    flat = Model(p.keys, np.full(k, 0.004), np.zeros((k, k)), np.zeros(k), np.zeros(k), np.eye(k))
    np.testing.assert_array_equal(growths(p, flat, 1, 0, 12, 30), growths(p, flat, 1, 9, 12, 30))
    np.testing.assert_allclose(growths(p, flat, 1, 0, 12, 30), np.exp(0.004))


def test_a_world_keeps_the_history_and_moves_its_cpi_after_the_splice() -> None:
    h = history(n=1500)
    t = terms(years=6)
    p = panel(h)
    splice = splice_day(h)
    r = next(simulated(h, t, p, None, seed=1, block=12, runs=1))
    n = len(h.index.time)
    np.testing.assert_array_equal(r.index.close[:n], h.index.close)
    np.testing.assert_array_equal(r.stocks["X"].time[:n], h.stocks["X"].time)
    assert r.anchor == (splice + 1) * DAY - 1
    assert (np.diff(r.index.time) > 0).all()
    # The world goes on past the last anniversary for as long as an offering lasts.
    end = add_months(points(t.start, t.years)[-1:], t.tail)[0] // DAY
    assert r.index.time[-1] // DAY >= end
    known = h.cpi.days[h.cpi.days <= splice]
    np.testing.assert_allclose(r.cpi.at(known), h.cpi.at(known), rtol=1e-12)
    # The dollar's drawn rate is every dollar series' rate.
    np.testing.assert_array_equal(r.index.rate[n:], r.stocks["X"].rate[n:])


def test_years_that_end_by_the_splice_are_refused() -> None:
    h = history()
    t = terms(years=2)
    with pytest.raises(PlanError, match="before the last bar"):
        list(simulated(h, t, panel(h), None, seed=1, block=12, runs=2))


def test_each_world_s_cpi_moves_the_tax_tables() -> None:
    h = history()
    r = real(h)
    salary = with_cpi(terms(), r).salary
    day = int(np.datetime64("2019-01-01", "D").astype(np.int64))
    assert salary.index(2019) == pytest.approx(float(r.cpi.at(day)), rel=1e-12)


def test_world_draws_a_month_by_its_growth() -> None:
    h = history(n=1500)
    splice = splice_day(h)
    keys = panel(h).keys
    g = np.full((len(keys), 30), 1.01)
    r = world(h, keys, g, splice, splice + 300)
    n = len(h.index.time)
    days = r.index.time[n:] // DAY
    # 1% a month: up every drawn day.
    assert r.index.close[n:][0] > h.index.close[-1]
    assert np.all(np.diff(r.index.close[n:]) > 0)
    assert (days > splice).all()


# --- into the Market plan ---------------------------------------------------------------------


def test_the_proceeds_are_the_lots_net_and_the_refunds_before_the_end() -> None:
    h = history()
    plan = EsppPlan((FIRST + 400) * DAY, 0.15, 0.15, 6, leftover="refund")
    t = Terms(
        (PlanTerms("X", plan, "quick", 2),),
        Salary(40_000.0, 0.03, 2013, 2.25), 3,
    )  # fmt: skip
    end = int(h.index.time[1500])
    got = proceeds(h.stocks, t, end)
    assert (got.time < end).all()
    assert (np.diff(got.time) >= 0).all()
    assert set(got.kind) == {"sold", "refund"}
    # Every lot sold on its purchase day, taxed together: the lot engine's own net.
    b = h.stocks["X"].upto(end - 1)
    e = espp_lots(b.time, b.close, b.rate, plan, t.salary, dollars=True)
    sale = sale_bars(b.time, e.lots, "quick", 2)
    net = settle(
        b.time, b.close, b.rate, e.lots, np.where(sale >= 0, sale, len(b.time) - 1), t.salary
    ).net
    lots = np.array([k != "refund" for k in got.kind])
    np.testing.assert_allclose(np.sort(got.amount[lots]), np.sort(net), rtol=1e-12)
    # Linked to the CPI (ES7): the same lots, the engine's own net by the index on the bars.
    index = h.cpi.at(b.days)
    linked = settle(
        b.time, b.close, b.rate, e.lots, np.where(sale >= 0, sale, len(b.time) - 1), t.salary,
        cpi=index,
    ).net  # fmt: skip
    by_cpi = proceeds(h.stocks, t, end, h.cpi)
    np.testing.assert_allclose(np.sort(by_cpi.amount[lots]), np.sort(linked), rtol=1e-12)
    # The refunds, and the offering still running at the end refunded on the last bar: what
    # the full history paid into it before the end.
    full = espp_lots(h.stocks["X"].time, h.stocks["X"].close, h.stocks["X"].rate, plan, t.salary,
                     dollars=True)  # fmt: skip
    running = float(full.paid[full.paid_time < end].sum() - e.paid.sum())
    assert running > 0
    refunded = sum(o.refunded for o in e.offerings) + running
    np.testing.assert_allclose(got.amount[~lots].sum(), refunded, rtol=1e-12)
    assert got.time[-1] == b.time[-1]
    assert got.kind[-1] == "refund"


def test_a_purchase_on_the_bar_before_a_weekend_purchase_day_is_a_lot_before_the_end() -> None:
    # The purchase day is a Saturday: the offering buys on Friday's bar, and a Market plan that
    # ends on Monday gets that lot, not its contributions back.
    h = history()
    start = next(
        d * DAY
        for d in range(FIRST + 400, FIRST + 460)
        if np.datetime64(int(add_months(np.array([d * DAY]), 6)[0]) // DAY, "D").item().weekday()
        == 5
    )
    plan = EsppPlan(start, 0.15, 0.15, 6, leftover="refund")
    t = Terms((PlanTerms("X", plan, "keep", 2),), Salary(40_000.0, 0.03, 2013, 2.25))
    end = int(add_months(np.array([start]), 6)[0]) + 2 * DAY
    got = proceeds(h.stocks, t, end)
    assert got.kind.count("end") == 1
    friday = int(add_months(np.array([start]), 6)[0]) - DAY
    assert int(got.time[list(got.kind).index("end")]) == friday
    # Only the purchase's leftover comes back (under a share), not the six months paid in.
    back = sum(a for a, k in zip(got.amount, got.kind, strict=True) if k == "refund")
    assert back < 0.15 * 40_000.0
