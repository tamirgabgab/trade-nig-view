"""LP8 properties: an indicator from a longer interval on the chart's bars (ADR 0160).

On random sessions (whole and half days, in New York, Tel Aviv and a coin's UTC day), the mapped
EMA equals a scalar golden loop on every bar, and it has no lookahead: the chart's first ``k + 1``
bars, with the higher bars built only from what exists by then (the day or the 4h block still
open, partial), give the same value at bar ``k`` (``check_no_lookahead``'s guarantee, through the
mapping).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.backtest.signals import IndicatorSource
from app.data.resample import aggregate, resample_intraday
from app.data.sessions import session_days
from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, Interval

HOUR = 3600
#: Each zone's first bar of a session, local hours after midnight (a coin's day starts at 0).
OPENS = {"America/New_York": 9.5, "Asia/Jerusalem": 9.75, "UTC": 0.0}
PARAMS = {"length": 3}


def _hours(day0: int, counts: list[int], zone: str, closes: FloatArray) -> BarFrame:
    """1h bars: ``counts[i]`` bars from the zone's open of business day ``i`` (a half day has
    fewer); local wall times converted to UTC by the zone's offset that day."""
    times: list[int] = []
    for i, n in enumerate(counts):
        day = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(days=day0 + i)
        local = datetime(day.year, day.month, day.day, tzinfo=ZoneInfo(zone))
        first = int(local.timestamp() + OPENS[zone] * HOUR)
        times += [first + h * HOUR for h in range(n)]
    t = np.array(times, dtype=np.int64)
    c = closes[: len(t)]
    frame = BarFrame.from_columns(t, c, c + 1, c - 1, c)
    return frame.with_session(session_days(t, zone))


def _daily(hours: BarFrame) -> BarFrame:
    """The daily bars of the hours that exist (the last one partial while its session runs)."""
    assert hours.session is not None
    days = aggregate(hours, hours.session)
    sessions = np.unique(hours.session)
    return BarFrame.from_columns(
        sessions * SECONDS_PER_DAY, days.open, days.high, days.low, days.close
    )


def _four(hours: BarFrame) -> BarFrame:
    assert hours.session is not None
    return resample_intraday(hours, hours.session, Interval.H4)


def _mapped(hours: BarFrame, higher: BarFrame, interval: Interval) -> FloatArray:
    source = IndicatorSource(hours, Interval.H1, lambda _: higher, (interval,))
    return source("ema", interval, PARAMS)["ma"]


def _golden(hours: BarFrame, higher: BarFrame, interval: Interval) -> FloatArray:
    """One chart bar at a time: the last higher bar closed by then, its EMA (NaN: none)."""
    assert hours.session is not None
    ema = get_spec("ema").run(higher, PARAMS)["ma"]
    out = np.full(len(hours), np.nan)
    for t in range(len(hours)):
        for j in range(len(higher)):
            if interval is Interval.D1:
                closed = higher.time[j] // SECONDS_PER_DAY < hours.session[t]
            else:
                closed = higher.time[j] + 4 * HOUR <= hours.time[t] + HOUR
            if closed:
                out[t] = ema[j]
    return out


days_st = st.lists(st.integers(min_value=1, max_value=7), min_size=2, max_size=12)


@settings(max_examples=40, deadline=None)
@given(
    counts=days_st,
    zone=st.sampled_from(sorted(OPENS)),
    interval=st.sampled_from([Interval.D1, Interval.H4]),
    seed=st.integers(min_value=0, max_value=10_000),
)
def test_the_mapping_equals_the_golden_loop_and_never_looks_ahead(
    counts: list[int], zone: str, interval: Interval, seed: int
) -> None:
    closes = 100 + np.cumsum(np.random.default_rng(seed).normal(size=sum(counts)))
    hours = _hours(19_000, counts, zone, closes)
    build = _daily if interval is Interval.D1 else _four
    full = _mapped(hours, build(hours), interval)
    np.testing.assert_allclose(
        full, _golden(hours, build(hours), interval), rtol=1e-12, atol=1e-12, equal_nan=True
    )
    for k in range(len(hours)):
        part = hours.take(slice(0, k + 1))
        got = _mapped(part, build(part), interval)
        np.testing.assert_allclose(
            got[k], full[k], rtol=1e-12, atol=1e-12, equal_nan=True, err_msg=f"bar {k}"
        )
