"""Properties of the session clock and the exit rules (DT2, DT3): no lookahead (the plan made at a
bar is the same when later bars arrive; the History tab's firings closed by a bar never change;
the indicators the rules read pass ``check_no_lookahead``), the same result on every run, a wider
window holds every narrower one's paths, flat-by only shortens a path, and the rules' prices sit on
the tick away from the entry."""

from __future__ import annotations

from dataclasses import fields

import numpy as np
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from app.analysis import exit_rules as er
from app.analysis import session_clock as sc
from app.analysis import setup_history as sh
from app.analysis import trade_plan as tp
from app.analysis.volatility import unit_volatility
from app.data.trading_calendar import nyse_hours
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame
from tests.golden.harness import check_no_lookahead
from tests.golden.realized_models import five_minute_bars
from tests.golden.test_golden_setup_history import wicks

CAL = nyse_hours()
FIRST = int(np.searchsorted(CAL[0], 20_400))
SLOW = settings(max_examples=6, deadline=None, suppress_health_check=[HealthCheck.too_slow])


def frame(seed: int, sessions: int = 26) -> BarFrame:
    return wicks(five_minute_bars(CAL, FIRST, sessions, seed, drop=0.02), seed)


def clock(f: BarFrame, origin: int, k: int, mine: str | None) -> tp.Clock:
    flats = sc.flat_times(CAL[1], CAL[2], "America/New_York", mine)
    return tp.Clock(k, CAL[1], CAL[2], flats, int(f.time[origin]) - 10 * 86_400)


def plan(f: BarFrame, origin: int, k: int, mine: str | None) -> tp.Plan | None:
    c = float(f.close[origin])
    sigma = np.full(len(f), 0.0015)
    try:
        return tp.plan(f, origin, c, c * 1.004, c * 0.997, 24, sigma, clock(f, origin, k, mine))
    except tp.EntryAfterFlatError:
        return None  # an origin on flat-by's last bar is refused, whatever comes after it


def summary_of(p: tp.Plan | None) -> str:
    """Every number of the plan but the outcome after the origin (repr: NaN equals NaN)."""
    return "none" if p is None else repr((p.summary, p.heat, p.clock, p.calibration))


@SLOW
@given(st.integers(0, 10_000), st.integers(1, 200), st.sampled_from([None, "14:30"]))
@example(1758, 1, None)  # the origin is flat-by's last bar: refused before and after
def test_the_plan_reads_no_bar_after_its_origin(seed: int, extra: int, mine: str | None) -> None:
    f = frame(seed)
    origin = len(f) - 300
    before = plan(f.take(slice(0, origin + 1)), origin, 2, mine)
    after = plan(f.take(slice(0, origin + 1 + extra)), origin, 2, mine)
    assert summary_of(before) == summary_of(after)
    assert summary_of(after) == summary_of(
        plan(f.take(slice(0, origin + 1 + extra)), origin, 2, mine)
    )


@SLOW
@given(st.integers(0, 10_000), st.integers(0, 4), st.sampled_from([None, "13:00"]))
def test_wider_windows_and_earlier_flat_by(seed: int, k: int, mine: str | None) -> None:
    f = frame(seed, 12)
    session = f.session
    assert session is not None
    origin = len(f) - 30
    sigma = np.full(len(f), 0.0015)
    day = sc.session_index(f.time, CAL[1])
    step = sc.step_of(f.time)
    ends = sc.bar_ends(f.time, step, CAL[2], day)
    place = sc.place(f.time, step, CAL[1], day)

    def built(kk: int, at: str | None) -> tp.Paths:
        flats = sc.flat_times(CAL[1], CAL[2], "America/New_York", at)
        last = sc.last_inside(session, ends, flats[day])
        near = (np.abs(place - place[origin]) <= kk) & (session < session[origin])
        starts = np.flatnonzero(near[: origin + 1]).astype(np.int64)
        return tp.clock_paths(f.take(slice(0, origin + 1)), sigma, 40, starts, last[starts])

    narrow, wide = built(k, mine), built(k + 1, mine)
    assert set(narrow.start.tolist()) <= set(wide.start.tolist())
    by_close, mine_paths = built(k, None), built(k, mine)
    assert by_close.length is not None
    assert mine_paths.length is not None
    lengths = dict(zip(by_close.start.tolist(), by_close.length.tolist(), strict=True))
    for s, n in zip(mine_paths.start.tolist(), mine_paths.length.tolist(), strict=True):
        assert n <= lengths[s]
    out = tp.simulate(wide, 1.0, 0.0, 1.5, -1.0)
    np.testing.assert_allclose(out.target + out.stop + out.neither, 1.0, atol=1e-12)
    assert not (out.flat & (out.neither == 0)).any()


