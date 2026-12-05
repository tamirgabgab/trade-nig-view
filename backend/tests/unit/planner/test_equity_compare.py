"""ES3a's ``equity_compare``: hand vectors for every track (before and after the 24 months, a loss,
the ESPP's and the RSU's capped work part, the offering start, vesting, the same amount, the
break-evens), a golden model on the data sets, and hypothesis properties (the break-even round
trip, the net rising with the price, the net never above the gross on a gain)."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from app.indicators.catalog import CATALOG
from app.planner.equity_compare import (
    RULE_IDS,
    Terms,
    equity_compare,
    espp_breakeven,
    espp_net,
    rsu_breakeven,
    rsu_net,
)
from app.planner.equity_rules import RULES
from tests.golden.equity_models import golden_equity_compare
from tests.golden.harness import compare, golden_frames

C, M = 0.25, 0.47


def ts(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp())


DAYS = ["2024-01-02", "2025-01-02", "2025-08-01", "2026-01-02", "2026-01-05", "2026-01-06"]
TIME = np.array([ts(d) for d in DAYS], dtype=np.int64)
PRICE = np.array([100.0, 120.0, 120.0, 120.0, 80.0, 90.0])


def test_every_rule_it_applies_exists_and_is_not_verified() -> None:
    ids = {r.id for r in RULES}
    assert set(RULE_IDS) <= ids
    assert equity_compare(TIME, PRICE, 0, 85.0, 90.0, Terms()).verified is False


def test_the_three_buyers_per_share_from_the_purchase() -> None:
    r = equity_compare(TIME, PRICE, 0, 85.0, 90.0, Terms())
    assert (r.r0, r.e0, r.w) == (100.0, 85.0, 15.0)
    assert r.capital_time == ts("2026-01-02") == r.rsu_capital_time
    # Regular: (1-c)(S - 100), a loss offset at c alike.
    np.testing.assert_allclose(r.regular.net, [0, 15, 15, 15, -15, -7.5], rtol=1e-12)
    np.testing.assert_allclose(
        r.espp.net,
        [
            0.53 * 15,  # day 0: the discount, all work income before the 24 months
            0.53 * 35,  # 2025: before the 24 months, all work income
            0.53 * 35,
            35 - 0.47 * 15 - 0.25 * 20,  # from 2 Jan 2026: W = 15 at m, the rest at c
            0.75 * -5,  # a loss, offset at c
            5 - 0.47 * 5,  # a gain below W: all of it at m (the work part capped by the gain)
        ],
        rtol=1e-12,
    )
    np.testing.assert_allclose(r.espp.gross, PRICE - 85.0, rtol=1e-12)
    np.testing.assert_allclose(r.espp.net_pct, r.espp.net / 85.0, rtol=1e-12)
    assert r.rsu is not None
    np.testing.assert_allclose(
        r.rsu.net,
        [
            53.0,
            0.53 * 120,
            0.53 * 120,
            120 - 0.47 * 90 - 0.25 * 30,  # after: A = 90 at m, the rest at c
            80 - 0.47 * 80,  # S below A: the work part capped by the value
            90 - 0.47 * 90,
        ],
        rtol=1e-12,
    )
    np.testing.assert_allclose(r.rsu.gross_pct, PRICE / 90.0, rtol=1e-12)  # 100 % = A
    assert r.rsu.cost == 0.0
    assert np.isnan(r.rsu.annual_net).all()


def test_the_offering_start_moves_the_espp_date_only() -> None:
    r = equity_compare(TIME, PRICE, 0, 85.0, 90.0, Terms(start="offering", lookback_months=6))
    assert r.capital_time == ts("2025-07-02")
    assert r.rsu_capital_time == ts("2026-01-02")
    # 1 Aug 2025 is after the offering's 24 months, before the purchase's.
    np.testing.assert_allclose(r.espp.net[2], 35 - 0.47 * 15 - 0.25 * 20, rtol=1e-12)
    np.testing.assert_allclose(r.espp.net[1], 0.53 * 35, rtol=1e-12)


def test_vesting_sets_the_vest_date() -> None:
    assert equity_compare(TIME, PRICE, 0, 85.0, 90.0, Terms()).vest_time is None
    r = equity_compare(TIME, PRICE, 0, 85.0, 90.0, Terms(vesting_months=12))
    assert r.vest_time == ts("2025-01-02")


def test_the_same_amount_scales_the_money_not_the_percent() -> None:
    one = equity_compare(TIME, PRICE, 0, 85.0, 90.0, Terms())
    x = equity_compare(TIME, PRICE, 0, 85.0, 90.0, Terms(amount=10_000.0))
    assert (x.regular.shares, x.regular.cost) == (100.0, 10_000.0)
    assert x.espp.shares == pytest.approx(10_000 / 85)
    assert x.espp.cost == pytest.approx(10_000.0)
    assert x.rsu is not None
    assert one.rsu is not None
    assert x.rsu.shares == pytest.approx(10_000 / 90)
    np.testing.assert_allclose(x.espp.net, one.espp.net * 10_000 / 85, rtol=1e-12)
    np.testing.assert_allclose(x.espp.net_pct, one.espp.net_pct, rtol=1e-12)
    np.testing.assert_allclose(x.rsu.net_pct, one.rsu.net_pct, rtol=1e-12)


def test_annual_percent_from_30_days() -> None:
    r = equity_compare(TIME, PRICE, 0, 85.0, 90.0, Terms())
    assert np.isnan(r.espp.annual_net[0])
    days = (ts("2025-01-02") - ts("2024-01-02")) / 86_400  # 366, a leap year
    want = (1 + 0.53 * 35 / 85) ** (365 / days) - 1
    assert r.espp.annual_net[1] == pytest.approx(want, rel=1e-12)


def test_breakevens() -> None:
    assert espp_breakeven(85, 15, 0.10, C, M).gross == pytest.approx(93.5)
    b = espp_breakeven(85, 15, 0.10, C, M)
    assert b.net_before == pytest.approx(85 * (1 + 0.10 / 0.53))
    # pE0 = 8.5 > (1-m) W = 7.95: past the work part, the rest at c.
    assert b.net_after == pytest.approx(85 + 15 + (8.5 - 7.95) / 0.75)
    assert espp_breakeven(85, 15, 0.05, C, M).net_after == pytest.approx(85 + 4.25 / 0.53)
    loss = espp_breakeven(85, 15, -0.10, C, M)
    assert loss.net_before == loss.net_after == pytest.approx(85 * (1 - 0.10 / 0.75))
    rsu = rsu_breakeven(90, 1.0, C, M)
    assert rsu.gross == 90
    assert rsu.net_before == pytest.approx(90 / 0.53)
    assert rsu.net_after == pytest.approx(90 + (90 - 47.7) / 0.75)
    assert rsu_breakeven(90, 0.4, C, M).net_after == pytest.approx(36 / 0.53)
    r = equity_compare(TIME, PRICE, 0, 85.0, None, Terms(p=0.2))
    assert r.rsu is None
    assert r.rsu_breakeven is None
    assert r.regular_breakeven.gross == pytest.approx(120)
    assert r.regular_breakeven.net_before == pytest.approx(100 * (1 + 0.2 / 0.75))


FRAMES = golden_frames()


@pytest.mark.parametrize(
    "terms",
    [
        Terms(),
        Terms(start="offering", lookback_months=12, amount=5_000.0, capital_rate=0.3),
        Terms(marginal_rate=0.31, lookback_months=3),
    ],
)
@pytest.mark.parametrize("data", sorted(FRAMES))
def test_matches_golden_model(terms: Terms, data: str) -> None:
    frame = FRAMES[data]
    out = CATALOG["espp_price"].run(
        frame, {"lookback_months": terms.lookback_months, "rsu_line": True}
    )
    s = out["source"]
    for i0 in np.linspace(len(frame) // 3, len(frame) - 1, 4).astype(int).tolist():
        e0, a = float(out["price"][i0]), float(out["rsu"][i0])
        r = equity_compare(frame.time, s, i0, e0, a, terms)
        want = golden_equity_compare(
            frame.time.tolist(), s.tolist(), i0, e0, a, terms.capital_rate,
            terms.marginal_rate, terms.start, terms.lookback_months, terms.amount,
        )  # fmt: skip
        assert r.rsu is not None
        compare(r.regular.net, want["reg_net"])
        compare(r.espp.net, want["espp_net"])
        compare(r.espp.gross, want["espp_gross"])
        compare(r.rsu.net, want["rsu_net"])


RATE = st.floats(0.0, 0.6)
PRICE_ST = st.floats(0.5, 1e4)


@settings(max_examples=200, deadline=None)
@given(
    e0=PRICE_ST,
    discount=st.floats(0.0, 0.9),
    p=st.floats(-0.5, 5.0),
    q=st.floats(0.0, 10.0),
    c=RATE,
    m=RATE,
)
def test_breakeven_round_trip(
    e0: float, discount: float, p: float, q: float, c: float, m: float
) -> None:
    """net(x) = p E0 at the ESPP's break-even, q A at the RSU's, p R0 at the regular buyer's."""
    w = e0 * discount
    b = espp_breakeven(e0, w, p, c, m)
    for x, after in ((b.net_before, False), (b.net_after, True)):
        net = espp_net(np.array([x - e0]), w, np.array([after]), c, m)[0]
        assert net == pytest.approx(p * e0, rel=1e-9, abs=1e-9 * e0)
    a = e0
    u = rsu_breakeven(a, q, c, m)
    for x, after in ((u.net_before, False), (u.net_after, True)):
        net = rsu_net(np.array([x]), a, np.array([after]), c, m)[0]
        assert net == pytest.approx(q * a, rel=1e-9, abs=1e-9 * a)


@settings(max_examples=200, deadline=None)
@given(
    prices=arrays(np.float64, 50, elements=PRICE_ST),
    e0=PRICE_ST,
    discount=st.floats(0.0, 0.9),
    after=st.booleans(),
    c=RATE,
    m=RATE,
)
def test_net_rises_with_the_price_and_stays_below_the_gross_on_a_gain(
    prices: np.ndarray, e0: float, discount: float, after: bool, c: float, m: float
) -> None:
    s = np.sort(prices)
    w = e0 * discount
    flags = np.full(len(s), after)
    gain = s - e0
    net = espp_net(gain, w, flags, c, m)
    assert (np.diff(net) >= -1e-9 * e0).all()
    assert (net[gain > 0] <= gain[gain > 0] + 1e-9).all()
    reg = (1 - c) * gain
    assert (np.diff(reg) >= 0).all()
    u = rsu_net(s, e0, flags, c, m)
    assert (np.diff(u) >= -1e-9 * e0).all()
    assert (u <= s + 1e-9).all()  # the RSU's gross is its whole value: cost 0
