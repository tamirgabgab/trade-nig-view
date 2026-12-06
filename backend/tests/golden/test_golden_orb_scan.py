"""The ORB scan's trigger (DT6, ``app.analysis.orb_scan``): hand vectors, the golden loop on every
bar of several data sets (both sides, the volume on and off, a window), and the states."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from app.analysis import orb_scan as orb
from app.data.trading_calendar import nyse_hours
from app.models.bars import BarFrame
from tests.golden.orb_scan_model import golden_triggers
from tests.golden.realized_models import five_minute_bars
from tests.golden.test_golden_setup_history import wicks

CALENDAR = nyse_hours()
FIRST = int(np.searchsorted(CALENDAR[0], 18_995))  # 2022-01-03


def five(seed: int, days: int = 30, drop: float = 0.02) -> BarFrame:
    f = wicks(five_minute_bars(CALENDAR, FIRST, days, seed, drop=drop), seed)
    rng = np.random.default_rng(seed)
    return replace(f, volume=rng.lognormal(7, 0.6, len(f)))


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize(("minutes", "volume_x"), [(15, None), (30, None), (15, 1.5), (5, 2.0)])
def test_triggers_match_the_golden_loop(
    seed: int, side: orb.Side, minutes: int, volume_x: float | None
) -> None:
    f = five(seed)
    assert f.session is not None
    end = float(f.time[-1] - 3600 * 24 * 3)  # a window that cuts the last days off
    for e in (np.inf, end):
        got = orb.triggers(f, minutes, side, volume_x, np.full(len(f), e))
        want = golden_triggers(f.time.tolist(), f.high.tolist(), f.low.tolist(), f.close.tolist(),
                               f.volume.tolist(), f.session.tolist(), minutes, side, volume_x, e)  # fmt: skip
        np.testing.assert_array_equal(got, want)
        assert got.any()


def _frame(
    closes: list[float], highs: list[float], lows: list[float], vols: list[float]
) -> BarFrame:
    o = int(CALENDAR[1][FIRST])
    t = [o + 300 * i for i in range(len(closes))]
    f = BarFrame.from_columns(t, np.array(closes), np.array(highs), np.array(lows),
                              np.array(closes), volume=np.array(vols))  # fmt: skip
    return f.with_session(np.full(len(f), int(CALENDAR[0][FIRST]), dtype=np.int64))


def test_states_by_hand() -> None:
    o = float(CALENDAR[1][FIRST])
    # Range (15 min): bars 0-2, high 10.5, low 9.5, mean volume 100. Bar 3 closes at 10.6 on volume
    # 120 (short of 1.5x); bar 4 at 10.7 on 200: the trigger with the volume on.
    f = _frame([10, 10.2, 10.1, 10.6, 10.7], [10.3, 10.5, 10.2, 10.7, 10.8],
               [9.5, 10.0, 9.9, 10.4, 10.5], [100, 100, 100, 120, 200])  # fmt: skip
    end = o + 6 * 3600
    kw = {"opens": o, "window_end": end, "minutes": 15, "side": "long"}
    now = o + 5 * 300 + 1
    assert orb.orb_state(f, now=now, volume_x=None, **kw).trigger_time == int(f.time[3])
    loud = orb.orb_state(f, now=now, volume_x=1.5, **kw)
    assert (loud.state, loud.trigger_time, loud.trigger_price) == (
        "triggered",
        int(f.time[4]),
        10.7,
    )
    early = orb.orb_state(f.take(slice(0, 4)), now=o + 4 * 300, volume_x=1.5, **kw)
    assert (early.state, early.volume_low) == ("waiting", True)  # closed beyond, too quiet
    assert early.distance_pct == pytest.approx((10.5 / 10.6 - 1) * 100)
    assert orb.orb_state(f.take(slice(0, 2)), now=o + 600, volume_x=None, **kw).state == "forming"
    assert orb.orb_state(f, now=o - 60, volume_x=None, **kw).state == "not_open"
    late = orb.orb_state(f.take(slice(0, 3)), now=end, volume_x=None, **kw)
    assert late.state == "expired"
    short = orb.orb_state(f, now=now, volume_x=None, **{**kw, "side": "short"})
    assert (short.state, short.level) == ("waiting", 9.5)
    assert short.distance_pct == pytest.approx((1 - 9.5 / 10.7) * 100)
    assert orb.orb_state(f.take(slice(0, 0)), now=now, volume_x=None, **kw).state == "no_data"


def test_relative_and_dollar_volume() -> None:
    f = five(4, days=25, drop=0.0)
    opens = CALENDAR[1]
    today = float(opens[FIRST + 24])
    cut = f.take(slice(0, int(np.searchsorted(f.time, today + 3600))))  # an hour into today
    rv = orb.relative_volume(cut, opens, today, 20)
    t, v = cut.time, cut.volume
    past = [v[(t >= o) & (t + 300 <= o + 3600)].sum() for o in opens[FIRST + 4 : FIRST + 24]]
    assert rv == pytest.approx(v[t >= today].sum() / np.mean(past), rel=1e-9)
    assert orb.relative_volume(cut, opens, today, 30) is None  # not 30 sessions before
    d = orb.dollar_volume(cut, today)
    assert d == pytest.approx(float((cut.close[t >= today] * v[t >= today]).sum()), rel=1e-12)
