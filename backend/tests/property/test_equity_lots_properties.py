"""Properties of the lot engine (ES3): no lookahead (the bars cut at any bar leave every lot bought
before it, every lot sold before it and every year closed before its year unchanged), the
shekels kept (contributed = spent + refunded), the \\$25,000 limit, the lots' tax summing to the
years', and agreement with the scalar model on random bars."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.planner.equity_lots import (
    LIMIT_USD,
    SALES,
    EsppPlan,
    Salary,
    Sale,
    espp_lots,
    sale_bars,
    settle,
    years,
)
from tests.golden.equity_lots_model import golden_espp, golden_settle
from tests.golden.harness import compare

DAY = 86_400
START = int(np.datetime64("2018-01-01", "s").astype(np.int64))


@st.composite
def market(draw: st.DrawFn) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Weekday bars over 2 to 6 years, a random walk of the price and of the rate."""
    n = draw(st.integers(400, 1500))
    seed = draw(st.integers(0, 2**31 - 1))
    rng = np.random.default_rng(seed)
    days = np.arange(int(n * 7 / 5) + 1)
    days = days[(days + 1) % 7 < 5][:n]  # 2018-01-01 is a Monday
    time = START + days.astype(np.int64) * DAY
    s = 50.0 * np.exp(np.cumsum(rng.normal(0.0, draw(st.floats(0.005, 0.04)), n)))
    rate = 3.6 * np.exp(np.cumsum(rng.normal(0.0, 0.003, n)))
    return time, s, rate


PLANS = st.builds(
    EsppPlan,
    start=st.integers(START, START + 300 * DAY),
    contribution=st.floats(0.01, 0.15),
    discount=st.floats(0.0, 0.5),
    lookback_months=st.integers(1, 24),
    limit=st.booleans(),
    leftover=st.sampled_from(["carry", "fraction", "refund"]),
    track=st.sampled_from(["102", "3i"]),
    period_start=st.sampled_from(["purchase", "offering"]),
)
SALARIES = st.builds(
    Salary,
    monthly=st.floats(5_000.0, 150_000.0),
    growth=st.floats(-0.05, 0.1),
    year=st.just(2020),
    points=st.floats(0.0, 5.0),
)


@settings(max_examples=40, deadline=None)
@given(
    m=market(), plan=PLANS, salary=SALARIES, sale=st.sampled_from(SALES), cut=st.floats(0.2, 0.95)
)
def test_no_lookahead(
    m: tuple[np.ndarray, np.ndarray, np.ndarray], plan: EsppPlan, salary: Salary, sale: Sale,
    cut: float,
) -> None:  # fmt: skip
    time, s, rate = m
    t = int(len(time) * cut)
    full = espp_lots(time, s, rate, plan, salary, dollars=True)
    part = espp_lots(time[: t + 1], s[: t + 1], rate[: t + 1], plan, salary, dollars=True)
    # A purchase dated after bar t (a weekend) takes bar t's price but is made after it: the cut
    # run buys every lot of a bar before t, and each one it buys is the full run's.
    n = len(part.lots)
    assert n >= int((full.lots.bar < t).sum())
    for name in ("bar", "shares", "paid", "reference", "capital_from", "spent"):
        compare(getattr(part.lots, name).astype(float), getattr(full.lots, name)[:n].astype(float))
    before = np.arange(len(full.lots)) < n
    sold_full = sale_bars(time, full.lots, sale, 2)
    sold_part = sale_bars(time[: t + 1], part.lots, sale, 2)
    a = settle(time, s, rate, full.lots, sold_full, salary)
    b = settle(time[: t + 1], s[: t + 1], rate[: t + 1], part.lots, sold_part, salary)
    cut_year = int(years(time[t : t + 1])[0])
    closed_a = [y for y in a.years if y.year < cut_year]
    closed_b = [y for y in b.years if y.year < cut_year]
    assert [y.year for y in closed_a] == [y.year for y in closed_b]
    for name in ("work", "capital", "losses", "income", "surtax", "insurance", "capital_tax"):
        compare(
            np.array([getattr(y, name) for y in closed_b]), [getattr(y, name) for y in closed_a]
        )
    early = before & (sold_full >= 0) & (sold_full <= t) & (years(time[a.bar]) < cut_year)
    idx = np.flatnonzero(early)
    compare(b.tax[idx], a.tax[idx])


@settings(max_examples=40, deadline=None)
@given(m=market(), plan=PLANS, salary=SALARIES, sale=st.sampled_from(SALES))
def test_money_limit_and_years(
    m: tuple[np.ndarray, np.ndarray, np.ndarray], plan: EsppPlan, salary: Salary, sale: Sale
) -> None:
    time, s, rate = m
    r = espp_lots(time, s, rate, plan, salary, dollars=True)
    spent = r.lots.spent.sum()
    refunded = sum(o.refunded for o in r.offerings)
    assert np.isclose(r.paid.sum(), spent + refunded, rtol=1e-9, atol=1e-6)
    if plan.limit:
        starts = np.array([s[o.start_bar] for o in r.offerings])
        buys = years(time[r.lots.bar]) if len(r.lots) else np.zeros(0, dtype=np.int64)
        for y in set(buys.tolist()):
            assert (r.lots.shares[buys == y] * starts[buys == y]).sum() <= LIMIT_USD * (1 + 1e-9)
    out = settle(time, s, rate, r.lots, sale_bars(time, r.lots, sale, 2), salary)
    assert np.isclose(
        out.tax.sum(),
        sum(y.total for y in out.years) + out.unsold_tax.total
        + 0.25 * out.capital[out.capital < 0].sum(),
        rtol=1e-9, atol=1e-6,
    )  # fmt: skip
    # A lot with no loss never gets a refund, and never pays more than it brings.
    gain = out.capital >= 0
    assert (out.tax[gain] >= -1e-9).all()
    assert (out.net[gain] >= -1e-6).all()


@settings(max_examples=25, deadline=None)
@given(m=market(), plan=PLANS, salary=SALARIES, sale=st.sampled_from(SALES))
def test_agrees_with_the_scalar_model(
    m: tuple[np.ndarray, np.ndarray, np.ndarray], plan: EsppPlan, salary: Salary, sale: Sale
) -> None:
    time, s, rate = m
    r = espp_lots(time, s, rate, plan, salary, dollars=True)
    lots, _, _ = golden_espp(
        time.tolist(), s.tolist(), rate.tolist(), start=plan.start,
        contribution=plan.contribution, discount=plan.discount, lookback=plan.lookback_months,
        limit=plan.limit, leftover=plan.leftover, track=plan.track,
        period_start=plan.period_start, monthly=salary.monthly, growth=salary.growth,
        year0=salary.year, dollars=True,
    )  # fmt: skip
    compare(r.lots.shares, [lot.shares for lot in lots])
    bars = sale_bars(time, r.lots, sale, 2)
    out = settle(time, s, rate, r.lots, bars, salary)
    want = golden_settle(
        time.tolist(), s.tolist(), rate.tolist(), lots, bars.tolist(), monthly=salary.monthly,
        growth=salary.growth, year0=salary.year, points=salary.points, insurance=True,
    )  # fmt: skip
    compare(out.net, [row["net"] for row in want])
