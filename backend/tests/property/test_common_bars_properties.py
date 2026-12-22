"""QB-D11's common bars at no lookahead: two symbols on different calendars, both cut at the same
day (as a replay or a live chart loads them), give every bar up to that day the value the whole
history gives it; on weekly and monthly bars every period before the cut's own, the cut's period
being both symbols' unfinished bar."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.data.resample import resample
from app.indicators.catalog import CATALOG
from app.indicators.registry import bar_keys
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, Interval

PARAMS: dict[str, dict[str, object]] = {
    "beta_vs": {"benchmark": "SPY", "length": 3},
    "corr_vs": {"benchmark": "SPY", "length": 4},
    "rel_strength": {"benchmark": "SPY", "show": "slope", "slope_length": 3},
    "rotation": {"benchmark": "SPY", "strength": 5, "momentum": 2, "normalized": True},
}


@st.composite
def calendar(draw: st.DrawFn, first: int) -> BarFrame:
    """Daily bars from ``first`` with gaps of 1 to 4 days and positive closes."""
    gaps = draw(st.lists(st.integers(1, 4), min_size=10, max_size=60))
    days = first + np.cumsum(gaps) - gaps[0]
    steps = draw(st.lists(st.floats(-0.05, 0.05), min_size=len(gaps), max_size=len(gaps)))
    close = 100 * np.exp(np.cumsum(steps))
    return BarFrame.from_columns(days * SECONDS_PER_DAY, close, close, close, close)


def _cut(frame: BarFrame, day: int) -> BarFrame:
    return frame.take(frame.time // SECONDS_PER_DAY <= day)


@settings(max_examples=60, deadline=None)
@given(
    data=st.data(),
    interval=st.sampled_from([Interval.D1, Interval.W1, Interval.M1]),
    name=st.sampled_from(sorted(PARAMS)),
)
def test_no_lookahead_on_common_bars(data: st.DataObject, interval: Interval, name: str) -> None:
    stock, bench = data.draw(calendar(19_730)), data.draw(calendar(19_731))
    day = data.draw(st.integers(19_730, int(stock.time[-1] // SECONDS_PER_DAY)))
    spec, params = CATALOG[name], PARAMS[name]

    def run(a: BarFrame, b: BarFrame) -> tuple[BarFrame, dict[str, FloatArray]]:
        a, b = resample(a, interval), resample(b, interval)
        out = spec.run(a, params, peers={"SPY": b}, interval=interval)
        return a, out

    whole, full = run(stock, bench)
    part, cut = run(_cut(stock, day), _cut(bench, day))
    last = bar_keys(np.array([day * SECONDS_PER_DAY]), interval)[0]
    done = bar_keys(part.time, interval) < last if interval is not Interval.D1 else slice(None)
    for out, values in cut.items():
        np.testing.assert_allclose(
            values[done], full[out][: len(part)][done], rtol=1e-12, atol=1e-12, equal_nan=True
        )
    assert np.array_equal(whole.time[: len(part)], part.time)