@SLOW
@given(st.integers(0, 10_000), st.integers(1, 120), st.sampled_from(["long", "short"]))
def test_my_flat_by_closes_no_firing_twice(seed: int, cut: int, side: sh.Side) -> None:
    """A firing the History tab counted as closed by bar k is the same when later bars arrive."""
    f = frame(seed, 8)
    assert f.session is not None
    flats = sc.flat_times(CAL[1], CAL[2], "America/New_York", "14:00")

    def run(g: BarFrame) -> sh.Played:
        assert g.session is not None
        day = sc.session_index(g.time, CAL[1])
        closes = flats[day]
        last = sc.last_inside(
            g.session, sc.bar_ends(g.time, sc.step_of(g.time), CAL[2], day), closes
        )
        sigma = unit_volatility(g) * 0 + 0.0015
        ok = sh.eligible(g, sigma, closes, last)
        bars = np.flatnonzero(ok).astype(np.int64)
        return sh.play(g, sigma, bars, 1.0, 1.0, 12, side, sh.Costs(), last)

    full = run(f)
    part = run(f.take(slice(0, len(f) - cut)))
    closed = part.take(part.code != sh.OPEN)
    mine = full.take(np.isin(full.bar, closed.bar))
    for field in fields(sh.Played):
        np.testing.assert_allclose(
            getattr(closed, field.name), getattr(mine, field.name), rtol=1e-12, atol=1e-12
        )


def test_the_rules_indicators_read_no_later_bar() -> None:
    f = frame(3, 4)
    ks = range(0, len(f), 37)
    check_no_lookahead(CATALOG["opening_range"], f, {"minutes": 15}, ks)
    check_no_lookahead(CATALOG["atr"], f, {"length": 14, "ma_type": "rma"}, ks)


@given(
    st.floats(1.0, 500.0),
    st.floats(0.05, 10.0),
    st.integers(0, 4),
    st.sampled_from(["long", "short"]),
    st.floats(0.5, 4.0),
)
def test_the_prices_sit_on_the_tick_away_from_the_entry(
    entry: float, pct: float, decimals: int, side: er.Side, r: float
) -> None:
    f = frame(1, 2)
    ctx = er.Context(f, decimals, None, "none", 3.0, None, None)
    sign = 1 if side == "long" else -1
    raw = entry * (1 - sign * pct / 100)
    out = er.exits(
        er.Rule("percent", percent=pct, target_r=r), ctx, entry, entry * (1 + sign * 0.1), raw, side
    )
    tick = 10.0**-decimals
    assert abs(out.stop / tick - round(out.stop / tick)) < 1e-6
    assert abs(out.target / tick - round(out.target / tick)) < 1e-6
    assert sign * (raw - out.stop) >= -1e-9  # away from the entry, never closer
    assert sign * (raw - out.stop) < tick + 1e-9
    want = entry + sign * r * abs(entry - out.stop)
    assert abs(out.target - want) <= tick / 2 + 1e-9
    assert out == er.exits(
        er.Rule("percent", percent=pct, target_r=r), ctx, entry, entry * (1 + sign * 0.1), raw, side
    )
