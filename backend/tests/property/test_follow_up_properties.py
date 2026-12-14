"""Properties of ``app.analysis.follow_up`` (NT4): the entry comes after the firing and the exit
reads only the bars after the entry, up to its own: a shadow trade closed by bar k is the same
whatever bars follow k, and the same on the bars up to k alone; an open one becomes no other
when it is played on fewer bars."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import follow_up as fu
from app.analysis import setup_history as sh
from app.backtest.strategy import Level
from app.models.bars import BarFrame
from tests.property.test_setup_history_properties import frames

levels = st.one_of(st.none(), st.builds(Level, kind=st.just("percent"), value=st.floats(0.2, 5)))


def _scrambled(frame: BarFrame, after: int, seed: int) -> BarFrame:
    """``frame`` with every bar after ``after`` replaced by random prices."""
    rng = np.random.default_rng(seed)
    n = len(frame) - after - 1
    noise = frame.close[after] * np.exp(rng.normal(0, 0.05, (4, n)))
    o, a, b, c = noise
    hi, lo = np.maximum.reduce([o, a, b, c]), np.minimum.reduce([o, a, b, c])
    cut = slice(after + 1, None)

    def put(column: np.ndarray, new: np.ndarray) -> np.ndarray:
        out = column.copy()
        out[cut] = new
        return out

    return replace(
        frame,
        open=put(frame.open, o),
        high=put(frame.high, hi),
        low=put(frame.low, lo),
        close=put(frame.close, c),
    )


@settings(max_examples=60, deadline=None)
@given(
    frames(),
    st.integers(0, 10_000),
    levels,
    levels,
    st.integers(1, 40),
    st.sampled_from(["long", "short"]),
    st.one_of(st.none(), st.integers(0, 30)),
)
def test_the_entry_follows_the_firing_and_the_exit_reads_no_later_bar(
    frame: BarFrame,
    seed: int,
    stop: Level | None,
    target: Level | None,
    h: int,
    side: sh.Side,
    signal_after: int | None,
) -> None:
    n = len(frame)
    fired_bar = seed % (n - 2)
    e = fu.entry_of(frame.time, int(frame.time[fired_bar]))
    assert e is not None
    assert e == fired_bar + 1
    assert frame.time[e] > frame.time[fired_bar]
    entry = float(frame.open[e])
    up, down = fu.levels(entry, side, stop, target, math.nan)
    end = e + h - 1
    signal = None if signal_after is None else e + signal_after
    costs = sh.Costs(commission=0.001)
    full = fu.play(frame, e, entry, up, down, end, end <= n - 1, side, costs, signal)
    if full.code == "open":
        return
    k = full.exit_bar
    if k < n - 1:  # whatever follows the exit bar, the trade is the same
        other = _scrambled(frame, k, seed)
        assert fu.play(other, e, entry, up, down, end, True, side, costs, signal) == full
    prefix = frame.take(slice(0, k + 1))  # and on the bars up to it alone
    assert fu.play(prefix, e, entry, up, down, end, end <= k, side, costs, signal) == full
    if k > e:  # one bar fewer: still open, or the same exit when a signal or the horizon ended it
        shorter = fu.play(frame.take(slice(0, k)), e, entry, up, down, end, False, side, costs)
        assert shorter.code == "open"
