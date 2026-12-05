"""Properties of ES5's worlds (``app.planner.equity_worlds``): no lookahead (the bars after an
anniversary, changed or cut, leave it and the earlier ones unchanged), the concentration in
[0, 1], the savings linear, and agreement with the scalar model on random bars."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.planner.equity_lots import SALES, EsppPlan, RsuPlan, Salary, Sale
from app.planner.equity_worlds import (
    DIVERSIFY,
    HOLD,
    Bars,
    PlanTerms,
    Realization,
    Terms,
    evaluate,
    points,
)
from app.planner.inflation import CpiPath
from tests.golden.equity_lots_model import _after  # pyright: ignore[reportPrivateUsage]
from tests.golden.equity_worlds_model import golden_evaluate
from tests.golden.harness import compare

DAY = 86_400
START = int(np.datetime64("2018-01-01", "s").astype(np.int64))  # a Monday
CPI = CpiPath(np.array([0, 100_000]), np.array([100.0, 100.0]))
SALARY = Salary(40_000.0, 0.03, 2018, 2.25)

Market = tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]


@st.composite
def market(draw: st.DrawFn) -> Market:
    """About 6 years of weekday bars: random walks of the stock, the index and the rate; the
    index has no price on its first bars."""
    n = 1600
    rng = np.random.default_rng(draw(st.integers(0, 2**31 - 1)))
    days = np.arange(int(n * 7 / 5) + 1)
    days = days[(days + 1) % 7 < 5][:n]
    time = START + days.astype(np.int64) * DAY
    s = 50.0 * np.exp(np.cumsum(rng.normal(0.0, draw(st.floats(0.005, 0.04)), n)))
    index = 300.0 * np.exp(np.cumsum(rng.normal(0.0, 0.01, n)))
    index[: draw(st.integers(0, 60))] = 0.0
    rate = 3.6 * np.exp(np.cumsum(rng.normal(0.0, 0.003, n)))
    return time, s, rate, index


def _terms(years: int, espp: Sale, rsu: Sale, savings: float) -> Terms:
    start = START + 70 * DAY
    return Terms(
        (
            PlanTerms("X", EsppPlan(start, 0.15, 0.15, 6), espp, 2),
            PlanTerms("X", RsuPlan(start + 31 * DAY, 20_000.0), rsu, 1),
        ),
        SALARY, years, savings,
    )  # fmt: skip


def _real(m: Market, anchor: int) -> Realization:
    time, s, rate, index = m
    return Realization(
        {"X": Bars(time, s, rate, True)}, Bars(time, index, rate, True), CPI, 0, anchor
    )


@settings(max_examples=30, deadline=None)
@given(
    m=market(), espp=st.sampled_from(SALES), rsu=st.sampled_from(SALES), k=st.integers(1, 3),
    seed=st.integers(0, 1000), savings=st.floats(0.0, 1e6),
)  # fmt: skip
def test_no_lookahead(m: Market, espp: Sale, rsu: Sale, k: int, seed: int, savings: float) -> None:
    time, s, rate, index = m
    anchor = int(time[100])
    full = evaluate(_real(m, anchor), _terms(4, espp, rsu, savings))
    # The bars after the k-th anniversary changed: it and the earlier ones stay.
    t = int(points(START + 70 * DAY, k)[-1])
    later = time > t
    rng = np.random.default_rng(seed)
    moved = (
        time,
        np.where(later, s * np.exp(rng.normal(0, 0.3, len(s))), s),
        np.where(later, rate * 1.3, rate),
        np.where(later, index * 0.5, index),
    )
    other = evaluate(_real(moved, anchor), _terms(4, espp, rsu, savings))
    # ... and cut at it, with k years.
    short = evaluate(_real(m, anchor), _terms(k, espp, rsu, savings))
    for out in (other, short):
        compare(out.wealth[:, :k].ravel(), full.wealth[:, :k].ravel().tolist())
        compare(out.concentration[:, :k].ravel(), full.concentration[:, :k].ravel().tolist())


@settings(max_examples=30, deadline=None)
@given(
    m=market(), espp=st.sampled_from(SALES), rsu=st.sampled_from(SALES),
    savings=st.floats(0.0, 1e6), more=st.floats(1.0, 1e6),
)  # fmt: skip
def test_concentration_and_savings(
    m: Market, espp: Sale, rsu: Sale, savings: float, more: float
) -> None:
    anchor = int(m[0][300])
    a = evaluate(_real(m, anchor), _terms(4, espp, rsu, savings))
    b = evaluate(_real(m, anchor), _terms(4, espp, rsu, savings + more))
    assert np.isfinite(a.wealth).all()
    assert ((a.concentration >= 0) & (a.concentration <= 1)).all()
    # The savings add the same to both ways, in proportion to themselves, and dilute the stock.
    gap = b.wealth - a.wealth
    compare(gap[DIVERSIFY], gap[HOLD].tolist())
    assert (gap > 0).all()
    assert (b.concentration <= a.concentration + 1e-12).all()
    if espp == "keep" and rsu == "keep":
        compare(a.wealth[DIVERSIFY], a.wealth[HOLD].tolist())


@settings(max_examples=20, deadline=None)
@given(
    m=market(), espp=st.sampled_from(SALES), rsu=st.sampled_from(SALES),
    savings=st.floats(0.0, 1e6), shift=st.integers(0, 6),
)  # fmt: skip
def test_agrees_with_the_scalar_model(
    m: Market, espp: Sale, rsu: Sale, savings: float, shift: int
) -> None:
    time, s, rate, index = m
    anchor = int(time[len(time) // 2])
    r = _real(m, anchor)
    out = evaluate(
        Realization(r.stocks, r.index, CPI, shift, anchor), _terms(4, espp, rsu, savings)
    )
    start = START + 70 * DAY
    wealth, conc = golden_evaluate(
        time.tolist(), s.tolist(), rate.tolist(), index.tolist(), rate.tolist(),
        espp={"start": _after(start, shift), "contribution": 0.15, "discount": 0.15,
              "lookback": 6, "limit": True, "leftover": "carry", "track": "102",
              "period_start": "purchase", "dollars": True, "sale": espp, "hold_years": 2},
        rsu={"start": _after(start + 31 * DAY, shift), "grant": 20_000.0, "grant_in": "value",
             "grants": 5, "vest_years": 4, "cliff_months": 12, "vest_every": 3, "sale": rsu,
             "hold_years": 1},
        monthly=40_000.0, growth=0.03, year0=2018, years=4, savings=savings, anchor=anchor,
    )  # fmt: skip
    for way in (HOLD, DIVERSIFY):
        compare(out.wealth[way], wealth[way])
        compare(out.concentration[way], conc[way])
