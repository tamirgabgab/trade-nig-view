"""Properties of the lot engine (ES3, ES4): no lookahead (the bars cut at any bar leave every lot
bought or vested before it, every lot sold before it and every year closed before its year
unchanged), the shekels kept (contributed = spent + refunded), the \\$25,000 limit, every granted
RSU share vested or unvested, the curve's points before a cut unchanged by it (the index leg's
at-vest net included), the lots' tax summing to the years' (both plans' lots together, in
either order), and agreement with the scalar model on random bars."""

from __future__ import annotations

import numpy as np
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from app.indicators.espp_price import add_months
from app.planner.equity_lots import (
    LIMIT_USD,
    SALES,
    EsppPlan,
    Holding,
    RsuPlan,
    Salary,
    Sale,
    curve,
    espp_lots,
    join,
    rsu_lots,
    sale_bars,
    settle,
    split,
    tax_lots,
    years,
)
from tests.golden.equity_lots_model import golden_espp, golden_rsu, golden_settle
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


@settings(max_examples=25, deadline=None)
@given(m=market(), plan=PLANS, sale=st.sampled_from(SALES), rise=st.floats(-0.02, 0.1))
def test_linked_to_the_cpi(
    m: tuple[np.ndarray, np.ndarray, np.ndarray], plan: EsppPlan, sale: Sale, rise: float
) -> None:
    time, s, rate = m
    lots = espp_lots(time, s, rate, plan, Salary(20_000.0, 0.0, 2020, 2.25), dollars=True).lots
    bars = sale_bars(time, lots, sale, 2)
    # Prices moving as the dollar did: linked to either is the same, where the dollar rose and
    # both results are gains (a loss is the nominal one, and a fallen index makes no gain larger).
    a, b = split(time, s, rate, lots, bars), split(time, s, rate, lots, bars, rate / rate[0])
    gains = (a.work + a.capital >= 0) & (a.proceeds >= lots.spent) & (rate[a.bar] >= rate[lots.bar])
    np.testing.assert_allclose(b.work[gains], a.work[gains], rtol=1e-9, atol=1e-6)
    np.testing.assert_allclose(b.capital[gains], a.capital[gains], rtol=1e-9, atol=1e-6)
    # A real result lies between nothing and the nominal gain, and never past the nominal loss.
    cpi = (1.0 + rise) ** np.linspace(0.0, 5.0, len(time))
    c = split(time, s, rate, lots, bars, cpi)
    own = ~lots.track_3i
    nominal = (c.proceeds - lots.spent)[own]
    real = (c.work + c.capital)[own]
    slack = 1e-9 * (1.0 + c.proceeds[own])
    assert (c.work >= 0).all()
    if rise >= 0:
        assert (real <= np.maximum(nominal, 0.0) + slack).all()
        assert (real >= np.minimum(nominal, 0.0) - slack).all()
    # A lot without a trustee is not moved.
    np.testing.assert_array_equal(c.capital[~own], a.capital[~own])


RSUS = st.builds(
    RsuPlan,
    start=st.integers(START, START + 400 * DAY),
    grant=st.floats(1.0, 5_000.0),
    grant_in=st.sampled_from(["value", "shares"]),
    grants=st.integers(1, 6),
    vest_years=st.integers(1, 5),
    cliff_months=st.integers(0, 24),
    vest_every=st.sampled_from([1, 3, 12]),
)


@settings(max_examples=40, deadline=None)
@given(m=market(), plan=RSUS, cut=st.floats(0.2, 0.95))
def test_rsu_no_lookahead_and_every_share_counted(
    m: tuple[np.ndarray, np.ndarray, np.ndarray], plan: RsuPlan, cut: float
) -> None:
    time, s, _ = m
    t = int(len(time) * cut)
    full = rsu_lots(time, s, plan)
    part = rsu_lots(time[: t + 1], s[: t + 1], plan)
    # Every lot the cut run vests is the full run's lot of the same vest, value and shares.
    early = full.lots.take(full.lots.bar <= t)
    order = np.lexsort((part.lots.bar, part.lots.start))
    want = np.lexsort((early.bar, early.start))
    for name in ("bar", "start", "shares", "reference", "capital_from"):
        compare(
            getattr(part.lots, name)[order].astype(float), getattr(early, name)[want].astype(float)
        )
    # Every share of every grant made (on or before the last bar, with a value) vests or waits.
    if plan.grant_in == "shares":
        first = np.array([plan.start], dtype=np.int64)
        made = sum(int(add_months(first, 12 * g)[0]) <= time[-1] for g in range(plan.grants))
        total = full.lots.shares.sum() + full.unvested
        assert np.isclose(total, plan.grant * (made - full.skipped), rtol=1e-9)


