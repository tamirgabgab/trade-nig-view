"""DT4 by hand (ADR 0126): the limits, the binding one, Kelly from the lower bound, the ladder, the
fresh price and the budget split."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis import budget_split as bs
from app.analysis import position_size as ps
from app.analysis import pre_trade as pt
from app.models.bars import BarFrame
from app.models.settings import SizingSettings

S = SizingSettings()  # account 10,000; max loss 1% ($100); cap 25% ($2,500); order $25,000


def edge(target: int = 60, stop: int = 40, low: float = 0.5, high: float = 0.7) -> ps.Edge:
    return ps.Edge(target, stop, 5, low, high, 2.0, -1.0, 8, 6, None)


def sized(**kw: object) -> ps.Size:
    args: dict[str, object] = {
        "side": 1,
        "entry": 100.0,
        "stop": 98.0,
        "target": 106.0,
        "fresh": None,
        "immediate": True,
        "account": 10_000.0,
        "cash": 10_000.0,
        "s": S,
        "edge": None,
    }
    args.update(kw)
    return ps.size(**args)  # type: ignore[arg-type]  # the test's own dict of the keywords


def test_the_position_cap_binds_a_tight_stop() -> None:
    # risk $2 a share: max loss 100/2 = 50, cap 2500/100 = 25, order 250, cash (10,000 - 500)/100
    # = 95; Kelly off (no history); the ladder thin: 0.25 x 100 / 2 = 12.
    got = sized()
    units = {r.id: r.units for r in got.rows}
    assert units == {
        "max_loss": 50,
        "position_cap": 25,
        "largest_order": 250,
        "cash": 95,
        "kelly": None,
        "ladder": 12,
    }
    assert got.units == 12
    assert got.binding == "ladder"
    assert got.ladder.level == "thin"
    assert got.ladder.criteria == ()


def test_kelly_at_the_lower_bound() -> None:
    # p = 0.5, b = 2: f* = 0.5 - 0.5 / 2 = 0.25, half Kelly 0.125; loss 1R: K = 0.125 x 10,000
    # = $1,250 at risk, 625 shares; not binding.
    assert ps.kelly_lower(0.5, 2.0, 0.5) == pytest.approx(0.125)
    got = sized(edge=edge())
    assert got.kelly == pytest.approx(0.125)
    assert {r.id: r.units for r in got.rows}["kelly"] == 625


def test_no_edge_at_the_lower_bound_gives_zero() -> None:
    # p = 0.3, b = 2: 0.3 - 0.7 / 2 < 0
    got = sized(edge=edge(low=0.3))
    assert got.kelly == 0
    assert got.units == 0
    assert got.binding == "kelly"


def test_the_ladder() -> None:
    assert ps.ladder(edge(target=10, stop=10), S).level == "thin"  # n = 20 < 30
    assert ps.ladder(edge(), S).level == "moderate"  # n 100, width 0.2 > 0.15
    strong = ps.ladder(edge(low=0.55, high=0.65), S)
    assert strong.level == "strong"
    assert strong.cap == 1.0
    # the recent hit 8/14 = 0.571 outside [0.6, 0.7]: no agreement, thin
    assert ps.ladder(edge(low=0.6, high=0.7), S).level == "thin"
    # PBO measured and high: moderate at most
    pbo = ps.Edge(60, 40, 5, 0.55, 0.65, 2.0, -1.0, 8, 6, 0.4)
    assert ps.ladder(pbo, S).level == "moderate"
    # too few recent firings to agree (5 < 10)
    few = ps.Edge(60, 40, 5, 0.55, 0.65, 2.0, -1.0, 3, 2, None)
    assert ps.ladder(few, S).level == "thin"


def test_the_stricter_of_percent_and_dollars() -> None:
    assert ps.stricter(1, 50, 10_000) == 50
    assert ps.stricter(1, None, 10_000) == 100
    assert ps.stricter(None, None, 10_000) is None


def test_the_fresh_price_is_the_worse_for_the_side() -> None:
    # long, fresh 101: sized at 101; reward:risk (106 - 101) / 3 = 1.67 passes 1.5
    got = sized(fresh=101.0)
    assert got.price == 101
    assert got.resized
    assert got.rr == pytest.approx(5 / 3)
    # fresh 102: (106 - 102) / 4 = 1 < 1.5: the move already happened
    gone = sized(fresh=102.0)
    assert gone.refused == "reward_risk"
    assert gone.units == 0
    # a fresh price below a long's entry does not lower it; a resting order keeps its price
    assert sized(fresh=99.0).price == 100
    assert sized(fresh=101.0, immediate=False).price == 100
    # short: the lower
    short = sized(side=-1, stop=102.0, target=94.0, fresh=99.5)
    assert short.price == 99.5


def test_a_stop_on_the_wrong_side_is_refused() -> None:
    assert sized(stop=101.0).refused == "stop_side"
    at = sized(stop=100.0)  # no risk a unit: refused, not a division by zero
    assert (at.refused, at.units) == ("stop_side", 0)
    assert {r.id for r in at.rows if r.units is None} >= {"max_loss", "ladder"}


def test_the_stricter_of_two_minimums_is_the_larger() -> None:
    assert ps.stricter_floor(2, 500, 10_000) == 500
    assert ps.stricter_floor(2, 500, 50_000) == 1_000
    assert ps.stricter_floor(2, None, 10_000) == 200
    assert ps.stricter_floor(None, None, 10_000) is None


def test_the_correlated_bet_only_shrinks() -> None:
    # $60 lost at an open long's stop, rho 0.5: room 100 - 30 = 70, 35 shares; a short adds 0
    open_ = [ps.OpenRisk("MSFT", 1, 60.0)]
    got = sized(open_=open_, rho=[0.5], s=S.model_copy(update={"cap_thin": 1.0}))
    assert {r.id: r.units for r in got.rows}["correlated"] == 35
    hedge = sized(open_=[ps.OpenRisk("MSFT", -1, 60.0)], rho=[0.5])
    assert {r.id: r.units for r in hedge.rows}["correlated"] == 50
    assert ps.correlated_loss(1, open_, [-0.9]) == 0


def test_a_coin_sizes_in_fractions() -> None:
    got = sized(fractional=True, s=S.model_copy(update={"cap_thin": 1.0}))
    assert got.units == pytest.approx(25.0)  # the cap, 2500 / 100, exact
    assert {r.id: r.units for r in got.rows}["max_loss"] == pytest.approx(50.0)


def test_daily_rho() -> None:
    day = 86_400
    t = np.arange(30, dtype=np.int64) * day
    a = 100 * np.exp(
        np.cumsum(np.tile([0, 0.01, -0.02, 0.03, 0.0, 0.01, -0.01, 0.02, 0.0, 0.01], 3))
    )
    frame = BarFrame(t, a, a, a, a, a, np.ones(30))
    assert ps.daily_rho(frame, frame, 60, int(t[-1])) == pytest.approx(1.0)
    # DT16's review (DT-D6, ADR 0140): under 20 common returns it is not measured (3 days gave
    # +-1 from 2 returns); 21 days are 20 returns.
    assert math.isnan(ps.daily_rho(frame, frame, 60, int(t[19])))
    assert ps.daily_rho(frame, frame, 60, int(t[20])) == pytest.approx(1.0)


def test_an_unmeasured_correlation_counts_whole() -> None:
    """DT-D6: an open entry whose correlation is not measured adds its whole loss (rho+ = 1, the
    cautious side), whatever its side; a measured hedge adds nothing."""
    long_, short = (
        pt.Entry("NEW", 1, 10.0, 9.0, 5, True, 5.0),
        pt.Entry("NEW", -1, 10.0, 11.0, 5, True, 5.0),
    )
    risks, rho = pt.open_bet([long_, short], [math.nan, math.nan], 1)
    assert ps.correlated_loss(1, risks, rho) == pytest.approx(10.0)
    risks, rho = pt.open_bet([short], [0.9], 1)
    assert ps.correlated_loss(1, risks, rho) == 0


def test_split_by_hand() -> None:
    # 10,000, 5% buffer: 9,500 over 1:1:2 = 2,375, 2,375, 4,750; cap 4,000: 4,000 and the excess
    # 750 shared 1:1, 2,750 each
    got = bs.split(10_000, [1, 1, 2], 5, 4_000, 500)
    assert [x.amount for x in got.slices] == pytest.approx([2_750, 2_750, 4_000])
    assert [x.why for x in got.slices] == [None, None, "capped"]
    # a slice under the minimum is dropped and shared out: 9,500 x 0.1 / 10.1 = 94 < 500
    small = bs.split(10_000, [0.1, 5, 5], 5, None, 500)
    assert [x.amount for x in small.slices] == pytest.approx([0, 4_750, 4_750])
    assert small.slices[0].why == "dropped"
    # every slice at the cap: the rest unspent
    full = bs.split(10_000, [1, 1], 0, 3_000, None)
    assert full.unspent == pytest.approx(4_000)


def test_a_reward_to_risk_equal_to_the_minimum_passes() -> None:
    # 1.71 / 1.14 is 1.5 on paper and a float's width under it in binary.
    assert (23.15 - 21.44) / (21.44 - 20.30) < 1.5
    got = sized(entry=21.44, stop=20.30, target=23.15)
    assert got.refused is None
    assert got.units > 0
