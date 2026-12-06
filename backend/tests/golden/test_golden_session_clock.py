"""Golden model vs the session clock (DT2): the paths' starts, lengths and flat-by ends, and every
path's outcome and R, long and short, with flat-by at the close and at a time of the user's own,
``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import session_clock as sc
from app.analysis import trade_plan as tp
from app.data.trading_calendar import nyse_hours
from tests.golden.realized_models import five_minute_bars
from tests.golden.session_clock_model import golden_path, golden_starts
from tests.golden.test_golden_setup_history import wicks

RTOL, ATOL = 1e-9, 1e-12
CAL = nyse_hours()
HALF = 20_420  # 2025-11-28, a half day (13:00 New York)
FIRST = int(np.searchsorted(CAL[0], HALF)) - 8
FRAME = wicks(five_minute_bars(CAL, FIRST, 12, 7, drop=0.03), 7)
#: A volatility from bar 41 on (its value is the golden model's input, not under test here).
OHLC: tuple[list[float], ...] = tuple(
    x.tolist() for x in (FRAME.open, FRAME.high, FRAME.low, FRAME.close)
)
SIGMA = np.where(np.arange(len(FRAME)) > 40, 0.002, np.nan)


@pytest.mark.parametrize("mine", [None, "15:30", "12:00"])
@pytest.mark.parametrize("k", [0, 2])
@pytest.mark.parametrize("h", [6, 40])
@pytest.mark.parametrize("side", ["long", "short"])
def test_paths_and_outcomes_match_the_golden_model(
    mine: str | None, k: int, h: int, side: str
) -> None:
    opens, closes = CAL[1], CAL[2]
    flats = sc.flat_times(opens, closes, "America/New_York", mine)
    assert FRAME.session is not None
    origin = len(FRAME) - 50
    day = sc.session_index(FRAME.time, opens)
    step = sc.step_of(FRAME.time)
    ends = sc.bar_ends(FRAME.time, step, closes, day)
    last = sc.last_inside(FRAME.session, ends, flats[day])
    place = sc.place(FRAME.time, step, opens, day)
    pick = (np.abs(place - place[origin]) <= k) & (FRAME.session < FRAME.session[origin])
    starts = np.flatnonzero(pick[: origin + 1]).astype(np.int64)
    past = FRAME.take(slice(0, origin + 1))
    paths = tp.clock_paths(past, SIGMA[: origin + 1], h, starts, last[starts])
    lo_cal = int(np.searchsorted(opens, int(FRAME.time[0]))) - 1
    window: tuple[list[int], list[int], list[int]] = (
        opens[lo_cal:].tolist(),
        closes[lo_cal:].tolist(),
        flats[lo_cal:].tolist(),
    )
    want = golden_starts(
        FRAME.time[: origin + 1].tolist(),
        FRAME.session[: origin + 1].tolist(),
        SIGMA[: origin + 1].tolist(),
        window,
        origin,
        k,
        h,
    )
    assert paths.start.tolist() == [w.bar for w in want]
    assert paths.length is not None
    assert paths.at_flat is not None
    assert paths.length.tolist() == [w.length for w in want]
    assert paths.at_flat.tolist() == [w.at_flat for w in want]
    sign = 1 if side == "long" else -1
    up, down, scale = 0.9, -0.6, 1.3
    out = tp.simulate(tp.oriented_paths(paths, side), scale, 0.0, up, down, sign)  # type: ignore[arg-type]
    for i, w in enumerate(want):
        g = golden_path(
            OHLC[0],
            OHLC[1],
            OHLC[2],
            OHLC[3],
            w,
            float(SIGMA[w.bar]),
            scale,
            up,
            down,
            sign,
        )
        np.testing.assert_allclose(
            [out.target[i], out.stop[i], out.neither[i]],
            [g.target, g.stop, g.neither],
            rtol=RTOL,
            atol=ATOL,
        )
        assert bool(out.flat[i]) == g.flat
        if g.neither:
            np.testing.assert_allclose(out.r_neither[i], g.r_neither, rtol=RTOL, atol=ATOL)
        else:
            for got, exp, wt in (
                (out.r_target[i], g.r_target, g.target),
                (out.r_stop[i], g.r_stop, g.stop),
            ):
                if wt > 0:
                    np.testing.assert_allclose(got, exp, rtol=RTOL, atol=ATOL)


def test_the_data_reach_flat_by_and_the_half_day() -> None:
    """The cases above are not empty: the half day is before the origin, and paths end at
    flat-by there and on full days."""
    opens, closes = CAL[1], CAL[2]
    half = int(np.searchsorted(CAL[0], HALF))
    assert closes[half] - opens[half] == 3.5 * 3600
    assert FRAME.session is not None
    origin = len(FRAME) - 50
    assert HALF in FRAME.session[:origin].tolist()
    flats = sc.flat_times(opens, closes, "America/New_York", "15:30")
    assert flats[half] == closes[half]  # the early close comes first
    want = golden_starts(
        FRAME.time[: origin + 1].tolist(),
        FRAME.session[: origin + 1].tolist(),
        SIGMA[: origin + 1].tolist(),
        (opens[half - 10 :].tolist(), closes[half - 10 :].tolist(), flats[half - 10 :].tolist()),
        origin,
        2,
        40,
    )
    assert any(w.at_flat for w in want)
    assert not all(w.at_flat for w in want)
