"""Properties of ``app.analysis.setup_history`` (DT1): no lookahead (a firing closed by bar k is
the same when the bars after k arrive), the same result on every run, costs only lower R, a short
is the long of the reciprocal prices, and the ORB and level firings read no later bar."""

from __future__ import annotations

from dataclasses import fields, replace

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import setup_history as sh
from app.analysis.volatility import unit_volatility
from app.data.trading_calendar import nyse_hours
from app.models.bars import BarFrame
from tests.golden.harness import check_no_lookahead
from tests.golden.realized_models import daily_from, five_minute_bars
from tests.golden.test_golden_setup_history import closes, wicks

CALENDAR = nyse_hours()
FIRST = int(np.searchsorted(CALENDAR[0], 18_995))


@st.composite
def frames(draw: st.DrawFn) -> BarFrame:
    seed = draw(st.integers(0, 10_000))
    if draw(st.booleans()):
        return wicks(five_minute_bars(CALENDAR, FIRST, 8, seed, drop=0.05), seed)
    return wicks(daily_from(five_minute_bars(CALENDAR, FIRST, 150, seed)), seed)


plans = st.tuples(
    st.floats(0.2, 3.0), st.floats(0.2, 3.0), st.integers(1, 30), st.sampled_from(["long", "short"])
)


def _same(a: sh.Played, b: sh.Played) -> None:
    for f in fields(sh.Played):
        np.testing.assert_allclose(getattr(a, f.name), getattr(b, f.name), rtol=1e-12, atol=1e-12)


def _counted(frame: BarFrame, sigma: np.ndarray, plan: tuple[float, float, int, str]) -> sh.Played:
    kt, ks, h, side = plan
    bars = np.flatnonzero(sh.eligible(frame, sigma, closes(frame))).astype(np.int64)
    return sh.counted(sh.play(frame, sigma, bars, kt, ks, h, side, sh.Costs(0.0005, 0.0001)))[0]  # type: ignore[arg-type]


@settings(max_examples=40, deadline=None)
@given(frame=frames(), plan=plans, data=st.data())
def test_a_closed_firing_never_changes_when_later_bars_arrive(
    frame: BarFrame, plan: tuple[float, float, int, str], data: st.DataObject
) -> None:
    sigma = unit_volatility(frame)
    k = data.draw(st.integers(len(frame) // 3, len(frame) - 1))
    full = _counted(frame, sigma, plan)
    # The prefix's own sigma, as the API computes it on the bars it has (DT16's review: the full
    # frame's sigma hid that the window was set by the last bar's rate).
    past = frame.take(slice(0, k + 1))
    prefix = _counted(past, unit_volatility(past), plan)
    assert (prefix.exit <= k).all()
    _same(prefix, full.take(np.arange(len(prefix.bar))))


@settings(max_examples=20, deadline=None)
@given(frame=frames(), plan=plans)
def test_the_same_result_on_every_run(frame: BarFrame, plan: tuple[float, float, int, str]) -> None:
    sigma = unit_volatility(frame)
    _same(_counted(frame, sigma, plan), _counted(frame, sigma, plan))


@settings(max_examples=30, deadline=None)
@given(frame=frames(), plan=plans, cost=st.floats(1e-5, 0.01), slip=st.floats(0, 0.01))
def test_costs_only_lower_r_and_none_leave_it_gross(
    frame: BarFrame, plan: tuple[float, float, int, str], cost: float, slip: float
) -> None:
    kt, ks, h, side = plan
    sigma = unit_volatility(frame)
    bars = np.flatnonzero(sh.eligible(frame, sigma, closes(frame))).astype(np.int64)
    free = sh.play(frame, sigma, bars, kt, ks, h, side, sh.Costs())  # type: ignore[arg-type]
    paid = sh.play(frame, sigma, bars, kt, ks, h, side, sh.Costs(cost, slip))  # type: ignore[arg-type]
    np.testing.assert_allclose(free.r_net, free.r_gross, rtol=1e-12, atol=1e-12)
    assert (paid.r_net < paid.r_gross).all()
    assert (free.mae >= 0).all()
    assert (free.mfe >= 0).all()


@settings(max_examples=30, deadline=None)
@given(frame=frames(), plan=plans)
def test_a_short_is_the_long_of_the_reciprocal_prices(
    frame: BarFrame, plan: tuple[float, float, int, str]
) -> None:
    kt, ks, h, _ = plan
    flipped = replace(
        frame, open=1 / frame.open, high=1 / frame.low, low=1 / frame.high, close=1 / frame.close
    )
    sigma = unit_volatility(frame)
    bars = np.flatnonzero(sh.eligible(frame, sigma, closes(frame))).astype(np.int64)
    long = sh.play(frame, sigma, bars, kt, ks, h, "long", sh.Costs())
    short = sh.play(flipped, sigma, bars, kt, ks, h, "short", sh.Costs())
    assert long.code.tolist() == short.code.tolist()
    assert long.exit.tolist() == short.exit.tolist()


class _Spec:
    """A firing rule as an indicator-shaped spec, for ``check_no_lookahead``."""

    def __init__(self, rule: str) -> None:
        self.rule = rule
        self.id = f"setup_history.{rule}"

    def run(self, frame: BarFrame, params: object) -> dict[str, np.ndarray]:
        if self.rule == "orb":
            return {"fired": sh.orb_firings(frame, 30, "long").astype(np.float64)}
        return {"fired": sh.level_firings(frame, float(frame.close[0]), "short").astype(np.float64)}


@settings(max_examples=30, deadline=None)
@given(frame=frames(), rule=st.sampled_from(["orb", "level"]), data=st.data())
def test_the_firings_read_no_later_bar(frame: BarFrame, rule: str, data: st.DataObject) -> None:
    ks = data.draw(st.lists(st.integers(0, len(frame) - 1), min_size=1, max_size=4, unique=True))
    check_no_lookahead(_Spec(rule), frame, {}, ks)  # type: ignore[arg-type]