@settings(max_examples=25, deadline=None)
@given(m=market(), plan=RSUS)
def test_rsu_agrees_with_the_scalar_model(
    m: tuple[np.ndarray, np.ndarray, np.ndarray], plan: RsuPlan
) -> None:
    time, s, _ = m
    r = rsu_lots(time, s, plan)
    lots, unvested, skipped = golden_rsu(
        time.tolist(), s.tolist(), start=plan.start, grant=plan.grant, grant_in=plan.grant_in,
        grants=plan.grants, vest_years=plan.vest_years, cliff_months=plan.cliff_months,
        vest_every=plan.vest_every,
    )  # fmt: skip
    lots = sorted(lots, key=lambda lot: (lot.bar, lot.capital_from))  # the engine's vest order
    assert r.lots.bar.tolist() == [lot.bar for lot in lots]
    assert r.skipped == skipped
    compare(r.lots.shares, [lot.shares for lot in lots])
    compare(np.array([r.unvested]), [unvested])


@settings(max_examples=30, deadline=None)
@given(
    m=market(), espp=PLANS, rsu=RSUS, salary=SALARIES, sale=st.sampled_from(SALES),
    step=st.integers(1, 4),
)  # fmt: skip
def test_both_plans_taxed_together_add_up_in_either_order(
    m: tuple[np.ndarray, np.ndarray, np.ndarray], espp: EsppPlan, rsu: RsuPlan, salary: Salary,
    sale: Sale, step: int,
) -> None:  # fmt: skip
    time, s, rate = m
    other = slice(None, None, step)  # the RSU's stock trades on fewer days
    e = espp_lots(time, s, rate, espp, salary, dollars=True).lots
    r = rsu_lots(time[other], s[other] * 0.7, rsu).lots
    a = split(time, s, rate, e, sale_bars(time, e, sale, 2))
    b = split(time[other], s[other] * 0.7, rate[other], r, sale_bars(time[other], r, sale, 3))
    both = tax_lots(join(a, b), salary)
    assert np.isclose(
        both.tax.sum(),
        sum(y.total for y in both.years) + both.unsold_tax.total
        + 0.25 * both.capital[both.capital < 0].sum(),
        rtol=1e-9, atol=1e-6,
    )  # fmt: skip
    flipped = tax_lots(join(b, a), salary)
    n = len(e)
    compare(np.concatenate([flipped.tax[len(r) :], flipped.tax[: len(r)]]), both.tax.tolist())
    # An RSU lot pays nothing, so it never loses and never pays more than it brings.
    assert (both.capital[n:] >= -1e-9).all()
    assert (both.net[n:] >= -1e-6).all()


@settings(max_examples=25, deadline=None)
@given(m=market(), plan=RSUS, salary=SALARIES, cut=st.floats(0.3, 0.95))
def test_the_rsu_curve_has_no_lookahead(
    m: tuple[np.ndarray, np.ndarray, np.ndarray], plan: RsuPlan, salary: Salary, cut: float
) -> None:
    """Each point's index leg puts in the lots' at-vest net from the bars up to it: a later vest
    in the same year (a higher bracket) does not change it."""
    time, s, rate = m
    index = np.sqrt(s)  # an index that moves differently

    def run(n: int) -> tuple[np.ndarray, ...]:
        lots = rsu_lots(time[:n], s[:n], plan).lots
        keep = sale_bars(time[:n], lots, "keep", 1)
        h = Holding(time[:n], s[:n], rate[:n], lots, keep, index[:n], rate[:n], vest_net=True)
        c = curve([h], salary, np.zeros(0, dtype=np.int64), np.zeros(0))
        return c.time, c.plan, c.index

    full = run(len(time))
    part = run(int(len(time) * cut) + 1)
    # The curve starts on the first vest (the cut run needs one); the cut run's last point ends
    # a part of its month.
    k = len(part[0]) - 1
    assume(k > 0 and part[0][0] == full[0][0])
    for a, b in zip(part, full, strict=True):
        compare(a[:k].astype(float), b[:k].astype(float))
